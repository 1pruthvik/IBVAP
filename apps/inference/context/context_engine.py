"""Unified Context Engine orchestrating spatial, temporal, and kinematic intelligence."""
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Union

from .schemas import (
    ContextAnalysisResult,
    DirectionState,
    MovementState,
    TTFStatus,
)
from .geometry import get_bottom_center
from .movement import TrackHistoryManager, MovementEngine
from .zone_manager import ZoneManager
from .night import is_night
from .time_to_fence import TimeToFenceEngine


class ContextEngine:
    """Orchestrates track history, polygon zones, virtual fences, movement, dwell, and TTF."""

    def __init__(
        self,
        zones_config_path: str = "configs/zones.yaml",
        rules_config_path: str = "configs/threat_rules.yaml",
        night_start: str = "19:00",
        night_end: str = "06:00",
        history_window_seconds: float = 30.0,
        loitering_radius_px: float = 50.0,
        min_dwell_seconds: float = 20.0,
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

        # 4. Movement, Dwell & Fence Direction
        mov_state, dir_state, speed_px, is_loitering, dwell_sec = self.movement_engine.analyze_movement(
            history=history,
            fence=closest_fence,
        )

        # 5. Night / Operational Hours
        night_active = is_night(
            timestamp_input=iso_timestamp,
            night_start_str=self.night_start,
            night_end_str=self.night_end,
        )

        # 6. Estimated Time-To-Fence (TTF)
        ttf_sec, ttf_status = self.ttf_engine.compute_ttf(
            track_id=track_id,
            history=history,
            fence=closest_fence,
            direction=dir_state,
            movement_state=mov_state,
        )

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
            movement_state=mov_state,
            direction=dir_state,
            speed_pixels_per_sec=speed_px,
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

    def clear(self):
        """Clear all active track histories and spatial states."""
        self.history_manager.clear()
        self.ttf_engine.clear()
        if hasattr(self.movement_engine, "clear"):
            self.movement_engine.clear()
