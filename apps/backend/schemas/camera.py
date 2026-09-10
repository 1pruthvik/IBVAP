"""Pydantic Schemas for Camera Management."""
from datetime import datetime
from typing import Optional, Any, Dict
from pydantic import BaseModel, Field, ConfigDict
from apps.backend.schemas.common import CameraStatus, SourceType


class CameraBase(BaseModel):
    name: str = Field(..., max_length=100, examples=["North Perimeter Gate"])
    location: Optional[str] = Field(None, max_length=100, examples=["Sector 1A"])
    source: Optional[str] = Field(None, max_length=500, examples=["rtsp://admin:pass@192.168.1.100:554/live"])
    fps: Optional[float] = Field(default=25.0, ge=1.0, le=120.0)
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0, examples=[31.1048])
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0, examples=[77.1734])
    source_type: SourceType = Field(default=SourceType.rtsp)
    status: CameraStatus = Field(default=CameraStatus.online)
    enabled: bool = Field(default=True)


class CameraCreate(CameraBase):
    camera_id: str = Field(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$", examples=["CAM-01"])


class CameraUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    location: Optional[str] = Field(None, max_length=100)
    source: Optional[str] = Field(None, max_length=500)
    fps: Optional[float] = Field(None, ge=1.0, le=120.0)
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0)
    source_type: Optional[SourceType] = None
    status: Optional[CameraStatus] = None
    enabled: Optional[bool] = None


class CameraResponse(CameraBase):
    model_config = ConfigDict(from_attributes=True)

    camera_id: str
    created_at: datetime
    updated_at: Optional[datetime] = None
    latest_health: Optional[Dict[str, Any]] = None


class CameraDetailResponse(CameraResponse):
    zones: Optional[list] = None
    fence_geometry: Optional[dict] = None
