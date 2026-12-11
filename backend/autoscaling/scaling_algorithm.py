import math
from typing import Dict, Any
from config import LATENCY_TARGET_MS, CPU_TARGET_PERCENT, MIN_REPLICAS, MAX_REPLICAS

def calculate_target_replicas(
    n_curr: int,
    lp95: float,
    ucpu: float,
    l_target: float = LATENCY_TARGET_MS,
    u_target: float = CPU_TARGET_PERCENT,
    n_min: int = MIN_REPLICAS,
    n_max: int = MAX_REPLICAS
) -> Dict[str, Any]:
    """
    Computes exact target replica count using dual-metric scaling algorithm:
    
    N_lat = ceil(N_curr * LP95 / L_target)
    N_cpu = ceil(N_curr * U_CPU / U_target)
    N_target = max(N_lat, N_cpu)
    N_target = clip(N_target, N_min, N_max)
    """
    n_curr = max(1, n_curr)

    # 1. Latency-driven target replicas
    if lp95 > 0 and l_target > 0:
        n_lat = math.ceil(n_curr * (lp95 / l_target))
    else:
        n_lat = n_curr

    # 2. CPU-driven target replicas
    if ucpu > 0 and u_target > 0:
        n_cpu = math.ceil(n_curr * (ucpu / u_target))
    else:
        n_cpu = n_curr

    # 3. Maximum target reaction
    raw_target = max(n_lat, n_cpu)

    # 4. Clipping to min/max bounds
    clipped_target = max(n_min, min(raw_target, n_max))

    # Trigger reason
    reasons = []
    if lp95 > l_target:
        reasons.append(f"P95 latency ({lp95:.1f}ms > {l_target:.1f}ms)")
    if ucpu > u_target:
        reasons.append(f"CPU ({ucpu:.1f}% > {u_target:.1f}%)")
    if not reasons and clipped_target < n_curr:
        reasons.append(f"Load decreased (P95={lp95:.1f}ms, CPU={ucpu:.1f}%)")

    trigger_reason = "; ".join(reasons) if reasons else "Load within target thresholds"

    return {
        "n_curr": n_curr,
        "n_lat": n_lat,
        "n_cpu": n_cpu,
        "raw_target": raw_target,
        "n_target": clipped_target,
        "trigger_reason": trigger_reason
    }
