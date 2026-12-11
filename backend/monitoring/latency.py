import math
from typing import List, Dict, Any
from config import SLA_LATENCY_MS

def calculate_percentile(values: List[float], percentile: float) -> float:
    """
    Calculate the given percentile (0 to 100) from a list of float numbers.
    Uses linear interpolation method.
    """
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    
    k = (len(sorted_vals) - 1) * (percentile / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(sorted_vals[int(k)])
    d0 = sorted_vals[int(f)] * (c - k)
    d1 = sorted_vals[int(c)] * (k - f)
    return round(float(d0 + d1), 2)

def compute_latency_stats(latencies: List[float], window_seconds: float = 60.0) -> Dict[str, Any]:
    """
    Compute latency statistics from a list of response times in milliseconds.
    """
    if not latencies:
        return {
            "total_requests": 0,
            "avg_latency_ms": 0.0,
            "p50_latency_ms": 0.0,
            "p95_latency_ms": 0.0,
            "p99_latency_ms": 0.0,
            "throughput_req_per_sec": 0.0,
            "sla_breach_count": 0,
            "sla_breach_percent": 0.0
        }

    total_req = len(latencies)
    avg_lat = round(sum(latencies) / total_req, 2)
    p50 = calculate_percentile(latencies, 50.0)
    p95 = calculate_percentile(latencies, 95.0)
    p99 = calculate_percentile(latencies, 99.0)

    sla_breaches = sum(1 for lat in latencies if lat > SLA_LATENCY_MS)
    sla_percent = round((sla_breaches / total_req) * 100.0, 2) if total_req > 0 else 0.0
    throughput = round(total_req / max(1.0, window_seconds), 2)

    return {
        "total_requests": total_req,
        "avg_latency_ms": avg_lat,
        "p50_latency_ms": p50,
        "p95_latency_ms": p95,
        "p99_latency_ms": p99,
        "throughput_req_per_sec": throughput,
        "sla_breach_count": sla_breaches,
        "sla_breach_percent": sla_percent
    }
