"""Estimated Time-To-Fence (TTF) Calculation and Smoothing Engine.

NOTE ON TECHNICAL LIMITATIONS:
Image-coordinate Time-To-Fence is an engineering estimate based on 2D pixel displacement.
Without camera intrinsic/extrinsic calibration and homography transformation, pixel distance
does not strictly equate to physical Euclidean meters. The system explicitly reports this
signal as 'Estimated Time-to-Fence'.
"""
from collections import deque
from typing import Dict, List, Optional, Tuple, Deque
from .schemas import (
    TrackHistoryPoint,
    DirectionState,
    MovementState,
    TTFStatus,
    VirtualFenceConfig,
)
from .geometry import point_to_line_segment_distance


class TimeToFenceEngine:
    """Computes and smooths Estimated Time-To-Fence for approaching entities."""

    def __init__(
        self,
        smoothing_window: int = 5,
        min_approach_speed_px_per_sec: float = 0.5,
        max_reasonable_ttf_seconds: float = 300.0,
    ):
        self.smoothing_window = smoothing_window
        self.min_approach_speed_px_per_sec = min_approach_speed_px_per_sec
        self.max_reasonable_ttf_seconds = max_reasonable_ttf_seconds
        # track_id -> deque of recent raw TTF estimates for smoothing
        self._ttf_history: Dict[str, Deque[float]] = {}

    def compute_ttf(
        self,
        track_id: str,
        history: List[TrackHistoryPoint],
        fence: Optional[VirtualFenceConfig],
        direction: DirectionState,
        movement_state: MovementState,
    ) -> Tuple[Optional[float], TTFStatus]:
        """Estimate the seconds remaining until the entity intersects the virtual fence line.
        
        Formula:
            Approach Velocity (v_approach) = (dist_early - dist_curr) / delta_time
            TTF = dist_curr / v_approach
        """
        if fence is None or len(history) < 2:
            return None, TTFStatus.NOT_AVAILABLE

        if movement_state == MovementState.STATIONARY:
            return None, TTFStatus.STATIONARY

        if direction == DirectionState.AWAY_FROM_FENCE:
            return None, TTFStatus.MOVING_AWAY

        curr_pt = history[-1]
        curr_dist, _ = point_to_line_segment_distance(curr_pt.foot_point, fence.line)

        # Estimate approach velocity by observing distance reduction over the history window
        baseline_idx = 0
        for i in range(len(history) - 1, -1, -1):
            if curr_pt.timestamp - history[i].timestamp >= 0.5:
                baseline_idx = i
                break

        baseline_pt = history[baseline_idx]
        dt = curr_pt.timestamp - baseline_pt.timestamp

        if dt <= 0.1:
            return None, TTFStatus.NOT_AVAILABLE

        early_dist, _ = point_to_line_segment_distance(baseline_pt.foot_point, fence.line)
        distance_closed = early_dist - curr_dist

        if distance_closed <= 0:
            return None, TTFStatus.NOT_AVAILABLE

        approach_speed = distance_closed / dt

        if approach_speed < self.min_approach_speed_px_per_sec:
            return None, TTFStatus.STATIONARY

        raw_ttf = curr_dist / approach_speed

        if raw_ttf < 0 or raw_ttf > self.max_reasonable_ttf_seconds:
            return None, TTFStatus.NOT_AVAILABLE

        # Apply smoothing window (Moving Average)
        smoothed_ttf = self._smooth_ttf(track_id, raw_ttf)
        return round(smoothed_ttf, 1), TTFStatus.ESTIMATE_AVAILABLE

    def _smooth_ttf(self, track_id: str, raw_ttf: float) -> float:
        """Apply a bounded moving average filter to reduce frame-to-frame jitter."""
        if track_id not in self._ttf_history:
            self._ttf_history[track_id] = deque(maxlen=self.smoothing_window)
        
        history = self._ttf_history[track_id]
        history.append(raw_ttf)
        return sum(history) / len(history)

    def remove_track(self, track_id: str):
        """Cleanup smoothing cache when track expires."""
        self._ttf_history.pop(track_id, None)

    def clear(self):
        """Reset all smoothing histories."""
        self._ttf_history.clear()
