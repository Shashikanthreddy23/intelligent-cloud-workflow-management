"""
Central Configuration for Intelligent Cloud Workflow Management System.
Defines parameters for closed-loop autoscaling, hysteresis, weighted load balancing,
health monitoring, database access, and benchmark modes.
"""
import os
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
DATA_DIR = Path(os.getenv("DATA_DIR", str(BACKEND_DIR / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "workflow.db"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
STATE_FILE = DATA_DIR / "scaling_state.json"
NGINX_CONF_PATH = BASE_DIR / "nginx" / "nginx.conf"
COMPOSE_FILE = BASE_DIR / "docker" / "docker-compose.yml"

# Docker & Service
COMPOSE_SERVICE = os.getenv("COMPOSE_SERVICE", "app")
MIN_REPLICAS = int(os.getenv("MIN_REPLICAS", "1"))
MAX_REPLICAS = int(os.getenv("MAX_REPLICAS", "6"))
CONTROL_INTERVAL = float(os.getenv("CONTROL_INTERVAL", "5.0"))

# Research Scaling Parameters
LATENCY_TARGET_MS = float(os.getenv("LATENCY_TARGET_MS", "200.0"))
SLA_LATENCY_MS = float(os.getenv("SLA_LATENCY_MS", "250.0"))
CPU_TARGET_PERCENT = float(os.getenv("CPU_TARGET_PERCENT", "70.0"))

# Hysteresis Cooldown Parameters
COOLDOWN_BASE_SECONDS = float(os.getenv("COOLDOWN_BASE_SECONDS", "15.0"))
COOLDOWN_GAMMA = float(os.getenv("COOLDOWN_GAMMA", "1.5"))
STABLE_WINDOW_WINDOWS = int(os.getenv("STABLE_WINDOW_WINDOWS", "3"))

# Nginx Weighted Load Balancing Parameters
WEIGHT_BASE = int(os.getenv("WEIGHT_BASE", "10"))
WEIGHT_MIN = 1

# Health Probe Parameters
HEALTH_CHECK_INTERVAL = float(os.getenv("HEALTH_CHECK_INTERVAL", "3.0"))
HEALTH_FAILURE_THRESHOLD = int(os.getenv("HEALTH_FAILURE_THRESHOLD", "3"))

# Benchmark Modes: 'static_2', 'cpu_only', 'proposed_adaptive'
BENCHMARK_MODE = os.getenv("BENCHMARK_MODE", "proposed_adaptive")
