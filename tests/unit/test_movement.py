"""Unit tests for trajectory history, movement analysis, direction, and dwell."""
import pytest
from apps.inference.context.schemas import (
    TrackHistoryPoint,
    DirectionState,
    MovementState,
    MovementSpeedCategory,
    VirtualFenceConfig,
)
from apps.inference.context.movement import TrackHistoryManager, MovementEngine


def test_track_history_manager_sliding_window():
    manager = TrackHistoryManager(max_history_seconds=5.0)

    # Insert points at t=0, t=2, t=4, t=7
    manager.update_track("P101", 1000.0, (100, 100, 150, 200))
    manager.update_track("P101", 1002.0, (105, 100, 155, 200))
    manager.update_track("P101", 1004.0, (110, 100, 160, 200))
    
    hist = manager.get_history("P101")
    assert len(hist) == 3

    # Add point at t=7 (delta from t=0 is 7s > 5s window) -> t=0 should be evicted
    manager.update_track("P101", 1007.0, (120, 100, 170, 200))
    hist2 = manager.get_history("P101")
    assert len(hist2) == 3
    assert hist2[0].timestamp == 1002.0
    assert hist2[-1].timestamp == 1007.0


def test_movement_engine_stationary_and_moving():
    engine = MovementEngine(min_movement_speed_px=5.0)

    # Stationary history
    stat_history = [
        TrackHistoryPoint(timestamp=10.0, bbox=(100, 100, 150, 200), foot_point=(125.0, 200.0)),
        TrackHistoryPoint(timestamp=11.0, bbox=(100, 100, 150, 200), foot_point=(125.0, 200.0)),
        TrackHistoryPoint(timestamp=12.0, bbox=(101, 100, 151, 200), foot_point=(126.0, 200.0)),
    ]
    mov_state, speed_cat, dir_state, speed, is_run, is_acc, is_loitering, dwell, app_vel = engine.analyze_movement(stat_history)
    assert mov_state == MovementState.STATIONARY
    assert speed < 5.0

    # Moving history (moving downward 20px per second)
    mov_history = [
        TrackHistoryPoint(timestamp=10.0, bbox=(100, 100, 150, 200), foot_point=(125.0, 200.0)),
        TrackHistoryPoint(timestamp=11.0, bbox=(100, 120, 150, 220), foot_point=(125.0, 220.0)),
        TrackHistoryPoint(timestamp=12.0, bbox=(100, 140, 150, 240), foot_point=(125.0, 240.0)),
    ]
    mov_state_2, speed_cat_2, _, speed_2, _, _, _, _, _ = engine.analyze_movement(mov_history)
    assert mov_state_2 == MovementState.MOVING
    assert pytest.approx(speed_2, 0.5) == 20.0


def test_movement_engine_direction_toward_fence():
    engine = MovementEngine()
    fence = VirtualFenceConfig(
        name="Border Line",
        line=((0.0, 500.0), (1000.0, 500.0)),
        proximity_threshold_pixels=80.0
    )

    # History moving from y=200 toward y=400 (closer to fence at y=500)
    history_toward = [
        TrackHistoryPoint(timestamp=1.0, bbox=(100, 100, 150, 200), foot_point=(125.0, 200.0)),
        TrackHistoryPoint(timestamp=2.0, bbox=(100, 200, 150, 300), foot_point=(125.0, 300.0)),
        TrackHistoryPoint(timestamp=3.0, bbox=(100, 300, 150, 400), foot_point=(125.0, 400.0)),
    ]
    _, _, dir_state, _, _, _, _, _, app_vel = engine.analyze_movement(history_toward, fence=fence)
    assert dir_state == DirectionState.TOWARD_FENCE
    assert app_vel > 0.0

    # History moving away from y=400 toward y=200
    history_away = [
        TrackHistoryPoint(timestamp=1.0, bbox=(100, 300, 150, 400), foot_point=(125.0, 400.0)),
        TrackHistoryPoint(timestamp=2.0, bbox=(100, 200, 150, 300), foot_point=(125.0, 300.0)),
        TrackHistoryPoint(timestamp=3.0, bbox=(100, 100, 150, 200), foot_point=(125.0, 200.0)),
    ]
    _, _, dir_away, _, _, _, _, _, app_away = engine.analyze_movement(history_away, fence=fence)
    assert dir_away == DirectionState.AWAY_FROM_FENCE
    assert app_away < 0.0


def test_dwell_and_loitering():
    engine = MovementEngine(loitering_radius_px=50.0, min_dwell_seconds=20.0)

    # Track stays inside a small 10px area for 25 seconds
    history_loiter = [
        TrackHistoryPoint(timestamp=0.0, bbox=(100, 100, 150, 200), foot_point=(125.0, 200.0)),
        TrackHistoryPoint(timestamp=10.0, bbox=(102, 100, 152, 200), foot_point=(127.0, 200.0)),
        TrackHistoryPoint(timestamp=25.0, bbox=(105, 100, 155, 200), foot_point=(130.0, 200.0)),
    ]
    _, _, _, _, _, _, is_loitering, dwell_seconds, _ = engine.analyze_movement(history_loiter)
    assert is_loitering is True
    assert dwell_seconds >= 20.0
