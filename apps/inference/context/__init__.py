"""Context Engine module for IBVAP - Spatial, Temporal, Zone, and Trajectory Intelligence."""
from .schemas import (
    ContextAnalysisResult,
    DirectionState,
    MovementState,
    TTFStatus,
    TrackHistoryPoint,
    RestrictedZoneConfig,
    VirtualFenceConfig,
    CameraZonesConfig,
)
from .geometry import (
    get_bottom_center,
    point_in_polygon,
    point_to_line_segment_distance,
    signed_distance_to_line,
    line_segments_intersect,
)
from .movement import TrackHistoryManager, MovementEngine
from .zone_manager import ZoneManager
from .night import is_night
from .time_to_fence import TimeToFenceEngine
from .context_engine import ContextEngine

__all__ = [
    "ContextEngine",
    "ContextAnalysisResult",
    "DirectionState",
    "MovementState",
    "TTFStatus",
    "TrackHistoryPoint",
    "RestrictedZoneConfig",
    "VirtualFenceConfig",
    "CameraZonesConfig",
    "get_bottom_center",
    "point_in_polygon",
    "point_to_line_segment_distance",
    "signed_distance_to_line",
    "line_segments_intersect",
    "TrackHistoryManager",
    "MovementEngine",
    "ZoneManager",
    "is_night",
    "TimeToFenceEngine",
]
