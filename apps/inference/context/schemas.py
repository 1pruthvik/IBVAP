"""Context engine data models and schemas conforming to IBVAP Data Contract."""
from enum import Enum
from typing import List, Optional, Tuple, Dict, Any
from pydantic import BaseModel, Field


class DirectionState(str, Enum):
    """Direction of movement relative to virtual fences and regions."""
    TOWARD_FENCE = "toward_fence"
    AWAY_FROM_FENCE = "away_from_fence"
    PARALLEL_FENCE = "parallel_fence"
    STATIONARY = "stationary"
    UNKNOWN = "unknown"


class MovementState(str, Enum):
    """General velocity and movement state."""
    STATIONARY = "stationary"
    MOVING = "moving"
    UNKNOWN = "unknown"


class MovementSpeedCategory(str, Enum):
    """Categorized movement velocity."""
    STATIONARY = "stationary"
    SLOW_WALK = "slow_walk"
    NORMAL_TRANSIT = "normal_transit"
    RUNNING_SPRINT = "running_sprint"
    HIGH_SPEED_TRANSIT = "high_speed_transit"


class TTFStatus(str, Enum):
    """Status of Time-To-Fence prediction."""
    ESTIMATE_AVAILABLE = "estimate_available"
    STATIONARY = "stationary"
    MOVING_AWAY = "moving_away"
    NOT_AVAILABLE = "not_available"


class TrackHistoryPoint(BaseModel):
    """Single spatial-temporal observation of a track."""
    timestamp: float = Field(..., description="POSIX timestamp in seconds")
    bbox: Tuple[int, int, int, int] = Field(..., description="[x1, y1, x2, y2]")
    foot_point: Tuple[float, float] = Field(..., description="Ground contact point (bottom-center) [x, y]")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class RestrictedZoneConfig(BaseModel):
    """Polygon zone definition from YAML configuration."""
    name: str
    points: List[Tuple[float, float]]
    severity_multiplier: float = 1.0


class VirtualFenceConfig(BaseModel):
    """Virtual fence line definition from YAML configuration."""
    name: str
    line: Tuple[Tuple[float, float], Tuple[float, float]] = Field(
        ..., description="Line endpoints ((x1, y1), (x2, y2))"
    )
    trigger_direction: str = "down"  # e.g., "down", "up", "left", "right", "any"
    proximity_threshold_pixels: float = 80.0


class CameraZonesConfig(BaseModel):
    """Zones and virtual fences for a specific camera."""
    camera_id: str
    restricted_polygons: List[RestrictedZoneConfig] = Field(default_factory=list)
    virtual_fences: List[VirtualFenceConfig] = Field(default_factory=list)


class ContextAnalysisResult(BaseModel):
    """Rich context output computed per track observation."""
    camera_id: str
    track_id: str
    timestamp: str = Field(..., description="ISO 8601 or string formatted timestamp")
    timestamp_epoch: float
    bbox: Tuple[int, int, int, int]
    foot_point: Tuple[float, float]
    object_type: str = "person"
    
    # Zone & Perimeter context
    zone_name: Optional[str] = None
    in_restricted_zone: bool = False
    zone_severity_multiplier: float = 1.0
    
    # Night / Operational context
    is_night: bool = False
    mean_luminance: Optional[float] = None
    
    # Movement & Trajectory context
    movement_state: MovementState = MovementState.UNKNOWN
    speed_category: MovementSpeedCategory = MovementSpeedCategory.STATIONARY
    direction: DirectionState = DirectionState.UNKNOWN
    speed_pixels_per_sec: float = 0.0
    is_running: bool = False
    is_sudden_acceleration: bool = False
    is_erratic_movement: bool = False
    approach_velocity: float = 0.0
    is_stealth_crawling: bool = False
    is_fence_crossed: bool = False
    
    # Dwell / Loitering context
    is_loitering: bool = False
    dwell_seconds: float = 0.0
    
    # Virtual Fence & Proximity
    near_fence: bool = False
    distance_to_fence: Optional[float] = None
    closest_fence_name: Optional[str] = None
    
    # Time-To-Fence (Estimated)
    ttf_seconds: Optional[float] = None
    ttf_status: TTFStatus = TTFStatus.NOT_AVAILABLE
    
    # Quality & Confidence metadata
    detection_confidence: float = 1.0
    tracking_confidence: float = 1.0
    metadata: Dict[str, Any] = Field(default_factory=dict)
