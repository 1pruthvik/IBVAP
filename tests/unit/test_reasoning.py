"""Unit tests for threat reasoning and human-readable explanation generation."""
from apps.inference.threat.schemas import ThreatSignal
from apps.inference.threat.reasoning import get_reason_label, build_explanation_list, REASON_LABELS
from apps.inference.threat.threat_engine import ThreatFusionEngine


def test_reason_labels_mapping():
    assert get_reason_label("restricted_zone") == "Restricted Area Incursion"
    assert get_reason_label("night_movement") == "Low-Light / Night Operation"
    assert get_reason_label("toward_fence") == "Approaching Perimeter Boundary"
    assert get_reason_label("loitering") == "Prolonged Loitering / Lingering"
    assert get_reason_label("cross_camera_confirmation") == "Cross-Camera Target Re-Identified"
    assert get_reason_label("near_virtual_fence") == "Perimeter Fence Proximity"


def test_build_explanation_list():
    signals = [
        ThreatSignal(name="restricted_zone", label="Restricted Area Incursion", active=True, weight=35),
        ThreatSignal(name="night_movement", label="Low-Light / Night Operation", active=True, weight=15),
        ThreatSignal(name="toward_fence", label="Approaching Perimeter Boundary", active=False, weight=20),
    ]
    reasons = build_explanation_list(signals)
    assert reasons == ["Restricted Area Incursion", "Low-Light / Night Operation"]


def test_threat_engine_score_bounds_and_severity():
    engine = ThreatFusionEngine()
    
    # 1. Base person only -> LOW
    score, sev, reasons, _ = engine.compute_threat(object_type="person", confidence=0.9)
    assert score <= 25
    assert sev == "LOW"
    assert reasons == ["base_detection"]

    # 2. Person + Restricted Zone + Night -> MEDIUM / HIGH
    score_high, sev_high, reasons_high, _ = engine.compute_threat(
        object_type="person",
        in_restricted_zone=True,
        is_night=True,
        confidence=0.9,
    )
    # 10 + 35 + 15 = 60
    assert score_high == 60
    assert "restricted_zone" in reasons_high
    assert "night_movement" in reasons_high

    # 3. All signals active -> CRITICAL (capped at 100)
    score_crit, sev_crit, reasons_crit, _ = engine.compute_threat(
        object_type="person",
        in_restricted_zone=True,
        is_night=True,
        is_toward_fence=True,
        is_loitering=True,
        has_cross_camera=True,
        is_near_fence=True,
        confidence=0.85,  # Detection confidence should NOT destroy legitimate critical threat
    )
    assert score_crit >= 85
    assert score_crit <= 100
    assert sev_crit == "CRITICAL"
    assert len(reasons_crit) == 6
