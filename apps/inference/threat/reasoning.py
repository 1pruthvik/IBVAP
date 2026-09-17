"""Explainable reasoning mapper: converts machine signals to human-readable explanations."""
from typing import Dict, List, Optional
from .schemas import ThreatSignal

REASON_LABELS: Dict[str, str] = {
    "base_detection": "Nominal Activity",
    "restricted_zone": "Restricted Area Incursion",
    "night_movement": "Low-Light / Night Operation",
    "toward_fence": "Approaching Perimeter Boundary",
    "away_from_fence": "Moving Away From Boundary (De-escalated)",
    "loitering": "Prolonged Loitering / Lingering",
    "sudden_acceleration": "Sudden Speed Burst / Sprint",
    "running": "High-Speed Sprinting",
    "erratic_movement": "Erratic Trajectory Detected",
    "stealth_crawling": "Stealth Low-Profile Posture",
    "virtual_fence_crossing": "Virtual Perimeter Breach Detected",
    "time_to_fence_critical": "Imminent Boundary Breach (TTF < 15s)",
    "time_to_fence_warning": "Perimeter Proximity Approach (TTF < 30s)",
    "critical_ttf": "Immediate Boundary Impact Trajectory",
    "cross_camera_confirmation": "Cross-Camera Target Re-Identified",
    "near_virtual_fence": "Perimeter Fence Proximity",
    "unauthorized_vehicle": "Unauthorized Vehicle Detected",
    "blacklisted_plate": "Blacklisted Vehicle Plate Flagged",
    "whitelisted_patrol": "Authorized Security Patrol (Mitigated)",
    "group_cluster": "Coordinated Group Pack Formation",
    "nominal_presence": "Stationary Nominal Presence",
    "stationary_resting": "Stationary / Resting",
}


def get_reason_label(signal_name: str) -> str:
    """Get human-readable label for a threat signal key."""
    return REASON_LABELS.get(signal_name, signal_name.replace("_", " ").title())


def build_explanation_list(signals: List[ThreatSignal]) -> List[str]:
    """Generate ordered list of human-readable explanations for active signals."""
    active_labels = [
        sig.label for sig in signals
        if sig.active and sig.name not in ("base_detection", "nominal_presence", "stationary_resting")
    ]
    if not active_labels:
        return ["Nominal Activity"]
    return active_labels
