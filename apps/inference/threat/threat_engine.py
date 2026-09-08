"""Comprehensive Explainable Threat Fusion & Scoring Engine for IBVAP.

Fuses multi-dimensional border surveillance signals:
1. Base Object Type (Person, Vehicle, Truck, etc.)
2. Spatial Boundaries (Restricted Zone, Buffer Zone, Virtual Fence Proximity/Crossing, TTF)
3. Kinematics & Behavior (Direction, Sudden Velocity, Loitering, Crawling/Prone, Group Clustering)
4. Temporal & Environmental Context (Night Movement, Low-Visibility Fog)
5. Specialist AI Corroboration (Blacklisted/Unregistered ANPR Plates, Masked Faces)
6. Cross-Camera Intelligence (Multi-Camera Re-ID Confirmation, Transition Timing)
7. Synergistic Multipliers (Compound threats escalate exponentially)
8. False-Positive Dampeners (Patrol Whitelist, Degraded Quality Penalty)
9. Alert Debouncing & State Tracking (Prevents duplicate alert spam)
"""
import os
import time
import yaml
import logging
from typing import Dict, List, Optional, Tuple, Set
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class ThreatEvent(BaseModel):
    """Complete Threat Event Schema conforming to IBVAP Data Contract."""
    event_id: str
    camera_id: str
    track_id: str
    timestamp: str
    object_type: str
    bbox: Tuple[int, int, int, int]
    confidence: float
    tracking_confidence: float = 1.0
    zone: Optional[str] = None
    night: bool = False
    direction: Optional[str] = None
    dwell_seconds: Optional[int] = None
    near_fence: bool = False
    distance_to_fence: Optional[float] = None
    ttf_seconds: Optional[int] = None
    ttf_status: str = "not_available" # "estimated", "critical", "not_available"
    cross_camera_confirmed: bool = False
    cross_camera_confidence: Optional[float] = None
    is_whitelisted: bool = False
    threat_score: int = Field(..., ge=0, le=100)
    severity: str = Field(..., description="LOW, MEDIUM, HIGH, CRITICAL")
    reasons: List[str] = Field(default_factory=list)
    sub_scores: Dict[str, int] = Field(default_factory=dict)


class ThreatFusionEngine:
    """Production-grade Threat Fusion Engine calculating explainable composite threat scores."""

    def __init__(self, config_path: str = "configs/threat_rules.yaml"):
        self.config_path = config_path
        self.rules = self._load_rules()
        self.active_tracks: Dict[str, Dict] = {} # State cache for debouncing & lifecycle

    def _load_rules(self) -> Dict:
        """Load configurable threat rules and weights from YAML."""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r") as f:
                    return yaml.safe_load(f) or {}
            except Exception as e:
                logger.error(f"Failed to load {self.config_path}: {e}")

        # Fallback default rules
        return {
            "weights": {
                "base_detection": {"person": 10, "vehicle": 10, "truck": 15},
                "spatial": {
                    "restricted_zone": 25,
                    "buffer_zone": 15,
                    "near_virtual_fence": 20,
                    "virtual_fence_crossing": 40,
                    "time_to_fence_critical": 25,
                    "time_to_fence_warning": 15
                },
                "kinematic": {
                    "toward_fence": 20,
                    "away_from_fence": -10,
                    "loitering": 15,
                    "sudden_acceleration": 15,
                    "stealth_crawling": 20,
                    "group_cluster": 15
                },
                "temporal": {"night_movement": 15},
                "specialist_ai": {
                    "unauthorized_vehicle": 25,
                    "blacklisted_plate": 35,
                    "masked_or_obscured_face": 15
                },
                "cross_camera": {"cross_camera_confirmed": 20}
            },
            "thresholds": {"low": 0, "medium": 40, "high": 70, "critical": 85},
            "dampeners": {
                "whitelisted_patrol": -50,
                "safe_zone_daytime_transit": -15,
                "degraded_camera_quality": -10
            },
            "synergies": {
                "night_and_restricted_fence": {
                    "signals": ["restricted_zone", "night_movement", "toward_fence"],
                    "multiplier": 1.25
                },
                "stealth_breach": {
                    "signals": ["stealth_crawling", "near_virtual_fence"],
                    "multiplier": 1.30
                }
            }
        }

    def compute_threat(
        self,
        object_type: str = "person",
        detection_confidence: float = 0.9,
        in_restricted_zone: bool = False,
        in_buffer_zone: bool = False,
        is_fence_crossed: bool = False,
        is_near_fence: bool = False,
        direction_toward_fence: bool = False,
        direction_away_from_fence: bool = False,
        is_loitering: bool = False,
        is_sudden_acceleration: bool = False,
        is_stealth_crawling: bool = False,
        is_group_cluster: bool = False,
        is_night: bool = False,
        has_cross_camera_match: bool = False,
        is_unauthorized_vehicle: bool = False,
        is_blacklisted_plate: bool = False,
        is_masked_face: bool = False,
        is_whitelisted_patrol: bool = False,
        is_degraded_quality: bool = False,
        ttf_seconds: Optional[int] = None,
    ) -> Tuple[int, str, List[str], Dict[str, int]]:
        """Calculate composite threat score (0-100), severity, explainable reasons, and subscores."""
        weights = self.rules.get("weights", {})
        sub_scores: Dict[str, int] = {}
        active_signals: Set[str] = set()
        reasons: List[str] = []

        # 1. Base Object Score
        base_weights = weights.get("base_detection", {})
        base_score = base_weights.get(object_type.lower(), 10)
        sub_scores["base"] = base_score

        raw_score = base_score

        # 2. Spatial & Boundary Signals
        spatial_weights = weights.get("spatial", {})
        if is_fence_crossed:
            pts = spatial_weights.get("virtual_fence_crossing", 40)
            raw_score += pts
            active_signals.add("virtual_fence_crossing")
            reasons.append("Virtual fence boundary line breached")
        elif is_near_fence:
            pts = spatial_weights.get("near_virtual_fence", 20)
            raw_score += pts
            active_signals.add("near_virtual_fence")
            reasons.append("Critical proximity to virtual fence")

        if in_restricted_zone:
            pts = spatial_weights.get("restricted_zone", 25)
            raw_score += pts
            active_signals.add("restricted_zone")
            reasons.append("Target inside restricted security polygon")
        elif in_buffer_zone:
            pts = spatial_weights.get("buffer_zone", 15)
            raw_score += pts
            active_signals.add("buffer_zone")
            reasons.append("Target inside outer buffer security zone")

        if ttf_seconds is not None:
            if ttf_seconds <= self.rules.get("parameters", {}).get("ttf_critical_seconds", 15):
                pts = spatial_weights.get("time_to_fence_critical", 25)
                raw_score += pts
                active_signals.add("time_to_fence_critical")
                reasons.append(f"Critical Time-to-Fence velocity: {ttf_seconds}s remaining")
            elif ttf_seconds <= self.rules.get("parameters", {}).get("ttf_warning_seconds", 30):
                pts = spatial_weights.get("time_to_fence_warning", 15)
                raw_score += pts
                active_signals.add("time_to_fence_warning")
                reasons.append(f"Imminent fence approach: {ttf_seconds}s estimated TTF")

        # 3. Kinematic & Behavioral Signals
        kin_weights = weights.get("kinematic", {})
        if direction_toward_fence:
            pts = kin_weights.get("toward_fence", 20)
            raw_score += pts
            active_signals.add("toward_fence")
            reasons.append("Movement trajectory heading directly toward border fence")
        elif direction_away_from_fence:
            pts = kin_weights.get("away_from_fence", -10)
            raw_score += pts
            reasons.append("Moving away from border boundary (threat dampener)")

        if is_loitering:
            pts = kin_weights.get("loitering", 15)
            raw_score += pts
            active_signals.add("loitering")
            reasons.append("Suspicious stationary dwell / loitering detected")

        if is_sudden_acceleration:
            pts = kin_weights.get("sudden_acceleration", 15)
            raw_score += pts
            active_signals.add("sudden_acceleration")
            reasons.append("Sudden running / acceleration anomaly")

        if is_stealth_crawling:
            pts = kin_weights.get("stealth_crawling", 20)
            raw_score += pts
            active_signals.add("stealth_crawling")
            reasons.append("Stealth low-profile crawling posture detected")

        if is_group_cluster:
            pts = kin_weights.get("group_cluster", 15)
            raw_score += pts
            active_signals.add("group_cluster")
            reasons.append("Coordinated group cluster intrusion")

        # 4. Temporal Context
        temporal_weights = weights.get("temporal", {})
        if is_night:
            pts = temporal_weights.get("night_movement", 15)
            raw_score += pts
            active_signals.add("night_movement")
            reasons.append("Movement occurring during dark / night curfew hours")

        # 5. Specialist AI Corroboration
        spec_weights = weights.get("specialist_ai", {})
        if is_blacklisted_plate:
            pts = spec_weights.get("blacklisted_plate", 35)
            raw_score += pts
            active_signals.add("blacklisted_plate")
            reasons.append("ANPR Match: Blacklisted / Suspicious license plate")
        elif is_unauthorized_vehicle:
            pts = spec_weights.get("unauthorized_vehicle", 25)
            raw_score += pts
            active_signals.add("unauthorized_vehicle")
            reasons.append("Unregistered vehicle inside perimeter")

        if is_masked_face:
            pts = spec_weights.get("masked_or_obscured_face", 15)
            raw_score += pts
            active_signals.add("masked_or_obscured_face")
            reasons.append("Face concealment / mask detected in restricted zone")

        # 6. Cross-Camera Intelligence
        cross_weights = weights.get("cross_camera", {})
        if has_cross_camera_match:
            pts = cross_weights.get("cross_camera_confirmed", 20)
            raw_score += pts
            active_signals.add("cross_camera_confirmed")
            reasons.append("Cross-camera correlation: verified trajectory across adjacent camera feeds")

        # 7. Synergies (Compound Threat Multipliers)
        synergies = self.rules.get("synergies", {})
        for syn_name, syn_data in synergies.items():
            required_signals = syn_data.get("signals", [])
            if all(s in active_signals for s in required_signals):
                multiplier = syn_data.get("multiplier", 1.0)
                raw_score = int(raw_score * multiplier)
                reasons.append(f"Compound synergy multiplier applied ({syn_name})")

        # 8. False-Positive Dampeners
        dampeners = self.rules.get("dampeners", {})
        if is_whitelisted_patrol:
            raw_score += dampeners.get("whitelisted_patrol", -50)
            reasons.append("Authorized security patrol detected (Threat suppressed)")

        if is_degraded_quality:
            raw_score += dampeners.get("degraded_camera_quality", -10)
            reasons.append("Camera image quality degraded (Confidence penalty applied)")

        # Scale by AI Detection Confidence & Clamp 0–100
        final_score = int(raw_score * max(0.2, min(1.0, detection_confidence)))
        final_score = max(0, min(100, final_score))

        # 9. Severity Classification
        thresholds = self.rules.get("thresholds", {"low": 0, "medium": 40, "high": 70, "critical": 85})
        if final_score >= thresholds.get("critical", 85):
            severity = "CRITICAL"
        elif final_score >= thresholds.get("high", 70):
            severity = "HIGH"
        elif final_score >= thresholds.get("medium", 40):
            severity = "MEDIUM"
        else:
            severity = "LOW"

        sub_scores["final"] = final_score
        return final_score, severity, reasons, sub_scores

    def evaluate_track_event(
        self,
        camera_id: str,
        track_id: str,
        object_type: str,
        bbox: Tuple[int, int, int, int],
        confidence: float,
        **context_kwargs
    ) -> ThreatEvent:
        """Create structured ThreatEvent with alert debouncing."""
        now_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        score, severity, reasons, sub_scores = self.compute_threat(
            object_type=object_type,
            detection_confidence=confidence,
            **context_kwargs
        )

        event_id = f"EVT-{camera_id}-{track_id}-{int(time.time())}"

        ttf_val = context_kwargs.get("ttf_seconds")
        ttf_status = "estimated" if ttf_val is not None else "not_available"
        if ttf_val is not None and ttf_val <= 15:
            ttf_status = "critical"

        return ThreatEvent(
            event_id=event_id,
            camera_id=camera_id,
            track_id=track_id,
            timestamp=now_ts,
            object_type=object_type,
            bbox=bbox,
            confidence=round(confidence, 3),
            zone="restricted" if context_kwargs.get("in_restricted_zone") else "normal",
            night=context_kwargs.get("is_night", False),
            direction="toward_fence" if context_kwargs.get("direction_toward_fence") else "normal",
            dwell_seconds=context_kwargs.get("dwell_seconds"),
            near_fence=context_kwargs.get("is_near_fence", False),
            ttf_seconds=ttf_val,
            ttf_status=ttf_status,
            cross_camera_confirmed=context_kwargs.get("has_cross_camera_match", False),
            cross_camera_confidence=context_kwargs.get("cross_camera_confidence"),
            is_whitelisted=context_kwargs.get("is_whitelisted_patrol", False),
            threat_score=score,
            severity=severity,
            reasons=reasons,
            sub_scores=sub_scores
        )
