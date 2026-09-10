"""Pydantic Schemas for Camera and System Health Telemetry."""
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from apps.backend.schemas.common import CameraStatus, HealthQuality


class CameraHealthCreate(BaseModel):
    status: CameraStatus = Field(default=CameraStatus.online)
    fps: float = Field(default=25.0, ge=0.0)
    latency_ms: float = Field(default=15.0, ge=0.0)
    resolution: str = Field(default="1920x1080")
    brightness: float = Field(default=0.5, ge=0.0, le=1.0)
    blur_score: float = Field(default=120.0, ge=0.0)
    contrast: float = Field(default=0.6, ge=0.0, le=1.0)
    frozen: bool = Field(default=False)
    dropped_frames: int = Field(default=0, ge=0)
    quality: HealthQuality = Field(default=HealthQuality.good)


class CameraHealthResponse(CameraHealthCreate):
    model_config = ConfigDict(from_attributes=True)

    id: Any
    camera_id: str
    recorded_at: datetime


class CameraHealthSummaryResponse(BaseModel):
    camera_id: str
    window: str
    latest_health: Optional[CameraHealthCreate] = None
    average_fps: float
    uptime_percentage: float
    total_dropped_frames: int


class DependencyHealth(BaseModel):
    status: str
    details: Optional[str] = None


class ReadinessResponse(BaseModel):
    status: str
    dependencies: Dict[str, DependencyHealth]


class SystemStatusResponse(BaseModel):
    cameras_online: int
    cameras_total: int
    events_last_hour: int
    storage_used_percent: float
    internet_reachable: bool
    ai_engine_heartbeat: Optional[datetime] = None
