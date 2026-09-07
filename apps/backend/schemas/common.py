"""Common Enums, mappings, and shared types for IBVAP."""
from enum import Enum
from typing import List, Dict


class SeverityLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


SEVERITY_WEIGHTS: Dict[str, int] = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}


class MovementDirection(str, Enum):
    toward_fence = "toward_fence"
    away_from_fence = "away_from_fence"
    parallel = "parallel"
    stationary = "stationary"
    unknown = "unknown"


class TTFStatus(str, Enum):
    not_available = "not_available"
    speed_zero = "speed_zero"
    insufficient_history = "insufficient_history"
    moving_away = "moving_away"


class CameraStatus(str, Enum):
    online = "online"
    offline = "offline"
    degraded = "degraded"
    unknown = "unknown"


class SourceType(str, Enum):
    rtsp = "rtsp"
    mp4 = "mp4"
    onvif = "onvif"
    file = "file"


class HealthQuality(str, Enum):
    good = "good"
    fair = "fair"
    poor = "poor"


class Disposition(str, Enum):
    true_positive = "true_positive"
    false_positive = "false_positive"
    unclear = "unclear"


# Centralized Human-Readable Reason Mapping (Single Source of Truth)
REASON_HUMAN_MAPPING: Dict[str, str] = {
    "restricted_zone": "Restricted-zone entry",
    "night_movement": "Night-time movement",
    "toward_fence": "Movement toward perimeter fence",
    "loitering": "Loitering detected",
    "cross_camera": "Cross-camera target correlation",
    "unusual_behavior": "Unusual behavioral anomaly",
    "camera_anomaly": "Camera visual anomaly",
    "perimeter_approach": "Perimeter approach detected",
    "speed_anomaly": "Abnormal velocity detected",
}


def map_reasons_to_human(reasons: List[str]) -> List[str]:
    """Convert array of machine-readable snake_case reasons to human-readable strings."""
    if not reasons:
        return []
    return [
        REASON_HUMAN_MAPPING.get(r, r.replace("_", " ").title())
        for r in reasons
    ]
