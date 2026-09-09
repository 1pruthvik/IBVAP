"""Schemas for Cross-Camera Association and Re-Identification."""
import uuid
from typing import Dict, List, Optional, Tuple, Any
from pydantic import BaseModel, Field


class TrackObservation(BaseModel):
    """Observation record for a track on a specific camera."""
    camera_id: str
    track_id: str
    timestamp_epoch: Optional[float] = Field(default=None, description="POSIX timestamp in seconds")
    bbox: Tuple[int, int, int, int] = Field(..., description="[x1, y1, x2, y2]")
    object_type: str = "person"
    feature_vector: Optional[List[float]] = None
    confidence: float = 1.0
    tracking_confidence: float = 1.0
    direction: Optional[str] = None  # e.g. "left", "right", "toward_fence", "away_from_fence"
    quality_score: Optional[float] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CrossCameraAssociationResult(BaseModel):
    """Result of evaluating cross-camera track association.
    
    IMPORTANT IDENTITY LANGUAGE RULE:
    Human explanation must never state 'Confirmed same person'.
    Must state 'Possible same-person association' with supporting confidence metrics.
    """
    association_id: str = Field(default_factory=lambda: f"ASC-{uuid.uuid4().hex[:8].upper()}")
    source_camera: str
    source_track: str
    source_timestamp: Optional[float] = None
    target_camera: str
    target_track: str
    target_timestamp: Optional[float] = None
    time_delta_seconds: float
    appearance_similarity: float = Field(default=0.0, ge=0.0, le=1.0)
    topology_score: float = Field(default=0.0, ge=0.0, le=1.0)
    direction_score: float = Field(default=0.0, ge=0.0, le=1.0)
    spatial_score: float = Field(default=0.0, ge=0.0, le=1.0)
    association_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    status: str = Field(
        default="evaluated",
        description="associated | rejected_topology | rejected_time | rejected_appearance | rejected_quality | low_confidence | camera_offline"
    )
    reasons: List[str] = Field(default_factory=list)
    human_explanation: str = "Possible same-person association"
    is_associated: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)
