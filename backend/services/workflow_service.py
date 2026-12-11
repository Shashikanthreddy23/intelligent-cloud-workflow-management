import os
import socket
import time
from datetime import datetime, timezone
from services.database import get_connection

def execute_workflow(workflow_id: str, tasks: list, workflow_type: str = "standard"):
    container_name = socket.gethostname()
    start = time.time()
    completed = 0
    task_results = []

    conn = get_connection()
    cur = conn.cursor()

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    cur.execute(
        """INSERT INTO workflows
           (workflow_id, workflow_type, status, created_at, response_time_ms, container_name)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (workflow_id, workflow_type, "RUNNING", now_str, 0.0, container_name)
    )
    conn.commit()

    try:
        for task in tasks:
            task_name = str(task.get("name", "Task Execution"))
            duration = float(task.get("duration", 0.2))
            duration = max(0.01, min(duration, 5.0))

            task_start = time.time()
            time.sleep(duration)
            task_ms = round((time.time() - task_start) * 1000, 2)

            cur.execute(
                """INSERT INTO tasks
                   (workflow_id, task_name, processing_time_ms, completion_status)
                   VALUES (?, ?, ?, ?) RETURNING task_id""",
                (workflow_id, task_name, task_ms, "COMPLETED")
            )
            task_id = cur.fetchone()["task_id"]
            task_results.append({
                "task_id": task_id,
                "task_name": task_name,
                "processing_time_ms": task_ms,
                "status": "COMPLETED"
            })
            completed += 1

        response_ms = round((time.time() - start) * 1000, 2)
        end_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        cur.execute(
            """UPDATE workflows
               SET status=?, completed_at=?, response_time_ms=?
               WHERE workflow_id=?""",
            ("COMPLETED", end_str, response_ms, workflow_id)
        )
        conn.commit()

        return {
            "status": "COMPLETED",
            "container": container_name,
            "tasks_completed": completed,
            "tasks": task_results,
            "response_time_ms": response_ms
        }

    except Exception as exc:
        response_ms = round((time.time() - start) * 1000, 2)
        cur.execute(
            """UPDATE workflows
               SET status=?, response_time_ms=?
               WHERE workflow_id=?""",
            ("FAILED", response_ms, workflow_id)
        )
        conn.commit()
        raise exc
    finally:
        conn.close()
