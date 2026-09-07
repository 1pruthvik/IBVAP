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
        confidence: float = 1.0,
        in_restricted_zone: bool = False,
        is_night: bool = False,
        is_toward_fence: bool = False,
        is_loitering: bool = False,
        has_cross_camera: bool = False,
        is_near_fence: bool = False,
        ttf_seconds: Optional[int] = None,
    ) -> Tuple[int, str, List[str]]:
        """Backwards-compatible API returning (score, severity, machine_reasons)."""
        res = self.scorer.evaluate(
            object_type=object_type,
            in_restricted_zone=in_restricted_zone,
            is_night=is_night,
            is_toward_fence=is_toward_fence,
            is_loitering=is_loitering,
            has_cross_camera=has_cross_camera,
            is_near_fence=is_near_fence,
            detection_confidence=confidence,
            ttf_seconds=float(ttf_seconds) if ttf_seconds is not None else None,
        )
        return res.threat_score, res.severity.value, res.reasons

    def evaluate_context(
        self,
        context: ContextAnalysisResult,
        has_cross_camera: bool = False,
        cross_camera_confidence: Optional[float] = None,
        event_id: Optional[str] = None,
    ) -> ThreatEvent:
        """Process structured context from ContextEngine and produce a stateful ThreatEvent."""
        is_toward = context.direction == DirectionState.TOWARD_FENCE

        eval_result = self.scorer.evaluate(
            object_type=context.object_type,
            in_restricted_zone=context.in_restricted_zone,
            is_night=context.is_night,
            is_toward_fence=is_toward,
            is_loitering=context.is_loitering,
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
            # Update existing event
            assigned_id = existing_event.event_id
            status = "UPDATED"
        else:
            assigned_id = event_id or f"EVT-{uuid.uuid4().hex[:8].upper()}"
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
