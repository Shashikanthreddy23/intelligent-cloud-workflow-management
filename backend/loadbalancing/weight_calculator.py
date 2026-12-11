import math
from typing import List, Dict, Any
from config import WEIGHT_BASE, WEIGHT_MIN

def calculate_container_weights(containers_telemetry: List[Dict[str, Any]], w_base: int = WEIGHT_BASE) -> List[Dict[str, Any]]:
    """
    Computes performance routing weight for each container using research paper formula:
    
    w_i(t) = max(1, floor(w_base * (L_avg / L_i) * (1 - E_i)))
    
    Faster containers get higher weight.
    Slower or error-prone containers get lower weight.
    Minimum weight is 1.
    """
    if not containers_telemetry:
        return []

    # Calculate L_avg across all healthy containers with non-zero latencies
    valid_latencies = [c.get("avg_latency_ms", 0.0) for c in containers_telemetry if c.get("avg_latency_ms", 0.0) > 0]
    if valid_latencies:
        l_avg = sum(valid_latencies) / len(valid_latencies)
    else:
        l_avg = 100.0 # Default baseline latency if no requests recorded yet

    weighted_containers = []

    for c in containers_telemetry:
        l_i = c.get("avg_latency_ms", 0.0)
        e_i = c.get("error_rate", 0.0)

        # Handle zero/unset latency case safely
        if l_i <= 0.0:
            ratio = 1.0
        else:
            ratio = l_avg / l_i

        # Formula calculation
        raw_w = w_base * ratio * (1.0 - e_i)
        w_i = max(WEIGHT_MIN, math.floor(raw_w))

        c_copy = dict(c)
        c_copy["nginx_weight"] = w_i
        weighted_containers.append(c_copy)

    return weighted_containers
