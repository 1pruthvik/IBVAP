"""Pydantic Schemas for Evidence Artifacts and Quality Scoring."""
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class EvidenceQualityBreakdown(BaseModel):
    size: float = Field(default=0.0, ge=0.0, le=1.0)
    sharpness: float = Field(default=0.0, ge=0.0, le=1.0)
    occlusion: float = Field(default=0.0, ge=0.0, le=1.0)
    visibility: float = Field(default=0.0, ge=0.0, le=1.0)
    face_visible: float = Field(default=0.0, ge=0.0, le=1.0)
    plate_visible: float = Field(default=0.0, ge=0.0, le=1.0)
    angle: float = Field(default=0.0, ge=0.0, le=1.0)


class EvidenceBase(BaseModel):
    event_id: str = Field(..., pattern=r"^EVT-\d+$", examples=["EVT-1024"])
    camera_id: str = Field(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$", examples=["CAM-04"])
    quality_score: float = Field(default=0.0, ge=0.0, le=1.0)
    quality_breakdown: Optional[Dict[str, float]] = None
    is_best_evidence: bool = Field(default=False)
    timestamp: Optional[datetime] = None


class EvidenceCreate(EvidenceBase):
    pass


class EvidenceResponse(EvidenceBase):
    model_config = ConfigDict(from_attributes=True)

    evidence_id: str
    image_path: Optional[str] = None
    clip_path: Optional[str] = None
    bytes_size: Optional[int] = None
    checksum_sha256: Optional[str] = None
    timestamp: datetime


class EvidenceDetailResponse(EvidenceResponse):
    storage_backend: str
    file_info: Dict[str, Any] = {}
    download_url: str
    file_url: str
