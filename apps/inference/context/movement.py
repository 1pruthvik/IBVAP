"""Track trajectory management, velocity estimation, dwell/loitering, and movement direction."""
import math
from collections import deque
from typing import Dict, List, Optional, Tuple, Deque
from .schemas import (
    TrackHistoryPoint,
    DirectionState,
    MovementState,
    MovementSpeedCategory,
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
    """Computes velocity vectors, movement direction relative to fence, sudden acceleration, and dwell/loitering."""

    def __init__(
        self,
        min_movement_speed_px: float = 3.0,
        loitering_radius_px: float = 50.0,
        min_dwell_seconds: float = 12.0,
    ):
        self.min_movement_speed_px = min_movement_speed_px
        self.loitering_radius_px = loitering_radius_px
        self.min_dwell_seconds = min_dwell_seconds
        # track_id -> (anchor_x, anchor_y, anchor_timestamp)
        self._loiter_anchors: Dict[str, Tuple[float, float, float]] = {}

    def clear(self):
        """Clear all tracked loiter anchors."""
        self._loiter_anchors.clear()

    def remove_track(self, track_id: str):
        """Remove state for track."""
        self._loiter_anchors.pop(track_id, None)

    def analyze_movement(
        self,
        history: List[TrackHistoryPoint],
        track_id: str = "",
        fence: Optional[VirtualFenceConfig] = None,
    ) -> Tuple[MovementState, MovementSpeedCategory, DirectionState, float, bool, bool, bool, float, float]:
        """Compute comprehensive movement metrics from trajectory history.
        
        Returns:
            (
                movement_state,
                speed_category,
                direction_state,
                speed_pixels_per_sec,
                is_running,
                is_sudden_acceleration,
                is_loitering,
                dwell_seconds,
                approach_velocity
            )
        """
        if len(history) < 2:
            return (
                MovementState.UNKNOWN,
                MovementSpeedCategory.STATIONARY,
                DirectionState.UNKNOWN,
                0.0,
                False,
                False,
                False,
                0.0,
                0.0,
            )

        p_first = history[0]
        p_last = history[-1]
        dt_total = p_last.timestamp - p_first.timestamp

        if dt_total <= 0.0:
            return (
                MovementState.UNKNOWN,
                MovementSpeedCategory.STATIONARY,
                DirectionState.UNKNOWN,
                0.0,
                False,
                False,
                False,
                0.0,
                0.0,
            )

        # 1. Calculate smoothed velocity over recent points
        inst_speeds = []
        headings = []
        for i in range(1, len(history)):
            t_prev = history[i - 1].timestamp
            t_curr = history[i].timestamp
            dt = t_curr - t_prev
            if dt > 0.001:
                dx = history[i].foot_point[0] - history[i - 1].foot_point[0]
                dy = history[i].foot_point[1] - history[i - 1].foot_point[1]
                speed = math.hypot(dx, dy) / dt
                inst_speeds.append(speed)
                if math.hypot(dx, dy) > 1.5:
                    headings.append(math.atan2(dy, dx))

        if not inst_speeds:
            avg_speed = 0.0
            recent_speed = 0.0
            baseline_speed = 0.0
        else:
            # Weighted average favoring recent points
            weights = [1.0 + (idx / len(inst_speeds)) for idx in range(len(inst_speeds))]
            avg_speed = sum(s * w for s, w in zip(inst_speeds, weights)) / sum(weights)
            recent_window = inst_speeds[-min(4, len(inst_speeds)):]
            recent_speed = sum(recent_window) / len(recent_window)
            baseline_window = inst_speeds[:max(1, len(inst_speeds) - 4)]
            baseline_speed = sum(baseline_window) / len(baseline_window)

        # 2. Speed Classification
        if avg_speed < self.min_movement_speed_px:
            mov_state = MovementState.STATIONARY
            speed_cat = MovementSpeedCategory.STATIONARY
        elif avg_speed < 30.0:
            mov_state = MovementState.MOVING
            speed_cat = MovementSpeedCategory.SLOW_WALK
        elif avg_speed < 85.0:
            mov_state = MovementState.MOVING
            speed_cat = MovementSpeedCategory.NORMAL_TRANSIT
        elif avg_speed < 180.0:
            mov_state = MovementState.MOVING
            speed_cat = MovementSpeedCategory.RUNNING_SPRINT
        else:
            mov_state = MovementState.MOVING
            speed_cat = MovementSpeedCategory.HIGH_SPEED_TRANSIT

        is_running = (avg_speed >= 85.0)

        # 3. Sudden Acceleration Detection (e.g. abrupt sprint/burst from standing or slow walk)
        is_sudden_accel = False
        if len(inst_speeds) >= 4:
            speed_delta = recent_speed - baseline_speed
            if speed_delta >= 40.0 and recent_speed >= 65.0:
                is_sudden_accel = True

        # 4. Continuous Dwell & Loitering Analysis
        curr_x, curr_y = p_last.foot_point
        curr_t = p_last.timestamp

        if track_id:
            if track_id not in self._loiter_anchors:
                self._loiter_anchors[track_id] = (curr_x, curr_y, curr_t)
            
            anchor_x, anchor_y, anchor_t = self._loiter_anchors[track_id]
            dist_to_anchor = math.hypot(curr_x - anchor_x, curr_y - anchor_y)
            
            if dist_to_anchor > self.loitering_radius_px:
                # Target moved beyond loitering boundary; reset anchor
                self._loiter_anchors[track_id] = (curr_x, curr_y, curr_t)
                dwell_seconds = 0.0
            else:
                dwell_seconds = max(0.0, curr_t - anchor_t)
        else:
            # Fallback when track_id not supplied
            dwell_start = curr_t
            for pt in reversed(history):
                if math.hypot(pt.foot_point[0] - curr_x, pt.foot_point[1] - curr_y) <= self.loitering_radius_px:
                    dwell_start = pt.timestamp
                else:
                    break
            dwell_seconds = max(0.0, curr_t - dwell_start)

        is_loitering = (dwell_seconds >= self.min_dwell_seconds)

        # 5. Virtual Fence Direction & Approach Velocity
        direction_state = DirectionState.UNKNOWN
        approach_vel = 0.0
        if fence is not None and len(history) >= 2:
            direction_state, approach_vel = self._calculate_fence_direction_and_velocity(
                history, fence, mov_state
            )

        return (
            mov_state,
            speed_cat,
            direction_state,
            round(avg_speed, 2),
            is_running,
            is_sudden_accel,
            is_loitering,
            round(dwell_seconds, 1),
            round(approach_vel, 2),
        )

    def _calculate_fence_direction_and_velocity(
        self,
        history: List[TrackHistoryPoint],
        fence: VirtualFenceConfig,
        movement_state: MovementState,
    ) -> Tuple[DirectionState, float]:
        """Evaluate approach velocity and direction vector relative to virtual fence line."""
        if len(history) < 2:
            return DirectionState.UNKNOWN, 0.0

        baseline_idx = max(0, len(history) - 6)
        early_pt = history[baseline_idx]
        curr_pt = history[-1]
        dt = curr_pt.timestamp - early_pt.timestamp

        early_dist, _ = point_to_line_segment_distance(early_pt.foot_point, fence.line)
        curr_dist, _ = point_to_line_segment_distance(curr_pt.foot_point, fence.line)

        if dt > 0.001:
            # Positive approach_vel means closing in on the fence
            approach_vel = (early_dist - curr_dist) / dt
        else:
            approach_vel = 0.0

        proximity_limit = max(100.0, fence.proximity_threshold_pixels * 1.5)

        if approach_vel > 4.0 and curr_dist <= proximity_limit:
            return DirectionState.TOWARD_FENCE, approach_vel
        elif approach_vel < -4.0:
            return DirectionState.AWAY_FROM_FENCE, approach_vel
        else:
            if movement_state == MovementState.STATIONARY:
                return DirectionState.STATIONARY, 0.0
            return DirectionState.PARALLEL_FENCE, approach_vel
