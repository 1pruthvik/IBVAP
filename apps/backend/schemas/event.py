"""Pydantic Schemas for Canonical Threat Event Contract and Query/Filter API."""
from datetime import datetime, timezone
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict
from apps.backend.schemas.common import (
    SeverityLevel,
    MovementDirection,
    TTFStatus,
    Disposition,
    map_reasons_to_human,
)


class EventCreate(BaseModel):
    """Canonical Event Ingestion Contract. FROZEN SCHEMA."""
    event_id: str = Field(
        ...,
        pattern=r"^EVT-\d+$",
        examples=["EVT-1024"],
        description="Unique event identifier format EVT-####"
    )
    camera_id: str = Field(
        ...,
        pattern=r"^CAM-[a-zA-Z0-9_-]+$",
        examples=["CAM-04"],
        description="Camera identifier format CAM-xx"
    )
    track_id: str = Field(
        ...,
        max_length=50,
        examples=["P104"],
        description="Track identifier"
    )
    timestamp: datetime = Field(
        ...,
        examples=["2026-09-07T18:30:00Z"],
        description="Timezone-aware ISO-8601 UTC timestamp"
    )
    object_type: str = Field(
        ...,
        max_length=50,
        examples=["person"],
        description="Detected object type"
    )
    bbox: List[int] = Field(
        ...,
        description="Bounding box [x1, y1, x2, y2] integers only"
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        examples=[0.94],
        description="Detection confidence score"
    )
    zone: str = Field(
        ...,
        max_length=50,
        examples=["restricted"],
        description="Border zone classification"
    )
    night: bool = Field(
        ...,
        description="Flag indicating nighttime condition"
    )
    direction: MovementDirection = Field(
        ...,
        examples=["toward_fence"],
        description="Movement direction relative to fence"
    )
    dwell_seconds: int = Field(
        ...,
        ge=0,
        examples=[31],
        description="Dwell time in seconds"
    )
    ttf_seconds: Optional[int] = Field(
        None,
        ge=0,
        examples=[22],
        description="Time to fence in seconds. Must remain null if not calculated; NEVER convert null to 0."
    )
    ttf_status: Optional[TTFStatus] = Field(
        None,
        examples=[None],
        description="Status reason if TTF is null (e.g., speed_zero, insufficient_history)"
    )
    threat_score: int = Field(
        ...,
        ge=0,
        le=100,
        examples=[87],
        description="Calculated threat score integer 0-100"
    )
    severity: SeverityLevel = Field(
        ...,
        examples=["CRITICAL"],
        description="Threat severity level"
    )
    reasons: List[str] = Field(
        ...,
        min_length=1,
        examples=[["restricted_zone", "night_movement", "toward_fence", "loitering"]],
        description="Non-empty array of snake_case threat reasons"
    )
    event_type: Optional[str] = Field(default="threat", max_length=50)
    association_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    related_event_ids: Optional[List[str]] = Field(default_factory=list)

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp_utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            # Assume UTC if naive, make timezone-aware
            v = v.replace(tzinfo=timezone.utc)
        return v

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, v: List[int]) -> List[int]:
        if len(v) != 4:
            raise ValueError("Bounding box must contain exactly 4 integers [x1, y1, x2, y2]")
        x1, y1, x2, y2 = v
        if x1 >= x2:
            raise ValueError(f"Invalid bbox coordinates: x1 ({x1}) must be strictly less than x2 ({x2})")
        if y1 >= y2:
            raise ValueError(f"Invalid bbox coordinates: y1 ({y1}) must be strictly less than y2 ({y2})")
        return v

    @field_validator("reasons")
    @classmethod
    def validate_reasons(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("Reasons array must not be empty")
        for reason in v:
            if not reason or not reason.replace("_", "").isalnum():
                raise ValueError(f"Reason '{reason}' must be a valid non-empty snake_case identifier")
        return v


class EventResponse(EventCreate):
    model_config = ConfigDict(from_attributes=True)

    reasons_human: List[str] = []
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    operator_note: Optional[str] = None
    created_at: Optional[datetime] = None

    @model_validator(mode="after")
    def populate_reasons_human(self) -> "EventResponse":
        if not self.reasons_human and self.reasons:
            self.reasons_human = map_reasons_to_human(self.reasons)
        return self


class EventDetailResponse(EventResponse):
    evidence: List[Dict[str, Any]] = []
    related_events: List[Dict[str, Any]] = []
    cross_camera_associations: List[Dict[str, Any]] = []


class EventAcknowledgeRequest(BaseModel):
    operator: str = Field(..., max_length=100, examples=["operator-01"])
    note: Optional[str] = Field(None, max_length=1000, examples=["Verified by operator"])
    disposition: Disposition = Field(..., examples=["true_positive"])


class HourlyCount(BaseModel):
    hour: str
    count: int


class ReasonCount(BaseModel):
    reason: str
    reason_human: str
    count: int


class EventStatsSummary(BaseModel):
    total_events: int
    severity_counts: Dict[str, int]
    camera_counts: Dict[str, int]
    hourly_counts_last_24h: List[HourlyCount]
    top_reasons: List[ReasonCount]
    false_positive_rate: float
