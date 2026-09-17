"""Unit tests for the integrated ContextEngine."""
import numpy as np
import pytest
from apps.inference.context.context_engine import ContextEngine
from apps.inference.context.night import is_night, compute_frame_luminance
from apps.inference.context.schemas import DirectionState, MovementState, MovementSpeedCategory


def test_night_checker():
    # Operational night hours: 19:00 to 06:00
    assert is_night("2026-09-07T21:30:00", night_start_str="19:00", night_end_str="06:00") is True
    assert is_night("2026-09-07T02:15:00", night_start_str="19:00", night_end_str="06:00") is True
    assert is_night("2026-09-07T12:00:00", night_start_str="19:00", night_end_str="06:00") is False
    assert is_night("2026-09-07T07:00:00", night_start_str="19:00", night_end_str="06:00") is False


def test_night_luminance_checker():
    # Bright daytime synthetic frame
    bright_frame = np.full((100, 100, 3), 180, dtype=np.uint8)
    assert compute_frame_luminance(bright_frame) > 100.0
    assert is_night(timestamp_input="2026-09-07T12:00:00", frame=bright_frame) is False

    # Dark / IR night synthetic frame
    dark_frame = np.full((100, 100, 3), 25, dtype=np.uint8)
    assert compute_frame_luminance(dark_frame) < 40.0
    assert is_night(timestamp_input="2026-09-07T12:00:00", frame=dark_frame) is True


def test_context_engine_full_flow():
    mock_zones_config = {
        "zones": {
            "CAM-01": {
                "restricted_polygons": [
                    {
                        "name": "Buffer Zone Alpha",
                        "points": [[100, 200], [500, 200], [500, 600], [100, 600]],
                        "severity_multiplier": 1.25,
                    }
                ],
                "virtual_fences": [
                    {
                        "name": "Perimeter Fence Alpha",
                        "line": [[100, 200], [500, 200]],
                        "proximity_threshold_pixels": 80.0,
                    }
                ],
            }
        }
    }

    engine = ContextEngine(
        zones_config_path=mock_zones_config,
        rules_config_path="configs/threat_rules.yaml",
        night_start="19:00",
        night_end="06:00",
    )

    # Observation 1: CAM-01, track P101 outside restricted zone (daytime)
    res1 = engine.analyze(
        camera_id="CAM-01",
        track_id="P101",
        bbox=(20, 20, 40, 50),
        timestamp="2026-09-07T12:00:00",
        object_type="person",
    )
    assert res1.in_restricted_zone is False
    assert res1.is_night is False

    # Observation 2: CAM-01, track P104 moving inside Buffer Zone Alpha
    # Ground contact at (300, 300) then (300, 240) approaching fence at [100, 200] -> [500, 200]
    engine.analyze(
        camera_id="CAM-01",
        track_id="P104",
        bbox=(250, 200, 350, 300),
        timestamp="2026-09-07T21:00:00",
        object_type="person",
    )
    res2 = engine.analyze(
        camera_id="CAM-01",
        track_id="P104",
        bbox=(250, 140, 350, 240),
        timestamp="2026-09-07T21:00:01",
        object_type="person",
    )
    assert res2.in_restricted_zone is True
    assert res2.zone_name == "Buffer Zone Alpha"
    assert res2.is_night is True
    assert res2.near_fence is True
    assert res2.direction == DirectionState.TOWARD_FENCE
