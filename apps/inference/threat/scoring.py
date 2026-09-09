"""Modular threat scoring engine with explainable signal generation."""
from typing import Dict, List, Optional, Tuple
from .schemas import (
    ThreatSignal,
    ThreatEvaluationResult,
    SeverityLevel,
)
from .rules import ThreatRulesConfig
from .severity import classify_severity
from .reasoning import get_reason_label, build_explanation_list


class ThreatScorer:
    """Calculates fused threat scores and active signals."""

    def __init__(self, rules_config: Optional[ThreatRulesConfig] = None):
        self.rules = rules_config or ThreatRulesConfig()

    def evaluate(
        self,
        object_type: str = "person",
        in_restricted_zone: bool = False,
        is_night: bool = False,
        is_toward_fence: bool = False,
        is_loitering: bool = False,
        has_cross_camera: bool = False,
        is_near_fence: bool = False,
        detection_confidence: float = 1.0,
        tracking_confidence: float = 1.0,
        ttf_seconds: Optional[float] = None,
    ) -> ThreatEvaluationResult:
        """Compute atomic threat signals, score (0-100), and explainable reasoning."""
        signals: List[ThreatSignal] = []
        raw_score = 0

        # 1. Base Detection Presence
        base_weight = self.rules.get_base_weight(object_type)
        signals.append(
            ThreatSignal(
                name="base_detection",
                label=get_reason_label("base_detection"),
                active=True,
                weight=base_weight,
            )
        )
        raw_score += base_weight

        # 2. Restricted Zone Entry
        if in_restricted_zone:
            w = self.rules.get_signal_weight("restricted_zone")
            signals.append(
                ThreatSignal(
                    name="restricted_zone",
                    label=get_reason_label("restricted_zone"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # 3. Night Movement
        if is_night:
            w = self.rules.get_signal_weight("night_movement")
            signals.append(
                ThreatSignal(
                    name="night_movement",
                    label=get_reason_label("night_movement"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # 4. Movement Toward Virtual Fence
        if is_toward_fence:
            w = self.rules.get_signal_weight("toward_fence")
            signals.append(
                ThreatSignal(
                    name="toward_fence",
                    label=get_reason_label("toward_fence"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # 5. Loitering / Dwell
        if is_loitering:
            w = self.rules.get_signal_weight("loitering")
            signals.append(
                ThreatSignal(
                    name="loitering",
                    label=get_reason_label("loitering"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # 6. Cross-Camera Corroboration
        if has_cross_camera:
            w = self.rules.get_signal_weight("cross_camera_confirmation")
            signals.append(
                ThreatSignal(
                    name="cross_camera_confirmation",
                    label=get_reason_label("cross_camera_confirmation"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # 7. Virtual Fence Proximity
        if is_near_fence:
            w = self.rules.get_signal_weight("near_virtual_fence")
            signals.append(
                ThreatSignal(
                    name="near_virtual_fence",
                    label=get_reason_label("near_virtual_fence"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # Confidence handling:
        # We do NOT destroy a legitimate high-risk threat score because of a 0.8 detection confidence.
        # However, if confidence is extremely low (< 0.25), uncertainty is high.
        # We preserve the contextual threat score capped cleanly at [0, 100].
        clamped_score = min(100, max(0, int(raw_score)))

        # Severity determination from YAML thresholds
        severity = classify_severity(clamped_score, self.rules.thresholds)

        # Build explainability lists (ignoring base_detection in human list if other critical signals active)
        active_signals = [s for s in signals if s.active and s.name != "base_detection"]
        reasons = [s.name for s in active_signals]
        human_reasons = build_explanation_list(active_signals)

        evidence_quality = round(min(1.0, max(0.0, detection_confidence * 0.7 + tracking_confidence * 0.3)), 3)

        return ThreatEvaluationResult(
            threat_score=clamped_score,
            severity=severity,
            active_signals=signals,
            reasons=reasons,
            human_reasons=human_reasons,
            confidence_quality=evidence_quality,
        )
