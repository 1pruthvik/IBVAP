"""Comprehensive Unit tests for IBVAP Threat Fusion Engine."""
from apps.inference.threat.threat_engine import ThreatFusionEngine


def test_baseline_person_threat():
    engine = ThreatFusionEngine()
    score, severity, reasons, sub = engine.compute_threat(
        object_type="person",
        detection_confidence=0.9,
        in_restricted_zone=False
    )
    assert score <= 20
    assert severity == "LOW"


def test_critical_multi_combination_threat():
    engine = ThreatFusionEngine()
    score, severity, reasons, sub = engine.compute_threat(
        object_type="person",
        detection_confidence=1.0,
        in_restricted_zone=True,
        is_night=True,
        direction_toward_fence=True,
        is_loitering=True,
        has_cross_camera_match=True,
        is_near_fence=True,
        ttf_seconds=10
    )
    assert score >= 85
    assert severity == "CRITICAL"
    assert any("restricted" in r.lower() for r in reasons)
    assert any("fence" in r.lower() for r in reasons)
    assert any("night" in r.lower() for r in reasons)


def test_stealth_crawling_synergy():
    engine = ThreatFusionEngine()
    score, severity, reasons, sub = engine.compute_threat(
        object_type="person",
        detection_confidence=0.95,
        is_stealth_crawling=True,
        is_near_fence=True,
        is_night=True
    )
    assert score >= 70
    assert severity in ["HIGH", "CRITICAL"]
    assert any("crawling" in r.lower() for r in reasons)


def test_blacklisted_vehicle_threat():
    engine = ThreatFusionEngine()
    score, severity, reasons, sub = engine.compute_threat(
        object_type="vehicle",
        detection_confidence=0.95,
        in_restricted_zone=True,
        is_blacklisted_plate=True,
        is_sudden_acceleration=True
    )
    assert score >= 85
    assert severity == "CRITICAL"
    assert any("blacklisted" in r.lower() for r in reasons)


def test_whitelisted_patrol_dampener():
    engine = ThreatFusionEngine()
    # Guard walking at night in restricted zone
    score, severity, reasons, sub = engine.compute_threat(
        object_type="person",
        detection_confidence=0.95,
        in_restricted_zone=True,
        is_night=True,
        is_whitelisted_patrol=True
    )
    # Whitelist reduces threat significantly
    assert score <= 30
    assert severity == "LOW"
    assert any("patrol" in r.lower() for r in reasons)


def test_threat_event_structure():
    engine = ThreatFusionEngine()
    event = engine.evaluate_track_event(
        camera_id="CAM-01",
        track_id="P104",
        object_type="person",
        bbox=(100, 200, 180, 450),
        confidence=0.94,
        in_restricted_zone=True,
        direction_toward_fence=True,
        ttf_seconds=12
    )
    assert event.camera_id == "CAM-01"
    assert event.track_id == "P104"
    assert event.threat_score >= 50
    assert event.ttf_status == "critical"
    assert len(event.reasons) > 0


def test_person_sitting_simply_in_safe_area():
    """Verify that a person sitting or resting in a safe/unrestricted area is NOT flagged as a threat."""
    engine = ThreatFusionEngine()
    score, severity, reasons, sub = engine.compute_threat(
        object_type="person",
        detection_confidence=0.92,
        in_restricted_zone=False,
        is_near_fence=False,
        direction_toward_fence=False,
        is_loitering=True,       # Dwell >= 12s while sitting still
        is_stealth_crawling=False
    )
    # Must remain low nominal score (10 PTS) with LOW severity
    assert score == 10
    assert severity == "LOW"
    assert "stealth_crawling" not in reasons
    assert "loitering" not in reasons

