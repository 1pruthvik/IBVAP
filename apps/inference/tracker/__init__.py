"""Multi-object tracking module (ByteTrack) for IBVAP."""
from typing import List, Tuple
from pydantic import BaseModel, Field


class TrackObject(BaseModel):
    """Standard track object conforming to IBVAP Data Contract."""
    track_id: str = Field(..., description="Unique Track Identifier e.g. P104")
    object_type: str = Field(..., description="person, vehicle, etc.")
    bbox: Tuple[int, int, int, int] = Field(..., description="[x1, y1, x2, y2]")
    confidence: float = Field(..., ge=0.0, le=1.0)
    camera_id: str = Field(..., description="Camera ID e.g. CAM-01")
    timestamp: str = Field(..., description="ISO 8601 Timestamp")


from .tracker import ByteTrackTracker, ByteTracker

__all__ = ["TrackObject", "ByteTrackTracker", "ByteTracker"]
