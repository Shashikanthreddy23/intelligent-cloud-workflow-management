import time
import requests
from typing import Dict, Any, List
from config import HEALTH_FAILURE_THRESHOLD, HEALTH_CHECK_INTERVAL
from services.database import log_container_health

class ActiveHealthProbeManager:
    """
    Actively probes all registered containers. Tracks failure counters,
    transitions health states, and identifies unhealthy containers requiring isolation.
    """
    def __init__(self, failure_threshold: int = HEALTH_FAILURE_THRESHOLD):
        self.failure_threshold = failure_threshold
        # Map: container_id -> dict of tracking metadata
        self.container_states: Dict[str, Dict[str, Any]] = {}

    def probe_container(self, container: Dict[str, Any]) -> Dict[str, Any]:
        cid = container["id"]
        cname = container["name"]
        cip = container.get("ip", "127.0.0.1")

        if cid not in self.container_states:
            self.container_states[cid] = {
                "container_id": cid,
                "container_name": cname,
                "health_status": "HEALTHY",
                "consecutive_failures": 0,
                "last_success": None,
                "last_failure": None
            }

        state = self.container_states[cid]
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")

        url = f"http://{cip}:5000/health" if cip != "127.0.0.1" else "http://127.0.0.1:5000/health"
        is_ok = False
        status_code = 500

        try:
            resp = requests.get(url, timeout=2.0)
            status_code = resp.status_code
            if resp.status_code == 200:
                is_ok = True
        except Exception:
            is_ok = False

        if is_ok:
            state["consecutive_failures"] = 0
            state["health_status"] = "HEALTHY"
            state["last_success"] = now_str
        else:
            state["consecutive_failures"] += 1
            state["last_failure"] = now_str
            if state["consecutive_failures"] >= self.failure_threshold:
                state["health_status"] = "UNHEALTHY"
            else:
                state["health_status"] = "DEGRADED"

        log_container_health(
            container_id=cid,
            container_name=cname,
            status=state["health_status"],
            consecutive_failures=state["consecutive_failures"],
            last_success=state["last_success"],
            last_failure=state["last_failure"]
        )

        return state

    def probe_all(self, containers: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        results = {}
        for c in containers:
            results[c["id"]] = self.probe_container(c)
        return results

    def get_healthy_containers(self, containers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        healthy = []
        for c in containers:
            cid = c["id"]
            state = self.container_states.get(cid)
            if not state or state["health_status"] != "UNHEALTHY":
                healthy.append(c)
        return healthy

    def get_unhealthy_containers(self, containers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        unhealthy = []
        for c in containers:
            cid = c["id"]
            state = self.container_states.get(cid)
            if state and state["health_status"] == "UNHEALTHY":
                unhealthy.append(c)
        return unhealthy
