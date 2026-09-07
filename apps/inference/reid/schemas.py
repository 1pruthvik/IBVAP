"""Schemas for Cross-Camera Association and Re-Identification."""
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
from pydantic import BaseModel, Field


class TrackObservation(BaseModel):
    """Observation record for a track on a specific camera."""
    camera_id: str
    track_id: str
    timestamp_epoch: float
    bbox: Tuple[int, int, int, int]
    object_type: str = "person"
    feature_vector: Optional[List[float]] = None
    confidence: float = 1.0


class CrossCameraAssociationResult(BaseModel):
    """Result of cross-camera track association."""
    source_camera: str
    source_track: str
    target_camera: str
    target_track: str
    time_delta_seconds: float
    association_confidence: float = Field(..., ge=0.0, le=1.0)
    reasons: List[str] = Field(default_factory=list)
    human_explanation: str = "Possible same-person association"
    is_associated: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)
