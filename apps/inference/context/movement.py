"""Track trajectory management, velocity estimation, dwell/loitering, and movement direction."""
import math
from collections import deque
from typing import Dict, List, Optional, Tuple, Deque
from .schemas import (
    TrackHistoryPoint,
    DirectionState,
    MovementState,
    VirtualFenceConfig,
)
from .geometry import (
    get_bottom_center,
    point_to_line_segment_distance,
)


class TrackHistoryManager:
    """Maintains a bounded sliding window of spatial-temporal observations per track."""

    def __init__(self, max_history_seconds: float = 30.0, min_history_points: int = 3):
        self.max_history_seconds = max_history_seconds
        self.min_history_points = min_history_points
        # track_id -> Deque of TrackHistoryPoint
        self._tracks: Dict[str, Deque[TrackHistoryPoint]] = {}

    def update_track(
        self,
        track_id: str,
        timestamp_epoch: float,
        bbox: Tuple[int, int, int, int],
        confidence: float = 1.0,
    ) -> List[TrackHistoryPoint]:
        """Record a new observation and purge older records outside the time window."""
        foot_point = get_bottom_center(bbox)
        point = TrackHistoryPoint(
            timestamp=timestamp_epoch,
            bbox=bbox,
            foot_point=foot_point,
            confidence=confidence,
        )

        if track_id not in self._tracks:
            self._tracks[track_id] = deque()

        history = self._tracks[track_id]
        history.append(point)

        # Purge records older than window
        cutoff = timestamp_epoch - self.max_history_seconds
        while history and history[0].timestamp < cutoff:
            history.popleft()

        return list(history)

    def get_history(self, track_id: str) -> List[TrackHistoryPoint]:
        """Get history points for a track."""
        if track_id not in self._tracks:
            return []
        return list(self._tracks[track_id])

    def remove_track(self, track_id: str):
        """Remove a track when lost or terminated."""
        self._tracks.pop(track_id, None)

    def clear(self):
        """Clear all active tracks."""
        self._tracks.clear()


class MovementEngine:
    """Computes velocity vectors, movement direction relative to fence, and dwell/loitering."""

    def __init__(
        self,
        min_movement_speed_px: float = 1.0,
        loitering_radius_px: float = 50.0,
        min_dwell_seconds: float = 20.0,
    ):
        self.min_movement_speed_px = min_movement_speed_px
        self.loitering_radius_px = loitering_radius_px
        self.min_dwell_seconds = min_dwell_seconds
        # track_id -> first_seen_timestamp
        self._first_seen: Dict[str, float] = {}
        # track_id -> (anchor_x, anchor_y, anchor_timestamp)
        self._loiter_anchors: Dict[str, Tuple[float, float, float]] = {}

    def clear(self):
        """Clear all tracked first seen and loiter anchors."""
        self._first_seen.clear()
        self._loiter_anchors.clear()

    def analyze_movement(
        self,
        history: List[TrackHistoryPoint],
        fence: Optional[VirtualFenceConfig] = None,
    ) -> Tuple[MovementState, DirectionState, float, bool, float]:
        """Compute movement metrics from trajectory history.
        
        Returns:
            (movement_state, direction_state, speed_pixels_per_sec, is_loitering, dwell_seconds)
        """
        if len(history) < 2:
            return MovementState.UNKNOWN, DirectionState.UNKNOWN, 0.0, False, 0.0

        p_first = history[0]
        p_last = history[-1]
        dt_total = p_last.timestamp - p_first.timestamp

        if dt_total <= 0.0:
            return MovementState.UNKNOWN, DirectionState.UNKNOWN, 0.0, False, 0.0

        # Calculate smoothed velocity over recent points
        speeds = []
        for i in range(1, len(history)):
            t_prev = history[i - 1].timestamp
            t_curr = history[i].timestamp
            dt = t_curr - t_prev
            if dt > 0:
                dx = history[i].foot_point[0] - history[i - 1].foot_point[0]
                dy = history[i].foot_point[1] - history[i - 1].foot_point[1]
                inst_speed = math.hypot(dx, dy) / dt
                speeds.append(inst_speed)

        avg_speed = sum(speeds) / len(speeds) if speeds else 0.0

        # Determine general movement state
        if avg_speed < self.min_movement_speed_px:
            movement_state = MovementState.STATIONARY
        else:
            movement_state = MovementState.MOVING

        # Loitering / Dwell detection (only valid for stationary or lingering targets)
        current_x, current_y = p_last.foot_point
        dwell_start_time = p_last.timestamp
        if movement_state == MovementState.MOVING and avg_speed >= 8.0:
            dwell_seconds = 0.0
            is_loitering = False
        else:
            for pt in reversed(history):
                dist_from_current = math.hypot(pt.foot_point[0] - current_x, pt.foot_point[1] - current_y)
                if dist_from_current <= self.loitering_radius_px:
                    dwell_start_time = pt.timestamp
                else:
                    break
            dwell_seconds = max(0.0, p_last.timestamp - dwell_start_time)
            is_loitering = dwell_seconds >= self.min_dwell_seconds

        # Movement direction relative to Virtual Fence
        direction_state = DirectionState.UNKNOWN
        if fence is not None:
            direction_state = self._calculate_fence_direction(history, fence, movement_state)

        return movement_state, direction_state, round(avg_speed, 2), is_loitering, round(dwell_seconds, 1)

    def _calculate_fence_direction(
        self,
        history: List[TrackHistoryPoint],
        fence: VirtualFenceConfig,
        movement_state: MovementState,
    ) -> DirectionState:
        """Evaluate whether trajectory is approaching, moving away, or parallel to virtual fence line."""
        if len(history) < 2:
            return DirectionState.UNKNOWN

        # Compare baseline point (early in history window) with current position
        baseline_idx = max(0, len(history) - 5)
        early_pt = history[baseline_idx]
        curr_pt = history[-1]

        early_dist, _ = point_to_line_segment_distance(early_pt.foot_point, fence.line)
        curr_dist, _ = point_to_line_segment_distance(curr_pt.foot_point, fence.line)

        delta_dist = curr_dist - early_dist
        
        # A decrease in distance indicates moving toward fence only when in actionable perimeter vicinity
        proximity_limit = max(80.0, fence.proximity_threshold_pixels * 1.4)
        if delta_dist < -3.0 and curr_dist <= proximity_limit:
            return DirectionState.TOWARD_FENCE
        elif delta_dist > 3.0:
            return DirectionState.AWAY_FROM_FENCE
        else:
            if movement_state == MovementState.STATIONARY:
                return DirectionState.STATIONARY
            return DirectionState.PARALLEL_FENCE
