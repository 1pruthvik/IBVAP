"""Explainable Threat Fusion & Scoring Engine for IBVAP.

Orchestrates context signals, severity classification, explainable reasoning,
event lifecycle tracking, debouncing, and escalation/de-escalation.
"""
import uuid
import time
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

        eval_result = self.scorer.evaluate(
            object_type=object_type,
            in_restricted_zone=in_restricted_zone,
            is_night=is_night,
            is_toward_fence=toward_fence,
            is_away_from_fence=direction_away_from_fence,
            is_loitering=is_loitering,
            is_running=is_sudden_acceleration,
            is_sudden_acceleration=is_sudden_acceleration,
            is_stealth_crawling=is_stealth_crawling,
            is_fence_crossed=is_fence_crossed,
            is_group_cluster=is_group_cluster,
            is_unauthorized_vehicle=is_unauthorized_vehicle,
            is_blacklisted_plate=is_blacklisted_plate,
            is_whitelisted_patrol=is_whitelisted_patrol,
            is_degraded_quality=is_degraded_quality,
            has_cross_camera=cross_cam,
            is_near_fence=is_near_fence,
            detection_confidence=det_conf,
            ttf_seconds=float(ttf_seconds) if ttf_seconds is not None else None,
        )

        score = eval_result.threat_score
        reasons = list(eval_result.reasons)
        sev = eval_result.severity.value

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
            status="ACTIVE"
        )

    def evaluate_context(
        self,
        context: ContextAnalysisResult,
        has_cross_camera: bool = False,
        cross_camera_confidence: Optional[float] = None,
        event_id: Optional[str] = None,
        best_evidence_camera: Optional[str] = None,
        best_evidence_score: Optional[float] = None,
    ) -> ThreatEvent:
        """Process structured context from ContextEngine and produce a stateful ThreatEvent."""
        is_toward = (context.direction == DirectionState.TOWARD_FENCE)
        is_away = (context.direction == DirectionState.AWAY_FROM_FENCE)

        eval_result = self.scorer.evaluate(
            object_type=context.object_type,
            in_restricted_zone=context.in_restricted_zone,
            is_night=context.is_night,
            is_toward_fence=is_toward,
            is_away_from_fence=is_away,
            is_loitering=context.is_loitering,
            dwell_seconds=context.dwell_seconds,
            is_running=getattr(context, "is_running", False),
            is_sudden_acceleration=getattr(context, "is_sudden_acceleration", False),
            is_erratic_movement=getattr(context, "is_erratic_movement", False),
            is_stealth_crawling=getattr(context, "is_stealth_crawling", False),
            is_fence_crossed=getattr(context, "is_fence_crossed", False),
            has_cross_camera=has_cross_camera,
            is_near_fence=context.near_fence,
            detection_confidence=context.detection_confidence,
            tracking_confidence=context.tracking_confidence,
            ttf_seconds=context.ttf_seconds,
        )

        track_id = context.track_id
        now = context.timestamp_epoch

        # Lifecycle & Debouncing
        existing_event = self._active_events.get(track_id)
        if existing_event is not None:
            assigned_id = existing_event.event_id
            status = "UPDATED"
        else:
            assigned_id = event_id or f"EVT-{context.camera_id}-{track_id}-{uuid.uuid4().hex[:6].upper()}"
            status = "ACTIVE"

        event = ThreatEvent(
            event_id=assigned_id,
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
