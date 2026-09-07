"""Explainable reasoning mapper: converts machine signals to human-readable explanations."""
from typing import Dict, List, Optional
from .schemas import ThreatSignal

REASON_LABELS: Dict[str, str] = {
    "base_detection": "Object presence detected",
    "restricted_zone": "Restricted-zone entry",
    "night_movement": "Night movement",
    "toward_fence": "Movement toward virtual fence",
    "loitering": "Loitering detected",
    "cross_camera_confirmation": "Cross-camera supporting evidence",
    "near_virtual_fence": "Near virtual fence",
    "critical_ttf": "Immediate perimeter breach trajectory",
}


def get_reason_label(signal_name: str) -> str:
    """Get human-readable label for a threat signal key."""
    return REASON_LABELS.get(signal_name, signal_name.replace("_", " ").capitalize())


def build_explanation_list(signals: List[ThreatSignal]) -> List[str]:
    """Generate ordered list of human-readable explanations for active signals."""
    return [sig.label for sig in signals if sig.active]
