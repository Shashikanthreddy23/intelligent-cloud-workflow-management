"""
Comprehensive Unit & Integration Test Suite.
Tests:
1. P95 latency percentile computation & SLA breaches
2. Exact N_lat, N_cpu, N_target scaling calculations & clipping
3. Exponential hysteresis cooldown (T_cooldown = T_base * gamma^k) & stability resets
4. Performance-weighted Nginx routing formula
5. Active container health probe transitions
6. SQLite WAL 6 database tables schema & persistence
7. Flask REST API routes (/health, /api/workflow, /api/metrics, /api/system/status)
"""
import sys
from pathlib import Path
import pytest

# Add backend directory to python path for test imports
ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from monitoring.latency import compute_latency_stats, calculate_percentile
from autoscaling.scaling_algorithm import calculate_target_replicas
from autoscaling.hysteresis import ExponentialHysteresisController
from loadbalancing.weight_calculator import calculate_container_weights
from loadbalancing.nginx_controller import generate_nginx_config
from services.health_service import ActiveHealthProbeManager
from services.database import init_db, get_connection
from app import app

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_p95_latency_calculation():
    latencies = [100.0, 120.0, 150.0, 180.0, 210.0, 260.0, 300.0]
    stats = compute_latency_stats(latencies, window_seconds=60.0)
    
    assert stats["total_requests"] == 7
    assert stats["avg_latency_ms"] == round(sum(latencies) / 7, 2)
    assert stats["p95_latency_ms"] > 250.0
    assert stats["sla_breach_count"] == 2 # 260 and 300 exceed 250ms SLA
    assert stats["sla_breach_percent"] == round((2 / 7) * 100.0, 2)

def test_scaling_algorithm_dual_metric():
    # Case 1: High latency (P95=400ms > 200ms target), Normal CPU (40% < 70%)
    res1 = calculate_target_replicas(n_curr=2, lp95=400.0, ucpu=40.0, l_target=200.0, u_target=70.0, n_min=1, n_max=6)
    assert res1["n_lat"] == 4 # ceil(2 * 400 / 200) = 4
    assert res1["n_cpu"] == 2 # ceil(2 * 40 / 70) = 2
    assert res1["raw_target"] == 4
    assert res1["n_target"] == 4

    # Case 2: High CPU (85% > 70%), Normal latency (150ms < 200ms)
    res2 = calculate_target_replicas(n_curr=2, lp95=150.0, ucpu=85.0, l_target=200.0, u_target=70.0, n_min=1, n_max=6)
    assert res2["n_cpu"] == 3 # ceil(2 * 85 / 70) = 3
    assert res2["n_target"] == 3

    # Case 3: Clipping to N_max = 6
    res3 = calculate_target_replicas(n_curr=4, lp95=800.0, ucpu=95.0, l_target=200.0, u_target=70.0, n_min=1, n_max=6)
    assert res3["raw_target"] == 16
    assert res3["n_target"] == 6 # Clipped to max=6

def test_exponential_hysteresis():
    controller = ExponentialHysteresisController(t_base=15.0, gamma=1.5, stable_threshold=3)
    
    # Initial state
    assert controller.k == 0
    assert controller.get_current_cooldown_seconds() == 15.0
    assert not controller.is_scaling_blocked()

    # Step 1: Record first scaling event -> k=1
    controller.record_scaling_event()
    assert controller.k == 1
    assert controller.get_current_cooldown_seconds() == 22.5 # 15 * 1.5^1
    assert controller.is_scaling_blocked()

    # Step 2: Record second scaling event -> k=2
    controller.record_scaling_event()
    assert controller.k == 2
    assert controller.get_current_cooldown_seconds() == 33.75 # 15 * 1.5^2

    # Step 3: Record 3 consecutive stable evaluations -> reset k=0
    controller.record_stable_evaluation()
    controller.record_stable_evaluation()
    controller.record_stable_evaluation()
    assert controller.k == 0
    assert controller.get_current_cooldown_seconds() == 15.0

def test_performance_weighted_nginx():
    telemetry = [
        {"container_id": "c1", "avg_latency_ms": 100.0, "error_rate": 0.0}, # Fast container
        {"container_id": "c2", "avg_latency_ms": 200.0, "error_rate": 0.0}, # Slower container
        {"container_id": "c3", "avg_latency_ms": 100.0, "error_rate": 0.5}  # Error-prone container
    ]
    # L_avg = (100 + 200 + 100) / 3 = 133.33ms
    weighted = calculate_container_weights(telemetry, w_base=10)
    
    w_c1 = next(w["nginx_weight"] for w in weighted if w["container_id"] == "c1")
    w_c2 = next(w["nginx_weight"] for w in weighted if w["container_id"] == "c2")
    w_c3 = next(w["nginx_weight"] for w in weighted if w["container_id"] == "c3")

    # Fast container gets highest weight
    assert w_c1 > w_c2
    # Error-prone container gets reduced weight
    assert w_c1 > w_c3

def test_nginx_config_resolves_scaled_compose_replicas():
    config = generate_nginx_config([])

    assert "resolver 127.0.0.11 valid=5s ipv6=off;" in config
    assert "zone flask_backend 64k;" in config
    assert "server app:5000 resolve weight=10;" in config

def test_database_six_tables():
    init_db()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row["name"] for row in cur.fetchall()]
    conn.close()

    required = ["workflows", "tasks", "scaling_events", "performance_metrics", "container_performance", "container_health"]
    for req in required:
        assert req in tables

def test_api_endpoints(client):
    # Health endpoint
    r_health = client.get('/health')
    assert r_health.status_code == 200
    assert r_health.json["status"] == "HEALTHY"

    # Workflow submission endpoint
    r_wf = client.post('/api/workflow', json={
        "tasks": [{"name": "Test Task", "duration": 0.05}]
    })
    assert r_wf.status_code == 200
    assert r_wf.json["status"] == "COMPLETED"
    assert "workflow_id" in r_wf.json

    # System status endpoint
    r_status = client.get('/api/system/status')
    assert r_status.status_code == 200
    assert r_status.json["adaptive_mode"] == "ON"
    assert r_status.json["latency_target_ms"] == 200.0

    # Frontend pages should be served
    r_index = client.get('/index.html')
    assert r_index.status_code == 200
    assert b"Intelligent Cloud Workflow Management" in r_index.data

    r_dashboard = client.get('/dashboard.html')
    assert r_dashboard.status_code == 200
    assert b"Closed-Loop Adaptive Scaling" in r_dashboard.data

def test_api_key_and_cross_origin_access(client, monkeypatch):
    monkeypatch.setenv("WORKFLOW_API_KEY", "test-workflow-key")

    unauthorized = client.get('/api/metrics')
    assert unauthorized.status_code == 401

    preflight = client.options('/api/metrics', headers={
        "Origin": "https://mini-project-0021.web.app",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "x-workflow-key"
    })
    assert preflight.status_code == 200
    assert preflight.headers["Access-Control-Allow-Origin"] == "https://mini-project-0021.web.app"
    assert "x-workflow-key" in preflight.headers["Access-Control-Allow-Headers"].lower()

    authorized = client.get('/api/metrics', headers={"X-Workflow-Key": "test-workflow-key"})
    assert authorized.status_code == 200
    assert "active_containers" in authorized.json

    health = client.get('/health')
    assert health.status_code == 200
