"""Unit tests for the integrated ContextEngine."""
import pytest
from apps.inference.context.context_engine import ContextEngine
from apps.inference.context.night import is_night
from apps.inference.context.schemas import DirectionState, MovementState


def test_night_checker():
    # Operational night hours: 19:00 to 06:00
    assert is_night("2026-09-07T21:30:00", "19:00", "06:00") is True
    assert is_night("2026-09-07T02:15:00", "19:00", "06:00") is True
    assert is_night("2026-09-07T12:00:00", "19:00", "06:00") is False
    assert is_night("2026-09-07T07:00:00", "19:00", "06:00") is False


def test_context_engine_full_flow():
    engine = ContextEngine(
        zones_config_path="configs/zones.yaml",
        rules_config_path="configs/threat_rules.yaml",
        night_start="19:00",
        night_end="06:00",
    )

    # Observation 1: CAM-01, track P104 outside restricted zone at t=1000.0 (daytime)
    res1 = engine.analyze(
        camera_id="CAM-01",
        track_id="P104",
        bbox=(20, 20, 40, 50),
        timestamp="2026-09-07T12:00:00",
        object_type="person",
    )
    assert res1.in_restricted_zone is False
    assert res1.is_night is False

    # Observation 2: CAM-01, track P104 moving inside Buffer Zone Alpha ([100,200],[500,200],[500,600],[100,600])
    # Ground contact at (300, 400) at night
    engine.analyze(
        camera_id="CAM-01",
        track_id="P104",
        bbox=(250, 200, 350, 300),
        timestamp=1000.0,
        object_type="person",
    )
    res2 = engine.analyze(
        camera_id="CAM-01",
        track_id="P104",
        bbox=(250, 300, 350, 400),
        timestamp="2026-09-07T22:00:00",
        object_type="person",
    )
    assert res2.in_restricted_zone is True
    assert res2.zone_name == "Buffer Zone Alpha"
    assert res2.is_night is True
    assert res2.near_fence is True
