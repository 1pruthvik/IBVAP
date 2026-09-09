"""Unit tests for Estimated Time-To-Fence (TTF) calculation and smoothing."""
import pytest
from apps.inference.context.schemas import (
    TrackHistoryPoint,
    DirectionState,
    MovementState,
    TTFStatus,
    VirtualFenceConfig,
)
from apps.inference.context.time_to_fence import TimeToFenceEngine


def test_ttf_valid_approach():
    ttf_engine = TimeToFenceEngine(smoothing_window=3)
    fence = VirtualFenceConfig(
        name="Border Fence",
        line=((0.0, 500.0), (1000.0, 500.0)),
        proximity_threshold_pixels=80.0,
    )

    # Entity is moving at 10 px/sec towards y=500.
    # At t=0, foot_point is (100, 300) -> distance to fence = 200 px.
    # At t=10, foot_point is (100, 400) -> distance to fence = 100 px.
    # Approach speed = (200 - 100) / 10 = 10 px/sec.
    # Remaining distance = 100 px -> TTF = 100 / 10 = 10.0 seconds.
    history = [
        TrackHistoryPoint(timestamp=0.0, bbox=(80, 200, 120, 300), foot_point=(100.0, 300.0)),
        TrackHistoryPoint(timestamp=5.0, bbox=(80, 250, 120, 350), foot_point=(100.0, 350.0)),
        TrackHistoryPoint(timestamp=10.0, bbox=(80, 300, 120, 400), foot_point=(100.0, 400.0)),
    ]

    ttf_sec, status = ttf_engine.compute_ttf(
        track_id="P101",
        history=history,
        fence=fence,
        direction=DirectionState.TOWARD_FENCE,
        movement_state=MovementState.MOVING,
    )

    assert status == TTFStatus.ESTIMATE_AVAILABLE
    assert ttf_sec is not None
    assert pytest.approx(ttf_sec, 0.5) == 10.0


def test_ttf_stationary_target():
    ttf_engine = TimeToFenceEngine()
    fence = VirtualFenceConfig(
        name="Border Fence",
        line=((0.0, 500.0), (1000.0, 500.0)),
    )
    history = [
        TrackHistoryPoint(timestamp=0.0, bbox=(80, 200, 120, 300), foot_point=(100.0, 300.0)),
        TrackHistoryPoint(timestamp=2.0, bbox=(80, 200, 120, 300), foot_point=(100.0, 300.0)),
    ]

    ttf_sec, status = ttf_engine.compute_ttf(
        track_id="P102",
        history=history,
        fence=fence,
        direction=DirectionState.STATIONARY,
        movement_state=MovementState.STATIONARY,
    )

    assert status == TTFStatus.STATIONARY
    assert ttf_sec is None


def test_ttf_moving_away():
    ttf_engine = TimeToFenceEngine()
    fence = VirtualFenceConfig(
        name="Border Fence",
        line=((0.0, 500.0), (1000.0, 500.0)),
    )
    history = [
        TrackHistoryPoint(timestamp=0.0, bbox=(80, 300, 120, 400), foot_point=(100.0, 400.0)),
        TrackHistoryPoint(timestamp=2.0, bbox=(80, 200, 120, 300), foot_point=(100.0, 300.0)),
    ]

    ttf_sec, status = ttf_engine.compute_ttf(
        track_id="P103",
        history=history,
        fence=fence,
        direction=DirectionState.AWAY_FROM_FENCE,
        movement_state=MovementState.MOVING,
    )

    assert status == TTFStatus.MOVING_AWAY
    assert ttf_sec is None


def test_ttf_insufficient_history():
    ttf_engine = TimeToFenceEngine()
    fence = VirtualFenceConfig(
        name="Border Fence",
        line=((0.0, 500.0), (1000.0, 500.0)),
    )
    history = [
        TrackHistoryPoint(timestamp=0.0, bbox=(80, 300, 120, 400), foot_point=(100.0, 400.0)),
    ]

    ttf_sec, status = ttf_engine.compute_ttf(
        track_id="P104",
        history=history,
        fence=fence,
        direction=DirectionState.UNKNOWN,
        movement_state=MovementState.UNKNOWN,
    )

    assert status == TTFStatus.NOT_AVAILABLE
    assert ttf_sec is None
