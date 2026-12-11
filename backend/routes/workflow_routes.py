import uuid
import math
import socket
from flask import Blueprint, request, jsonify
from services.workflow_service import execute_workflow
from services.database import get_connection
from config import MAX_REPLICAS

workflow_bp = Blueprint("workflow", __name__)

@workflow_bp.post("/workflow")
def submit_workflow():
    data = request.get_json(silent=True) or {}
    task_spec = data.get("task")
    if task_spec is not None:
        if not isinstance(task_spec, dict):
            return jsonify({"error": "Task details must be an object."}), 400
        try:
            cpu = float(task_spec.get("cpu_cores", 1))
            memory = int(task_spec.get("memory_mb", 512))
            available_cpu = float(task_spec.get("available_cpu_cores", 4))
            available_memory = int(task_spec.get("available_memory_mb", 8192))
            duration = float(task_spec.get("execution_time_seconds", 0.5))
        except (TypeError, ValueError, OverflowError):
            return jsonify({"error": "Resource requirements and execution time must be numbers."}), 400
        if (not all(math.isfinite(value) for value in (cpu, available_cpu, duration)) or
                cpu <= 0 or cpu > 256 or memory <= 0 or memory > 1048576 or
                available_cpu <= 0 or available_cpu > 4096 or available_memory <= 0 or available_memory > 4194304 or
                duration <= 0 or duration > 5):
            return jsonify({"error": "Resource values must be within the supported form limits, and execution time must be at most 5 seconds."}), 400

        required_replicas = min(MAX_REPLICAS, max(1, math.ceil(max(cpu / available_cpu, memory / available_memory))))
        scale_action = "Scale out recommended" if required_replicas > 1 else "No additional capacity needed"
        schedule = {
            "algorithm": "Adaptive Auto-Scaling + Lightweight Load Balancing",
            "selected_server": socket.gethostname(),
            "selection_reason": "Executed on this workflow worker. With multiple workers, the load balancer uses live latency and error metrics to weight routing.",
            "scale_action": scale_action,
            "required_replicas": required_replicas,
            "resource_fit": "Fits the capacity supplied in this request" if required_replicas == 1 else "Task demand exceeds supplied capacity; additional replicas are recommended. This request does not provision them.",
            "task": {"cpu_cores": cpu, "memory_mb": memory, "execution_time_seconds": duration},
            "available": {"cpu_cores": available_cpu, "memory_mb": available_memory}
        }
        tasks = [{"name": str(task_spec.get("name") or "Cloud task")[:100], "duration": duration}]
        workflow_type = "scheduled_task"
    else:
        tasks = data.get("tasks", [
            {"name": "Task 1: Data Preprocessing", "duration": 0.2},
            {"name": "Task 2: Task Execution", "duration": 0.3}
        ])
        workflow_type = data.get("workflow_type", "standard")
        schedule = None
    
    workflow_id = f"wf-{uuid.uuid4().hex[:8]}"

    try:
        result = execute_workflow(workflow_id, tasks, workflow_type)
        response = {
            "workflow_id": workflow_id,
            "status": result["status"],
            "container": result["container"],
            "tasks_completed": result["tasks_completed"],
            "tasks": result["tasks"],
            "response_time_ms": result["response_time_ms"]
        }
        if schedule:
            response["scheduling"] = schedule
        return jsonify(response), 200
    except Exception as exc:
        return jsonify({"error": str(exc), "workflow_id": workflow_id, "status": "FAILED"}), 500

@workflow_bp.get("/workflows")
def list_workflows():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM workflows ORDER BY created_at DESC LIMIT 50")
    rows = cur.fetchall()
    conn.close()

    result = []
    for r in rows:
        result.append({
            "workflow_id": r["workflow_id"],
            "workflow_type": r["workflow_type"],
            "status": r["status"],
            "created_at": r["created_at"],
            "completed_at": r["completed_at"],
            "response_time_ms": r["response_time_ms"],
            "container_name": r["container_name"]
        })
    return jsonify({"workflows": result, "count": len(result)}), 200

@workflow_bp.get("/workflow/<id>")
def get_workflow_detail(id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM workflows WHERE workflow_id=?", (id,))
    wf = cur.fetchone()
    if not wf:
        conn.close()
        return jsonify({"error": "Workflow not found"}), 404

    cur.execute("SELECT * FROM tasks WHERE workflow_id=?", (id,))
    tasks = cur.fetchall()
    conn.close()

    task_list = []
    for t in tasks:
        task_list.append({
            "task_id": t["task_id"],
            "task_name": t["task_name"],
            "processing_time_ms": t["processing_time_ms"],
            "completion_status": t["completion_status"]
        })

    return jsonify({
        "workflow_id": wf["workflow_id"],
        "workflow_type": wf["workflow_type"],
        "status": wf["status"],
        "created_at": wf["created_at"],
        "completed_at": wf["completed_at"],
        "response_time_ms": wf["response_time_ms"],
        "container_name": wf["container_name"],
        "tasks": task_list
    }), 200
