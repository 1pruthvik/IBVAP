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
        is_away_from_fence: bool = False,
        is_loitering: bool = False,
        dwell_seconds: float = 0.0,
        is_running: bool = False,
        is_sudden_acceleration: bool = False,
        is_erratic_movement: bool = False,
        is_stealth_crawling: bool = False,
        is_fence_crossed: bool = False,
        is_group_cluster: bool = False,
        is_unauthorized_vehicle: bool = False,
        is_blacklisted_plate: bool = False,
        is_whitelisted_patrol: bool = False,
        is_degraded_quality: bool = False,
        has_cross_camera: bool = False,
        is_near_fence: bool = False,
        detection_confidence: float = 1.0,
        tracking_confidence: float = 1.0,
        ttf_seconds: Optional[float] = None,
    ) -> ThreatEvaluationResult:
        """Compute atomic threat signals, score (0-100), and explainable reasoning."""
        signals: List[ThreatSignal] = []
        raw_score = 0.0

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

        # 2. Spatial & Boundary Incursions
        if in_restricted_zone:
            w = self.rules.get_signal_weight("restricted_zone") or 35
            signals.append(
                ThreatSignal(
                    name="restricted_zone",
                    label=get_reason_label("restricted_zone"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        if is_near_fence:
            w = self.rules.get_signal_weight("near_virtual_fence") or 20
            signals.append(
                ThreatSignal(
                    name="near_virtual_fence",
                    label=get_reason_label("near_virtual_fence"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        if is_fence_crossed:
            w = self.rules.get_signal_weight("virtual_fence_crossing") or 45
            signals.append(
                ThreatSignal(
                    name="virtual_fence_crossing",
                    label=get_reason_label("virtual_fence_crossing"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # 3. Kinematics, Behavior, and Actions
        if is_toward_fence:
            w = self.rules.get_signal_weight("toward_fence") or 20
            signals.append(
                ThreatSignal(
                    name="toward_fence",
                    label=get_reason_label("toward_fence"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w
        elif is_away_from_fence:
            w = self.rules.get_signal_weight("away_from_fence") or -10
            signals.append(
                ThreatSignal(
                    name="away_from_fence",
                    label=get_reason_label("away_from_fence"),
                    active=True,
                    weight=abs(int(w)),
                )
            )
            raw_score += (w if w < 0 else -w)

        if is_loitering or dwell_seconds >= 12.0:
            if in_restricted_zone or is_near_fence or (is_night and not is_away_from_fence):
                w = self.rules.get_signal_weight("loitering") or 20
                signals.append(
                    ThreatSignal(
                        name="loitering",
                        label=f"Perimeter Loitering ({int(dwell_seconds)}s)" if dwell_seconds > 0 else get_reason_label("loitering"),
                        active=True,
                        weight=w,
                    )
                )
                raw_score += w
            else:
                signals.append(
                    ThreatSignal(
                        name="nominal_presence",
                        label=f"Stationary Presence ({int(dwell_seconds)}s)" if dwell_seconds > 0 else get_reason_label("nominal_presence"),
                        active=True,
                        weight=0,
                    )
                )

        if is_sudden_acceleration:
            w = self.rules.get_signal_weight("sudden_acceleration") or 25
            signals.append(
                ThreatSignal(
                    name="sudden_acceleration",
                    label=get_reason_label("sudden_acceleration"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w
        elif is_running:
            w = self.rules.get_signal_weight("running") or 20
            signals.append(
                ThreatSignal(
                    name="running",
                    label=get_reason_label("running"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        if is_erratic_movement:
            w = self.rules.get_signal_weight("erratic_movement") or 15
            signals.append(
                ThreatSignal(
                    name="erratic_movement",
                    label=get_reason_label("erratic_movement"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        if is_stealth_crawling:
            w = self.rules.get_signal_weight("stealth_crawling") or 25
            signals.append(
                ThreatSignal(
                    name="stealth_crawling",
                    label=get_reason_label("stealth_crawling"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        if is_group_cluster:
            w = self.rules.get_signal_weight("group_cluster") or 15
            signals.append(
                ThreatSignal(
                    name="group_cluster",
                    label=get_reason_label("group_cluster"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # 4. Temporal & Environmental Context
        if is_night:
            w = self.rules.get_signal_weight("night_movement") or 15
            signals.append(
                ThreatSignal(
                    name="night_movement",
                    label=get_reason_label("night_movement"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # 5. Predictive Time-To-Fence (TTF)
        if ttf_seconds is not None and ttf_seconds > 0.0:
            if ttf_seconds <= 15.0:
                w = self.rules.get_signal_weight("time_to_fence_critical") or 25
                signals.append(
                    ThreatSignal(
                        name="time_to_fence_critical",
                        label=f"Imminent Breach ({int(ttf_seconds)}s TTF)",
                        active=True,
                        weight=w,
                    )
                )
                raw_score += w
            elif ttf_seconds <= 30.0:
                w = self.rules.get_signal_weight("time_to_fence_warning") or 15
                signals.append(
                    ThreatSignal(
                        name="time_to_fence_warning",
                        label=f"Perimeter Approach ({int(ttf_seconds)}s TTF)",
                        active=True,
                        weight=w,
                    )
                )
                raw_score += w

        # 6. Specialist AI & Cross-Camera
        if has_cross_camera:
            w = self.rules.get_signal_weight("cross_camera_confirmed") or self.rules.get_signal_weight("cross_camera_confirmation") or 20
            signals.append(
                ThreatSignal(
                    name="cross_camera_confirmation",
                    label=get_reason_label("cross_camera_confirmation"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        if is_blacklisted_plate:
            w = self.rules.get_signal_weight("blacklisted_plate") or 35
            signals.append(
                ThreatSignal(
                    name="blacklisted_plate",
                    label=get_reason_label("blacklisted_plate"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        if is_unauthorized_vehicle:
            w = self.rules.get_signal_weight("unauthorized_vehicle") or 25
            signals.append(
                ThreatSignal(
                    name="unauthorized_vehicle",
                    label=get_reason_label("unauthorized_vehicle"),
                    active=True,
                    weight=w,
                )
            )
            raw_score += w

        # 7. Synergies (Compound High-Risk Action Combinations)
        if in_restricted_zone and is_night and is_toward_fence:
            raw_score *= 1.25

        if is_stealth_crawling and (is_near_fence or in_restricted_zone):
            raw_score *= 1.30

        if is_blacklisted_plate and in_restricted_zone:
            raw_score *= 1.25

        if (is_running or is_sudden_acceleration) and is_unauthorized_vehicle and in_restricted_zone:
            raw_score *= 1.35

        # 8. Mitigations & Dampeners
        if is_whitelisted_patrol:
            damp = self.rules.get_signal_weight("whitelisted_patrol") or -50
            raw_score = max(0.0, raw_score + (damp if damp < 0 else -damp))
            signals.append(
                ThreatSignal(
                    name="whitelisted_patrol",
                    label=get_reason_label("whitelisted_patrol"),
                    active=True,
                    weight=abs(int(damp)),
                )
            )

        if is_degraded_quality:
            raw_score = max(0.0, raw_score - 10.0)

        # Confidence handling & clamping [0, 100]
        clamped_score = min(100, max(0, int(round(raw_score))))

        # Severity determination from YAML thresholds
        severity = classify_severity(clamped_score, self.rules.thresholds)

        # Build explainability lists (ignoring base_detection and nominal_presence in human list if other critical signals active)
        active_signals = [s for s in signals if s.active]
        reasons = [s.name for s in active_signals if s.name not in ("base_detection", "nominal_presence", "stationary_resting")]
        if not reasons:
            reasons = ["base_detection"]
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
