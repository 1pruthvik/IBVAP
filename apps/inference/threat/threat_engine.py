"""Explainable Threat Fusion & Scoring Engine for IBVAP."""
from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel, Field


class ThreatEvent(BaseModel):
    """Standard threat event schema conforming to Section 7 of IBVAP specification."""
    event_id: str
    camera_id: str
    track_id: str
    timestamp: str
    object_type: str
    bbox: Tuple[int, int, int, int]
    confidence: float
    zone: Optional[str] = None
    night: bool = False
    direction: Optional[str] = None
    dwell_seconds: Optional[int] = None
    ttf_seconds: Optional[int] = None
    threat_score: int = Field(..., ge=0, le=100)
    severity: str = Field(..., description="LOW, MEDIUM, HIGH, CRITICAL")
    reasons: List[str] = Field(default_factory=list)


class ThreatFusionEngine:
    """Calculates fused threat score and generates explainable reasoning."""

    def __init__(self, rules_config: Optional[Dict] = None):
        self.rules = rules_config or {
            "restricted_zone": 25,
            "night_movement": 15,
            "toward_fence": 20,
            "loitering": 15,
            "cross_camera_confirmation": 15,
            "near_virtual_fence": 15,
        }

    def compute_threat(
        self,
        object_type: str,
        confidence: float,
        in_restricted_zone: bool = False,
        is_night: bool = False,
        is_toward_fence: bool = False,
        is_loitering: bool = False,
        has_cross_camera: bool = False,
        is_near_fence: bool = False,
        ttf_seconds: Optional[int] = None,
    ) -> Tuple[int, str, List[str]]:
        """Compute score 0-100, severity, and explainable reason list."""
        score = 10 if object_type == "person" else 5
        reasons = []

        if in_restricted_zone:
            score += self.rules.get("restricted_zone", 25)
            reasons.append("restricted_zone")

        if is_night:
            score += self.rules.get("night_movement", 15)
            reasons.append("night_movement")

        if is_toward_fence:
            score += self.rules.get("toward_fence", 20)
            reasons.append("toward_fence")

        if is_loitering:
            score += self.rules.get("loitering", 15)
            reasons.append("loitering")

        if has_cross_camera:
            score += self.rules.get("cross_camera_confirmation", 15)
            reasons.append("cross_camera_confirmation")

        if is_near_fence:
            score += self.rules.get("near_virtual_fence", 15)
            reasons.append("near_virtual_fence")

        # Clamp score between 0 and 100
        score = min(100, max(0, int(score * confidence)))

        if score >= 85:
            severity = "CRITICAL"
        elif score >= 70:
            severity = "HIGH"
        elif score >= 40:
            severity = "MEDIUM"
        else:
            severity = "LOW"

        return score, severity, reasons
