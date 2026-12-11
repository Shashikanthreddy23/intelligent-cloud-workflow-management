import json
import socket
import time
from datetime import datetime, timedelta, timezone
import psutil
from pathlib import Path
from services.database import get_connection

STATE_FILE = Path("data/scaling_state.json")

def record_request(response_ms):
    # Response data is already persisted by workflow_service.
    pass

def request_rate():
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=60)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM workflows WHERE created_at >= ?",
        (cutoff,)
    ).fetchone()
    conn.close()
    return round((row["c"] or 0) / 60.0, 2)

def average_response_time():
    conn = get_connection()
    row = conn.execute(
        "SELECT AVG(response_time_ms) AS avg_ms FROM workflows WHERE status='COMPLETED'"
    ).fetchone()
    conn.close()
    return round(row["avg_ms"] or 0.0, 2)

def active_containers():
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return int(data.get("active_containers", 1))
    except Exception:
        return 1

def collect_metrics():
    cpu = psutil.cpu_percent(interval=0.1)
    memory = psutil.virtual_memory().percent
    rate = request_rate()

    if cpu >= 70 or rate >= 0.17:
        workload = "HIGH"
    elif cpu <= 35 and rate <= 0.067:
        workload = "LOW"
    else:
        workload = "MEDIUM"

    return {
        "timestamp": time.time(),
        "container_name": socket.gethostname(),
        "cpu_percent": round(cpu, 2),
        "memory_percent": round(memory, 2),
        "request_rate_per_second": rate,
        "average_response_time_ms": average_response_time(),
        "workload_level": workload,
        "active_containers": active_containers()
    }
