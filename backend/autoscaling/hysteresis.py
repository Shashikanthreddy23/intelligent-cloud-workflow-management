import time
from typing import Dict, Any
from config import COOLDOWN_BASE_SECONDS, COOLDOWN_GAMMA, STABLE_WINDOW_WINDOWS

class ExponentialHysteresisController:
    """
    Manages scaling cooldown using exponential hysteresis backoff:
    T_cooldown(k) = T_base * (gamma ^ k)
    
    Prevents container flapping while maintaining responsiveness.
    """
    def __init__(self, t_base: float = COOLDOWN_BASE_SECONDS, gamma: float = COOLDOWN_GAMMA, stable_threshold: int = STABLE_WINDOW_WINDOWS):
        self.t_base = t_base
        self.gamma = gamma
        self.stable_threshold = stable_threshold
        
        self.k = 0
        self.last_scaling_time = 0.0
        self.stable_evaluations = 0

    def get_current_cooldown_seconds(self) -> float:
        """Calculate current required cooldown duration for step k."""
        return round(self.t_base * (self.gamma ** self.k), 2)

    def is_scaling_blocked(self, now: float = None) -> bool:
        """Returns True if controller is currently in cooldown state."""
        if now is None:
            now = time.time()
        required_cooldown = self.get_current_cooldown_seconds()
        return (now - self.last_scaling_time) < required_cooldown

    def record_scaling_event(self, now: float = None):
        """Called whenever a scale UP or scale DOWN event is executed."""
        if now is None:
            now = time.time()
        self.last_scaling_time = now
        self.k += 1
        self.stable_evaluations = 0

    def record_stable_evaluation(self):
        """Called when no scaling action is required during a control window."""
        self.stable_evaluations += 1
        if self.stable_evaluations >= self.stable_threshold:
            self.k = 0

    def get_status(self, now: float = None) -> Dict[str, Any]:
        """Expose current state for telemetry & dashboard API."""
        if now is None:
            now = time.time()
        current_cooldown = self.get_current_cooldown_seconds()
        elapsed = now - self.last_scaling_time
        remaining = max(0.0, current_cooldown - elapsed)
        blocked = remaining > 0.0

        return {
            "cooldown_k": self.k,
            "current_cooldown_seconds": current_cooldown,
            "last_scaling_timestamp": self.last_scaling_time,
            "next_allowed_timestamp": self.last_scaling_time + current_cooldown,
            "elapsed_seconds": round(elapsed, 2),
            "remaining_cooldown_seconds": round(remaining, 2),
            "is_blocked": blocked,
            "stable_evaluations": self.stable_evaluations
        }
