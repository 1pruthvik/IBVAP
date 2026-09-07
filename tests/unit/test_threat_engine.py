"""Unit tests for Threat Fusion Engine."""
from apps.inference.threat.threat_engine import ThreatFusionEngine


def test_baseline_person_threat():
    engine = ThreatFusionEngine()
    score, severity, reasons = engine.compute_threat(
        object_type="person",
        confidence=0.9,
        in_restricted_zone=False
    )
    assert score < 25
    assert severity == "LOW"
    assert len(reasons) == 0


def test_critical_fused_threat():
    engine = ThreatFusionEngine()
    score, severity, reasons = engine.compute_threat(
        object_type="person",
        confidence=1.0,
        in_restricted_zone=True,
        is_night=True,
        is_toward_fence=True,
        is_loitering=True,
        has_cross_camera=True,
        is_near_fence=True
    )
    assert score >= 85
    assert severity == "CRITICAL"
    assert "restricted_zone" in reasons
    assert "toward_fence" in reasons
    assert "night_movement" in reasons
