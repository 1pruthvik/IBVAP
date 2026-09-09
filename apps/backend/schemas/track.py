"""Pydantic Schemas for Object Track Management."""
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class TrackBase(BaseModel):
    track_id: str = Field(..., max_length=50, examples=["P104", "V204"])
    camera_id: str = Field(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$", examples=["CAM-04"])
    object_type: str = Field(..., max_length=50, examples=["person", "vehicle"])
    confidence: float = Field(..., ge=0.0, le=1.0, examples=[0.92])
    frame_count: int = Field(default=1, ge=1)


class TrackCreate(TrackBase):
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None


class TrackResponse(TrackBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    first_seen: datetime
    last_seen: datetime


class TrackTimelineResponse(BaseModel):
    track_id: str
    object_type: str
    first_seen: datetime
    last_seen: datetime
    cameras: List[str]
    association_confidence: Optional[float] = None
    event_count: int
    events: List[Dict[str, Any]] = []
