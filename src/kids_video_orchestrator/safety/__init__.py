"""3-Gate Child-Safety Shield enforcing zero inappropriate language or visuals."""

from .gates import SafetyGate1, SafetyGate2, SafetyGate3
from .policy import check_child_safe_text

__all__ = [
    "SafetyGate1",
    "SafetyGate2",
    "SafetyGate3",
    "check_child_safe_text",
]
