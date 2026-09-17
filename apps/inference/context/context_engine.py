"""Unified Context Engine orchestrating spatial, temporal, and kinematic intelligence."""
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Union, Any
import numpy as np

from .schemas import (
    ContextAnalysisResult,
    DirectionState,
    MovementState,
    MovementSpeedCategory,
    TTFStatus,
)
from .geometry import get_bottom_center
from .movement import TrackHistoryManager, MovementEngine
from .zone_manager import ZoneManager
from .night import is_night, compute_frame_luminance
from .time_to_fence import TimeToFenceEngine


class ContextEngine:
    """Orchestrates track history, polygon zones, virtual fences, movement, dwell, and TTF."""

    def __init__(
        self,
        zones_config_path: Union[str, Dict[str, Any]] = "configs/zones.yaml",
        rules_config_path: str = "configs/threat_rules.yaml",
        night_start: str = "19:00",
        night_end: str = "06:00",
        history_window_seconds: float = 30.0,
        loitering_radius_px: float = 50.0,
        min_dwell_seconds: float = 12.0,
    ):
        self.zone_manager = ZoneManager(zones_config_path)
        self.history_manager = TrackHistoryManager(max_history_seconds=history_window_seconds)
        self.movement_engine = MovementEngine(
            loitering_radius_px=loitering_radius_px,
            min_dwell_seconds=min_dwell_seconds,
        )
        self.ttf_engine = TimeToFenceEngine()
        self.night_start = night_start
        self.night_end = night_end

    def analyze(
        self,
        camera_id: str,
        track_id: str,
        bbox: Tuple[int, int, int, int],
        timestamp: Union[str, float, datetime] = None,
        object_type: str = "person",
        detection_confidence: float = 1.0,
        tracking_confidence: float = 1.0,
        frame: Optional[np.ndarray] = None,
    ) -> ContextAnalysisResult:
        """Process a single track observation and return rich contextual intelligence."""
        # Normalize timestamp
        if timestamp is None:
            epoch_time = time.time()
            iso_timestamp = datetime.fromtimestamp(epoch_time).isoformat()
        elif isinstance(timestamp, (int, float)):
            epoch_time = float(timestamp)
            iso_timestamp = datetime.fromtimestamp(epoch_time).isoformat()
        elif isinstance(timestamp, datetime):
            epoch_time = timestamp.timestamp()
            iso_timestamp = timestamp.isoformat()
        else:
            iso_timestamp = str(timestamp)
            try:
                dt = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
                epoch_time = dt.timestamp()
            except Exception:
                epoch_time = time.time()

        foot_point = get_bottom_center(bbox)

        # 1. Update Track History
        history = self.history_manager.update_track(
            track_id=track_id,
            timestamp_epoch=epoch_time,
            bbox=bbox,
            confidence=detection_confidence,
        )

        # 2. Zone & Perimeter Checks
        in_restricted, zone_name, sev_multiplier = self.zone_manager.check_restricted_zones(
            camera_id=camera_id,
            foot_point=foot_point,
        )

        # 3. Virtual Fence Proximity
        is_near_fence, fence_dist, closest_fence = self.zone_manager.check_fence_proximity(
            camera_id=camera_id,
            foot_point=foot_point,
        )

        # 4. Movement, Dwell, Velocity & Fence Direction
        (
            mov_state,
            speed_cat,
            dir_state,
            speed_px,
            is_running,
            is_sudden_accel,
            is_loitering,
            dwell_sec,
            approach_vel,
        ) = self.movement_engine.analyze_movement(
            history=history,
            track_id=track_id,
            fence=closest_fence,
        )

        # 5. Night / Illumination Context (Luminance + Operational Hours)
        night_active = is_night(
            timestamp_input=iso_timestamp,
            frame=frame,
            night_start_str=self.night_start,
            night_end_str=self.night_end,
        )
        mean_lum = compute_frame_luminance(frame) if frame is not None else None

        # 6. Estimated Time-To-Fence (TTF)
        ttf_sec, ttf_status = self.ttf_engine.compute_ttf(
            track_id=track_id,
            history=history,
            fence=closest_fence,
            direction=dir_state,
            movement_state=mov_state,
        )

        # 7. Action & Posture Intelligence (Stealth Crawling, Fence Crossing)
        x1, y1, x2, y2 = bbox
        bw = max(1.0, float(x2 - x1))
        bh = max(1.0, float(y2 - y1))
        aspect_ratio = bw / bh
        # Stealth crawling: wide, low aspect ratio person actively traversing/crawling close to the ground
        # Must be MOVING with horizontal aspect ratio >= 1.75 (laying flat on ground), NOT stationary sitting
        is_stealth = (
            object_type.lower() == "person"
            and aspect_ratio >= 1.75
            and bh < 120.0
            and mov_state == MovementState.MOVING
            and speed_px >= 6.0
        )

        # Check virtual fence crossing on actual line segment
        fence_crossed = False
        if closest_fence is not None and len(history) >= 2:
            p_prev = history[0].foot_point
            p_now = history[-1].foot_point
            (fx1, fy1), (fx2, fy2) = closest_fence.line
            min_fx, max_fx = min(fx1, fx2) - 40.0, max(fx1, fx2) + 40.0
            min_fy, max_fy = min(fy1, fy2) - 40.0, max(fy1, fy2) + 40.0

            in_bounds = (
                min_fx <= p_now[0] <= max_fx and
                min_fy <= max(p_prev[1], p_now[1]) and
                max_fy >= min(p_prev[1], p_now[1])
            )
            def ccw(A, B, C):
                return (C[1] - A[1]) * (B[0] - A[0]) > (B[1] - A[1]) * (C[0] - A[0])

            crossed = (ccw(p_prev, (fx1, fy1), (fx2, fy2)) != ccw(p_now, (fx1, fy1), (fx2, fy2))) and (
                ccw(p_prev, p_now, (fx1, fy1)) != ccw(p_prev, p_now, (fx2, fy2))
            )
            fence_crossed = crossed and in_bounds

        return ContextAnalysisResult(
            camera_id=camera_id,
            track_id=track_id,
            timestamp=iso_timestamp,
            timestamp_epoch=epoch_time,
            bbox=bbox,
            foot_point=foot_point,
            object_type=object_type,
            zone_name=zone_name,
            in_restricted_zone=in_restricted,
            zone_severity_multiplier=sev_multiplier,
            is_night=night_active,
            mean_luminance=mean_lum,
            movement_state=mov_state,
            speed_category=speed_cat,
            direction=dir_state,
            speed_pixels_per_sec=speed_px,
            is_running=is_running,
            is_sudden_acceleration=is_sudden_accel,
            is_stealth_crawling=is_stealth,
            is_fence_crossed=fence_crossed,
            approach_velocity=approach_vel,
            is_loitering=is_loitering,
            dwell_seconds=dwell_sec,
            near_fence=is_near_fence,
            distance_to_fence=fence_dist,
            closest_fence_name=closest_fence.name if closest_fence else None,
            ttf_seconds=ttf_sec,
            ttf_status=ttf_status,
            detection_confidence=detection_confidence,
            tracking_confidence=tracking_confidence,
        )

    def remove_track(self, track_id: str):
        """Cleanup internal state for completed or lost tracks."""
        self.history_manager.remove_track(track_id)
        self.ttf_engine.remove_track(track_id)
        self.movement_engine.remove_track(track_id)

    def clear(self):
        """Clear all active track histories and spatial states."""
        self.history_manager.clear()
        self.ttf_engine.clear()
        if hasattr(self.movement_engine, "clear"):
            self.movement_engine.clear()
