"""Explainable reasoning mapper: converts machine signals to human-readable explanations."""
from typing import Dict, List, Optional
from .schemas import ThreatSignal

REASON_LABELS: Dict[str, str] = {
    "base_detection": "Object presence detected",
    "restricted_zone": "Restricted-zone entry",
    "night_movement": "Night movement",
    "toward_fence": "Movement toward virtual fence",
    "away_from_fence": "Moving away from perimeter (de-escalated)",
    "loitering": "Loitering detected",
    "sudden_acceleration": "Running / sudden acceleration",
    "stealth_crawling": "Low-profile crawling / stealth posture",
    "virtual_fence_crossing": "Virtual fence line crossed",
    "time_to_fence_critical": "Critical breach trajectory (TTF <= 15s)",
    "time_to_fence_warning": "Approaching perimeter (TTF <= 30s)",
    "critical_ttf": "Immediate perimeter breach trajectory",
    "cross_camera_confirmation": "Cross-camera supporting evidence",
    "near_virtual_fence": "Near virtual fence",
    "unauthorized_vehicle": "Unauthorized vehicle detected",
    "blacklisted_plate": "Blacklisted vehicle license plate",
    "whitelisted_patrol": "Authorized security patrol (dampened)",
    "group_cluster": "Coordinated group formation",
}


def get_reason_label(signal_name: str) -> str:
    """Get human-readable label for a threat signal key."""
    return REASON_LABELS.get(signal_name, signal_name.replace("_", " ").capitalize())


def build_explanation_list(signals: List[ThreatSignal]) -> List[str]:
    """Generate ordered list of human-readable explanations for active signals."""
    return [sig.label for sig in signals if sig.active]
