import sqlite3
from datetime import datetime, timezone
from config import DATABASE_URL, DB_PATH


class _PostgresCursor:
    """Keep the existing qmark SQL compatible with PostgreSQL's driver."""
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, statement, params=()):
        self._cursor.execute(statement.replace("?", "%s"), params)
        return self

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    def __iter__(self):
        return iter(self._cursor)


class _PostgresConnection:
    def __init__(self, connection):
        self._connection = connection

    def cursor(self):
        return _PostgresCursor(self._connection.cursor())

    def execute(self, statement, params=()):
        return self.cursor().execute(statement, params)

    def commit(self):
        self._connection.commit()

    def close(self):
        self._connection.close()

def get_connection():
    if DATABASE_URL:
        import psycopg
        from psycopg.rows import dict_row
        return _PostgresConnection(psycopg.connect(DATABASE_URL, row_factory=dict_row))

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    conn.row_factory = sqlite3.Row
    # Enable WAL mode for concurrent write safety across multiple Flask instances
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=30000;")
    return conn

def init_db():
    conn = get_connection()
    cur = conn.cursor()

    if DATABASE_URL:
        statements = [
            """CREATE TABLE IF NOT EXISTS workflows (
                workflow_id TEXT PRIMARY KEY, workflow_type TEXT DEFAULT 'standard',
                status TEXT NOT NULL, created_at TEXT NOT NULL, completed_at TEXT,
                response_time_ms DOUBLE PRECISION DEFAULT 0.0, container_name TEXT)""",
            """CREATE TABLE IF NOT EXISTS tasks (
                task_id BIGSERIAL PRIMARY KEY, workflow_id TEXT NOT NULL,
                task_name TEXT NOT NULL, processing_time_ms DOUBLE PRECISION,
                completion_status TEXT NOT NULL,
                FOREIGN KEY(workflow_id) REFERENCES workflows(workflow_id))""",
            """CREATE TABLE IF NOT EXISTS scaling_events (
                event_id BIGSERIAL PRIMARY KEY, timestamp TEXT NOT NULL, action TEXT NOT NULL,
                old_replicas INTEGER NOT NULL, new_replicas INTEGER NOT NULL, trigger_reason TEXT,
                cooldown_k INTEGER DEFAULT 0, p95_latency DOUBLE PRECISION DEFAULT 0.0,
                cpu_percent DOUBLE PRECISION DEFAULT 0.0)""",
            """CREATE TABLE IF NOT EXISTS performance_metrics (
                metric_id BIGSERIAL PRIMARY KEY, timestamp TEXT NOT NULL,
                cpu_percent DOUBLE PRECISION DEFAULT 0.0, memory_mb DOUBLE PRECISION DEFAULT 0.0,
                memory_percent DOUBLE PRECISION DEFAULT 0.0, req_per_sec DOUBLE PRECISION DEFAULT 0.0,
                avg_latency_ms DOUBLE PRECISION DEFAULT 0.0, p95_latency_ms DOUBLE PRECISION DEFAULT 0.0,
                throughput DOUBLE PRECISION DEFAULT 0.0, sla_breach_rate DOUBLE PRECISION DEFAULT 0.0,
                active_replicas INTEGER DEFAULT 1)""",
            """CREATE TABLE IF NOT EXISTS container_performance (
                id BIGSERIAL PRIMARY KEY, timestamp TEXT NOT NULL, container_id TEXT NOT NULL,
                container_name TEXT, cpu_usage DOUBLE PRECISION DEFAULT 0.0,
                memory_mb DOUBLE PRECISION DEFAULT 0.0, request_count INTEGER DEFAULT 0,
                avg_latency DOUBLE PRECISION DEFAULT 0.0, p95_latency DOUBLE PRECISION DEFAULT 0.0,
                error_rate DOUBLE PRECISION DEFAULT 0.0)""",
            """CREATE TABLE IF NOT EXISTS container_health (
                id BIGSERIAL PRIMARY KEY, timestamp TEXT NOT NULL, container_id TEXT NOT NULL,
                container_name TEXT, health_status TEXT NOT NULL, consecutive_failures INTEGER DEFAULT 0,
                last_success TEXT, last_failure TEXT)"""
        ]
        for statement in statements:
            cur.execute(statement)
        conn.commit()
        conn.close()
        return

    # Table 1: workflows
    cur.execute("""
        CREATE TABLE IF NOT EXISTS workflows (
            workflow_id TEXT PRIMARY KEY,
            workflow_type TEXT DEFAULT 'standard',
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            completed_at TEXT,
            response_time_ms REAL DEFAULT 0.0,
            container_name TEXT
        )
    """)

    # Table 2: tasks
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            task_id INTEGER PRIMARY KEY AUTOINCREMENT,
            workflow_id TEXT NOT NULL,
            task_name TEXT NOT NULL,
            processing_time_ms REAL,
            completion_status TEXT NOT NULL,
            FOREIGN KEY(workflow_id) REFERENCES workflows(workflow_id)
        )
    """)

    # Table 3: scaling_events
    cur.execute("""
        CREATE TABLE IF NOT EXISTS scaling_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            action TEXT NOT NULL,
            old_replicas INTEGER NOT NULL,
            new_replicas INTEGER NOT NULL,
            trigger_reason TEXT,
            cooldown_k INTEGER DEFAULT 0,
            p95_latency REAL DEFAULT 0.0,
            cpu_percent REAL DEFAULT 0.0
        )
    """)

    # Table 4: performance_metrics
    cur.execute("""
        CREATE TABLE IF NOT EXISTS performance_metrics (
            metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            cpu_percent REAL DEFAULT 0.0,
            memory_mb REAL DEFAULT 0.0,
            memory_percent REAL DEFAULT 0.0,
            req_per_sec REAL DEFAULT 0.0,
            avg_latency_ms REAL DEFAULT 0.0,
            p95_latency_ms REAL DEFAULT 0.0,
            throughput REAL DEFAULT 0.0,
            sla_breach_rate REAL DEFAULT 0.0,
            active_replicas INTEGER DEFAULT 1
        )
    """)

    # Table 5: container_performance
    cur.execute("""
        CREATE TABLE IF NOT EXISTS container_performance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            container_id TEXT NOT NULL,
            container_name TEXT,
            cpu_usage REAL DEFAULT 0.0,
            memory_mb REAL DEFAULT 0.0,
            request_count INTEGER DEFAULT 0,
            avg_latency REAL DEFAULT 0.0,
            p95_latency REAL DEFAULT 0.0,
            error_rate REAL DEFAULT 0.0
        )
    """)

    # Table 6: container_health
    cur.execute("""
        CREATE TABLE IF NOT EXISTS container_health (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            container_id TEXT NOT NULL,
            container_name TEXT,
            health_status TEXT NOT NULL,
            consecutive_failures INTEGER DEFAULT 0,
            last_success TEXT,
            last_failure TEXT
        )
    """)

    conn.commit()
    conn.close()

def log_scaling_event(action, old_replicas, new_replicas, trigger_reason, cooldown_k=0, p95_latency=0.0, cpu_percent=0.0):
    conn = get_connection()
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """INSERT INTO scaling_events 
           (timestamp, action, old_replicas, new_replicas, trigger_reason, cooldown_k, p95_latency, cpu_percent)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (now_str, action, old_replicas, new_replicas, trigger_reason, cooldown_k, p95_latency, cpu_percent)
    )
    conn.commit()
    conn.close()

def log_performance_metrics(cpu_percent, memory_mb, memory_percent, req_per_sec, avg_latency_ms, p95_latency_ms, throughput, sla_breach_rate, active_replicas):
    conn = get_connection()
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """INSERT INTO performance_metrics
           (timestamp, cpu_percent, memory_mb, memory_percent, req_per_sec, avg_latency_ms, p95_latency_ms, throughput, sla_breach_rate, active_replicas)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (now_str, cpu_percent, memory_mb, memory_percent, req_per_sec, avg_latency_ms, p95_latency_ms, throughput, sla_breach_rate, active_replicas)
    )
    conn.commit()
    conn.close()

def log_container_health(container_id, container_name, status, consecutive_failures, last_success=None, last_failure=None):
    conn = get_connection()
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """INSERT INTO container_health
           (timestamp, container_id, container_name, health_status, consecutive_failures, last_success, last_failure)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (now_str, container_id, container_name, status, consecutive_failures, last_success, last_failure)
    )
    conn.commit()
    conn.close()
