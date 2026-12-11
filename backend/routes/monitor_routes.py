import json
import psutil
import threading
import time
import requests
import os
from flask import Blueprint, jsonify, request
from config import (
    STATE_FILE, LATENCY_TARGET_MS, SLA_LATENCY_MS, CPU_TARGET_PERCENT,
    MIN_REPLICAS, MAX_REPLICAS, COOLDOWN_BASE_SECONDS, COOLDOWN_GAMMA, WEIGHT_BASE
)
from services.database import get_connection
from monitoring.container_metrics import get_active_container_info

monitor_bp = Blueprint("monitor", __name__)

@monitor_bp.get("/metrics")
def get_metrics():
    """Returns current live system metrics snapshot."""
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            return jsonify(data), 200
        except Exception:
            pass

    # Fallback live calculation if state file not yet initialized
    cpu = round(psutil.cpu_percent(interval=0.1), 1)
    mem = round(psutil.virtual_memory().percent, 1)

    return jsonify({
        "active_containers": 1,
        "target_replicas": 1,
        "cpu_percent": cpu,
        "memory_percent": mem,
        "p95_latency_ms": 0.0,
        "avg_latency_ms": 0.0,
        "request_rate": 0.0,
        "sla_breach_percent": 0.0,
        "cooldown": {
            "cooldown_k": 0,
            "current_cooldown_seconds": 15.0,
            "is_blocked": False
        },
        "containers": [],
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")
    }), 200

@monitor_bp.get("/metrics/history")
def get_metrics_history():
    """Returns historical performance metrics series for dashboard charts."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT timestamp, cpu_percent, memory_percent, req_per_sec, 
                  avg_latency_ms, p95_latency_ms, sla_breach_rate, active_replicas
           FROM performance_metrics 
           ORDER BY metric_id DESC LIMIT 60"""
    )
    rows = cur.fetchall()
    conn.close()

    history = []
    for r in reversed(rows):
        history.append({
            "timestamp": r["timestamp"].split(" ")[-1] if " " in r["timestamp"] else r["timestamp"],
            "cpu_percent": r["cpu_percent"],
            "memory_percent": r["memory_percent"],
            "req_per_sec": r["req_per_sec"],
            "avg_latency_ms": r["avg_latency_ms"],
            "p95_latency_ms": r["p95_latency_ms"],
            "sla_breach_rate": r["sla_breach_rate"],
            "active_replicas": r["active_replicas"]
        })
    return jsonify({"history": history, "count": len(history)}), 200

@monitor_bp.get("/containers")
def list_containers():
    """Returns active containers with telemetry, health, and weighted routing status."""
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            containers = data.get("containers", [])
            return jsonify({"containers": containers, "count": len(containers)}), 200
        except Exception:
            pass
    
    raw = get_active_container_info()
    return jsonify({"containers": raw, "count": len(raw)}), 200

@monitor_bp.get("/containers/<id>")
def get_container_detail(id):
    """Returns telemetry for a specific container."""
    containers = get_active_container_info()
    for c in containers:
        if c["id"] == id or c["name"] == id:
            return jsonify(c), 200
    return jsonify({"error": "Container not found"}), 404

@monitor_bp.get("/scaling-events")
def get_scaling_events():
    """Returns historical scaling events log."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT event_id, timestamp, action, old_replicas, new_replicas, 
                  trigger_reason, cooldown_k, p95_latency, cpu_percent 
           FROM scaling_events 
           ORDER BY event_id DESC LIMIT 30"""
    )
    rows = cur.fetchall()
    conn.close()

    events = []
    for r in rows:
        events.append({
            "event_id": r["event_id"],
            "timestamp": r["timestamp"],
            "action": r["action"],
            "old_replicas": r["old_replicas"],
            "new_replicas": r["new_replicas"],
            "reason": r["trigger_reason"],
            "cooldown_k": r["cooldown_k"],
            "p95_latency": r["p95_latency"],
            "cpu_percent": r["cpu_percent"]
        })
    return jsonify({"events": events, "count": len(events)}), 200

@monitor_bp.get("/system/status")
def get_system_status():
    """Returns closed-loop control system status and target research parameters."""
    return jsonify({
        "status": "OPERATIONAL",
        "adaptive_mode": "ON",
        "control_interval_seconds": 5.0,
        "latency_target_ms": LATENCY_TARGET_MS,
        "sla_latency_ms": SLA_LATENCY_MS,
        "cpu_target_percent": CPU_TARGET_PERCENT,
        "min_replicas": MIN_REPLICAS,
        "max_replicas": MAX_REPLICAS,
        "cooldown_base_seconds": COOLDOWN_BASE_SECONDS,
        "cooldown_gamma": COOLDOWN_GAMMA,
        "weight_base": WEIGHT_BASE,
        "paper_reference": {
            "p95_latency_ms": 185,
            "throughput_req_per_sec": 492,
            "sla_breach_percent": 0.6,
            "cost_index": 1.62,
            "note": "Values reported in IEEE research paper reference experiments."
        }
    }), 200

# Helper background load generator thread
def _generate_load_async(request_count: int, delay_ms: float):
    base_url = os.getenv("WORKFLOW_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
    url = f"{base_url}/api/workflow"
    api_key = os.getenv("WORKFLOW_API_KEY")
    headers = {"X-Workflow-Key": api_key} if api_key else {}
    payload = {
        "tasks": [
            {"name": "Parallel Compute Task A", "duration": delay_ms / 1000.0},
            {"name": "Parallel Compute Task B", "duration": delay_ms / 1000.0}
        ]
    }
    for _ in range(request_count):
        try:
            requests.post(url, json=payload, headers=headers, timeout=5.0)
        except Exception:
            pass
        time.sleep(0.05)

@monitor_bp.post("/demo/load")
def trigger_demo_load():
    """Interactive Demo Control: Trigger burst or normal workflow load."""
    data = request.get_json(silent=True) or {}
    load_type = data.get("type", "burst") # 'normal' or 'burst'
    
    if load_type == "burst":
        count = 35
        delay = 250 # 250ms duration -> triggers high P95 latency (>200ms target)
    else:
        count = 10
        delay = 50

    thread = threading.Thread(target=_generate_load_async, args=(count, delay), daemon=True)
    thread.start()

    return jsonify({
        "message": f"Triggered {load_type.upper()} load test in background",
        "requests_spawned": count,
        "task_duration_ms": delay
    }), 200
