"""
Master Closed-Loop Autoscaler & Load Balancing Feedback Loop.
Implements telemetry ingestion, real P95 + CPU dual-metric scaling,
exponential hysteresis cooldown, active container health probes, self-healing container isolation,
performance-weighted Nginx routing, and SQLite WAL database persistence.
"""
import json
import time
import os
import subprocess
import psutil
from datetime import datetime, timezone
from pathlib import Path

from config import (
    CONTROL_INTERVAL, MIN_REPLICAS, MAX_REPLICAS, LATENCY_TARGET_MS,
    CPU_TARGET_PERCENT, STATE_FILE, COMPOSE_FILE, COMPOSE_SERVICE, DB_PATH, DATABASE_URL
)
from services.database import (
    init_db, log_scaling_event, log_performance_metrics, get_connection
)
from monitoring.latency import compute_latency_stats
from monitoring.container_metrics import get_active_container_info, collect_container_telemetry
from services.health_service import ActiveHealthProbeManager
from autoscaling.scaling_algorithm import calculate_target_replicas
from autoscaling.hysteresis import ExponentialHysteresisController
from loadbalancing.weight_calculator import calculate_container_weights
from loadbalancing.nginx_controller import update_and_reload_nginx

class ClosedLoopAutoscaler:
    def __init__(self):
        init_db()
        self.health_manager = ActiveHealthProbeManager()
        self.hysteresis = ExponentialHysteresisController()
        self.running = True

    def fetch_recent_request_history(self, window_seconds: float = 60.0):
        """Fetch completed request records for the last window_seconds."""
        if not DATABASE_URL and not DB_PATH.exists():
            return []
        cutoff = datetime.now(timezone.utc).timestamp() - window_seconds
        cutoff_str = datetime.fromtimestamp(cutoff, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """SELECT workflow_id, response_time_ms, status, container_name, created_at
               FROM workflows
               WHERE created_at >= ? AND response_time_ms > 0""",
            (cutoff_str,)
        )
        rows = cur.fetchall()
        conn.close()

        reqs = []
        for r in rows:
            reqs.append({
                "workflow_id": r["workflow_id"],
                "response_time_ms": r["response_time_ms"],
                "status": r["status"],
                "container_name": r["container_name"],
                "created_at": r["created_at"]
            })
        return reqs

    def scale_docker_service(self, target_replicas: int) -> int:
        """Executes docker compose scale up or down."""
        try:
            res = subprocess.run(
                ["docker", "compose", "-f", str(COMPOSE_FILE), "up", "-d", "--scale", f"{COMPOSE_SERVICE}={target_replicas}"],
                capture_output=True, text=True, check=False
            )
            if res.returncode != 0:
                print(f"[Autoscaler Error] Scaling command failed: {res.stderr}")
                return len(get_active_container_info())
            
            # Wait briefly for containers to launch
            time.sleep(2.0)
            return len(get_active_container_info())
        except Exception as exc:
            print(f"[Autoscaler Error] Docker command error: {exc}")
            return len(get_active_container_info())

    def replace_unhealthy_container(self, container: dict):
        """Self-healing action: restarts/replaces an unhealthy container."""
        cid = container["id"]
        cname = container["name"]
        print(f"[Self-Healing] Isolated and replacing UNHEALTHY container {cname} ({cid})...")

        try:
            # Restart or recreate container
            subprocess.run(
                ["docker", "compose", "-f", str(COMPOSE_FILE), "restart", cname],
                capture_output=True, text=True, check=False
            )
            log_scaling_event(
                action="REPLACE_UNHEALTHY",
                old_replicas=len(get_active_container_info()),
                new_replicas=len(get_active_container_info()),
                trigger_reason=f"Self-healing: Replaced unhealthy container {cname}",
                cooldown_k=self.hysteresis.k,
                p95_latency=0.0,
                cpu_percent=0.0
            )
        except Exception as exc:
            print(f"[Self-Healing Error] Could not replace container: {exc}")

    def save_state_file(self, state: dict):
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def run_control_cycle(self):
        # 1. Discover active containers
        raw_containers = get_active_container_info()
        n_curr = max(1, len(raw_containers))

        # 2. Active health checks
        health_states = self.health_manager.probe_all(raw_containers)
        healthy_containers = self.health_manager.get_healthy_containers(raw_containers)
        unhealthy_containers = self.health_manager.get_unhealthy_containers(raw_containers)

        # 3. Handle self-healing isolation for unhealthy containers
        for un_c in unhealthy_containers:
            self.replace_unhealthy_container(un_c)

        # 4. Fetch telemetry & real request history
        req_history = self.fetch_recent_request_history(window_seconds=60.0)
        latencies = [r["response_time_ms"] for r in req_history if r["response_time_ms"] > 0]
        stats = compute_latency_stats(latencies, window_seconds=60.0)

        p95_latency = stats["p95_latency_ms"]
        avg_latency = stats["avg_latency_ms"]
        cpu_percent = round(psutil.cpu_percent(interval=0.5), 1)
        mem_info = psutil.virtual_memory()
        mem_percent = round(mem_info.percent, 1)
        mem_mb = round(mem_info.used / (1024 * 1024), 1)
        req_rate = stats["throughput_req_per_sec"]
        sla_breach_rate = stats["sla_breach_percent"]

        # 5. Dual-metric scaling calculation (P95 + CPU)
        decision = calculate_target_replicas(
            n_curr=n_curr,
            lp95=p95_latency,
            ucpu=cpu_percent,
            l_target=LATENCY_TARGET_MS,
            u_target=CPU_TARGET_PERCENT,
            n_min=MIN_REPLICAS,
            n_max=MAX_REPLICAS
        )

        n_target = decision["n_target"]
        trigger_reason = decision["trigger_reason"]

        # 6. Exponential hysteresis cooldown evaluation
        hysteresis_status = self.hysteresis.get_status()
        blocked = self.hysteresis.is_scaling_blocked()

        scaled = False
        if n_target != n_curr:
            if not blocked:
                action = "SCALE_UP" if n_target > n_curr else "SCALE_DOWN"
                print(f"[Autoscaler] {action} triggered: {n_curr} -> {n_target} ({trigger_reason})")
                
                new_count = self.scale_docker_service(n_target)
                self.hysteresis.record_scaling_event()
                
                log_scaling_event(
                    action=action,
                    old_replicas=n_curr,
                    new_replicas=new_count,
                    trigger_reason=trigger_reason,
                    cooldown_k=self.hysteresis.k,
                    p95_latency=p95_latency,
                    cpu_percent=cpu_percent
                )
                n_curr = new_count
                scaled = True
            else:
                print(f"[Autoscaler Cooldown] Scaling blocked by hysteresis. Cooldown k={self.hysteresis.k}, remaining={hysteresis_status['remaining_cooldown_seconds']}s")
        else:
            self.hysteresis.record_stable_evaluation()

        # 7. Container telemetry & Performance-weighted Nginx reload
        container_telemetries = []
        for c in healthy_containers:
            tele = collect_container_telemetry(c, req_history)
            container_telemetries.append(tele)

        weighted_containers = calculate_container_weights(container_telemetries)
        update_and_reload_nginx(weighted_containers)

        # 8. Log system metrics
        log_performance_metrics(
            cpu_percent=cpu_percent,
            memory_mb=mem_mb,
            memory_percent=mem_percent,
            req_per_sec=req_rate,
            avg_latency_ms=avg_latency,
            p95_latency_ms=p95_latency,
            throughput=req_rate,
            sla_breach_rate=sla_breach_rate,
            active_replicas=n_curr
        )

        # 9. Save state snapshot for API / dashboard
        current_state = {
            "active_containers": n_curr,
            "target_replicas": n_target,
            "cpu_percent": cpu_percent,
            "memory_percent": mem_percent,
            "memory_mb": mem_mb,
            "p95_latency_ms": p95_latency,
            "avg_latency_ms": avg_latency,
            "request_rate": req_rate,
            "sla_breach_percent": sla_breach_rate,
            "cooldown": self.hysteresis.get_status(),
            "scaling_decision": decision,
            "containers": weighted_containers,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        self.save_state_file(current_state)

        print(
            f"[Cycle] Replicas={n_curr} | P95={p95_latency:.1f}ms | "
            f"CPU={cpu_percent:.1f}% | Req/s={req_rate:.2f} | "
            f"SLA_Breach={sla_breach_rate:.1f}% | Cooldown_k={self.hysteresis.k}"
        )

    def start_loop(self):
        print(f"=== Starting Intelligent Closed-Loop Autoscaler ===")
        print(f"Interval: {CONTROL_INTERVAL}s | Latency Target: {LATENCY_TARGET_MS}ms | CPU Target: {CPU_TARGET_PERCENT}%")
        
        while self.running:
            try:
                self.run_control_cycle()
                time.sleep(CONTROL_INTERVAL)
            except KeyboardInterrupt:
                print("\n[Autoscaler] Stopping control loop.")
                self.running = False
                break
            except Exception as exc:
                print(f"[Autoscaler Loop Error] {exc}")
                time.sleep(CONTROL_INTERVAL)

def main():
    scaler = ClosedLoopAutoscaler()
    scaler.start_loop()

if __name__ == "__main__":
    main()
