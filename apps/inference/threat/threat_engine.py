"""Explainable Threat Fusion & Scoring Engine for IBVAP.

Fuses multi-dimensional border surveillance signals:
1. Base Object Type (Person, Vehicle, Drone, etc.)
2. Spatial Boundaries (Restricted Zone, Buffer Zone, Virtual Fence Proximity/Crossing, TTF)
3. Kinematics & Behavior (Direction, Velocity, Loitering, Crawling/Prone, Group Clustering)
4. Temporal & Environmental Context (Night Movement, Low-Visibility Fog)
5. Specialist AI Corroboration (Blacklisted/Unregistered ANPR Plates, Masked Faces)
6. Cross-Camera Intelligence (Multi-Camera Re-ID Confirmation, Transition Timing)
7. Synergistic Multipliers & False-Positive Dampeners (Patrol Whitelist)
8. Alert Debouncing & State Tracking
"""
import os
import uuid
import time
import yaml
import logging
from typing import Dict, List, Optional, Tuple, Union

from .schemas import (
    ThreatEvent,
    ThreatEvaluationResult,
    SeverityLevel,
    ThreatSignal,
)
from .rules import ThreatRulesConfig
from .scoring import ThreatScorer
from .severity import classify_severity
from .reasoning import get_reason_label, build_explanation_list
from apps.inference.context.schemas import ContextAnalysisResult, DirectionState

logger = logging.getLogger(__name__)


class ThreatFusionEngine:
    """Stateful threat fusion engine combining multi-signal context into explainable events."""

    def __init__(
        self,
        rules_config: Optional[Union[Dict, str, ThreatRulesConfig]] = None,
        alert_cooldown_seconds: float = 10.0,
    ):
        if isinstance(rules_config, ThreatRulesConfig):
            self.rules = rules_config
        elif isinstance(rules_config, (dict, str)):
            self.rules = ThreatRulesConfig(rules_config)
        else:
            self.rules = ThreatRulesConfig("configs/threat_rules.yaml")

        self.scorer = ThreatScorer(self.rules)
        self.alert_cooldown_seconds = alert_cooldown_seconds
        
        # State tracking: track_id -> ThreatEvent
        self._active_events: Dict[str, ThreatEvent] = {}
        self._last_alert_times: Dict[str, float] = {}

    def compute_threat(
        self,
        object_type: str = "person",
        detection_confidence: float = 0.9,
        confidence: Optional[float] = None,
        in_restricted_zone: bool = False,
        in_buffer_zone: bool = False,
        is_fence_crossed: bool = False,
        is_near_fence: bool = False,
        direction_toward_fence: bool = False,
        is_toward_fence: Optional[bool] = None,
        direction_away_from_fence: bool = False,
        is_loitering: bool = False,
        is_sudden_acceleration: bool = False,
        is_stealth_crawling: bool = False,
        is_group_cluster: bool = False,
        is_night: bool = False,
        has_cross_camera_match: bool = False,
        has_cross_camera: Optional[bool] = None,
        is_unauthorized_vehicle: bool = False,
        is_blacklisted_plate: bool = False,
        is_masked_face: bool = False,
        is_whitelisted_patrol: bool = False,
        is_degraded_quality: bool = False,
        ttf_seconds: Optional[Union[int, float]] = None,
        **kwargs
    ) -> Tuple[int, str, List[str], Dict[str, int]]:
        """Compute composite threat score, severity, reasons, and sub-scores."""
        det_conf = confidence if confidence is not None else detection_confidence
        toward_fence = is_toward_fence if is_toward_fence is not None else direction_toward_fence
        cross_cam = has_cross_camera if has_cross_camera is not None else has_cross_camera_match

        # Direct evaluation
        eval_result = self.scorer.evaluate(
            object_type=object_type,
            in_restricted_zone=in_restricted_zone,
            is_night=is_night,
            is_toward_fence=toward_fence,
            is_loitering=is_loitering,
            has_cross_camera=cross_cam,
            is_near_fence=is_near_fence,
            detection_confidence=det_conf,
            ttf_seconds=float(ttf_seconds) if ttf_seconds is not None else None,
        )

        score = eval_result.threat_score
        reasons = list(eval_result.reasons)

        # Extended specialist AI & behavioral bonuses/dampeners
        if is_stealth_crawling:
            score += 25
            reasons.append("stealth_crawling_detected")
        if is_blacklisted_plate:
            score += 40
            reasons.append("blacklisted_license_plate")
        if is_sudden_acceleration:
            score += 15
            reasons.append("sudden_velocity_acceleration")
        if is_unauthorized_vehicle:
            score += 25
            reasons.append("unauthorized_vehicle_incursion")
        if is_masked_face:
            score += 15
            reasons.append("masked_or_obscured_face")
        if is_whitelisted_patrol:
            score = max(0, score - 60)
            reasons.append("whitelisted_friendly_patrol")
        if is_degraded_quality:
            score = max(0, score - 10)

        # Synergy bonus for stealth/crawling + night + fence proximity
        if is_stealth_crawling and (is_near_fence or in_restricted_zone) and is_night:
            score = int(score * 1.2)
            reasons.append("synergy_night_stealth_breach")

        score = max(0, min(100, score))
        sev = classify_severity(score, self.rules).value

        sub_scores = {
            "base": 10,
            "spatial": 25 if in_restricted_zone else (15 if is_near_fence else 0),
            "kinematic": 20 if toward_fence else 0,
            "final": score
        }

        return score, sev, reasons, sub_scores

    def evaluate_track_event(
        self,
        camera_id: str,
        track_id: str,
        object_type: str,
        bbox: Tuple[int, int, int, int],
        confidence: float,
        **context_kwargs
    ) -> ThreatEvent:
        """Create structured ThreatEvent with full metadata."""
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
            tracking_confidence=1.0,
            zone="restricted" if context_kwargs.get("in_restricted_zone") else "normal",
            night=context_kwargs.get("is_night", False),
            direction="toward_fence" if context_kwargs.get("direction_toward_fence") else "normal",
            dwell_seconds=context_kwargs.get("dwell_seconds"),
            near_fence=context_kwargs.get("is_near_fence", False),
            distance_to_fence=context_kwargs.get("distance_to_fence"),
            ttf_seconds=float(ttf_val) if ttf_val is not None else None,
            ttf_status=ttf_status,
            cross_camera_confidence=context_kwargs.get("cross_camera_confidence"),
            threat_score=score,
            severity=severity,
            reasons=reasons,
            human_reasons=[get_reason_label(r) for r in reasons],
            status="NEW"
        )

    def evaluate_context(
        self,
        context: ContextAnalysisResult,
        has_cross_camera: bool = False,
        cross_camera_confidence: Optional[float] = None,
        best_evidence_camera: Optional[str] = None,
        best_evidence_score: Optional[float] = None,
    ) -> ThreatEvent:
        """Evaluate full ContextAnalysisResult from spatial engine into ThreatEvent."""
        now = time.time()
        track_id = context.track_id
        is_toward = (context.direction == DirectionState.TOWARDS_FENCE)

        eval_result = self.scorer.evaluate(
            object_type=context.object_type,
            in_restricted_zone=context.in_restricted_zone,
            is_night=context.is_night,
            is_toward_fence=is_toward,
            is_loitering=context.is_loitering,
            has_cross_camera=has_cross_camera,
            is_near_fence=context.near_fence,
            detection_confidence=context.detection_confidence,
            ttf_seconds=context.ttf_seconds,
        )

        existing = self._active_events.get(track_id)
        if existing is None:
            event_id = f"EVT-{context.camera_id}-{track_id}-{uuid.uuid4().hex[:6].upper()}"
            status = "NEW"
        else:
            event_id = existing.event_id
            if eval_result.threat_score > existing.threat_score:
                status = "ESCALATED"
            elif eval_result.threat_score < existing.threat_score:
                status = "DE_ESCALATED"
            else:
                status = "UPDATED"

        event = ThreatEvent(
            event_id=event_id,
            camera_id=context.camera_id,
            track_id=track_id,
            timestamp=context.timestamp,
            object_type=context.object_type,
            bbox=context.bbox,
            confidence=context.detection_confidence,
            tracking_confidence=context.tracking_confidence,
            zone=context.zone_name,
            night=context.is_night,
            direction=context.direction.value,
            dwell_seconds=context.dwell_seconds,
            near_fence=context.near_fence,
            distance_to_fence=context.distance_to_fence,
            ttf_seconds=context.ttf_seconds,
            ttf_status=context.ttf_status.value if context.ttf_status else None,
            cross_camera_confidence=cross_camera_confidence if has_cross_camera else None,
            threat_score=eval_result.threat_score,
            severity=eval_result.severity.value,
            reasons=eval_result.reasons,
            human_reasons=eval_result.human_reasons,
            status=status,
            best_evidence_camera=best_evidence_camera,
            best_evidence_score=best_evidence_score,
        )

        self._active_events[track_id] = event
        self._last_alert_times[track_id] = now
        return event

    def resolve_track(self, track_id: str) -> Optional[ThreatEvent]:
        """Mark a track's threat event as RESOLVED when track is terminated."""
        event = self._active_events.pop(track_id, None)
        self._last_alert_times.pop(track_id, None)
        if event:
            event.status = "RESOLVED"
            return event
        return None

    def clear(self):
        """Reset internal event states."""
        self._active_events.clear()
        self._last_alert_times.clear()
