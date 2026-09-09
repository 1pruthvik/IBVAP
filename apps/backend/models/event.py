"""Canonical Threat Event database model for IBVAP."""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime,
    Text, ForeignKey, CheckConstraint, Index
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON
from sqlalchemy.orm import relationship
from apps.backend.database.base import Base


def utc_now():
    return datetime.now(timezone.utc)


class ThreatEvent(Base):
    __tablename__ = "events"

    event_id = Column(String(50), primary_key=True, index=True)
    camera_id = Column(String(50), ForeignKey("cameras.camera_id", ondelete="CASCADE"), nullable=False, index=True)
    track_id = Column(String(50), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    event_type = Column(String(50), default="threat", nullable=False)
    object_type = Column(String(50), nullable=False)
    bbox = Column(JSON, nullable=False)  # [x1, y1, x2, y2]
    confidence = Column(Float, nullable=False)
    zone = Column(String(50), nullable=False)
    night = Column(Boolean, default=False, nullable=False)
    direction = Column(String(30), nullable=False)
    dwell_seconds = Column(Integer, default=0, nullable=False)
    ttf_seconds = Column(Integer, nullable=True)
    ttf_status = Column(String(50), nullable=True)
    threat_score = Column(Integer, nullable=False)
    severity = Column(String(20), nullable=False, index=True)
    reasons = Column(JSON, nullable=False)  # Array of snake_case reasons
    association_confidence = Column(Float, nullable=True)
    related_event_ids = Column(JSON, default=list, nullable=False)
    acknowledged = Column(Boolean, default=False, nullable=False)
    acknowledged_by = Column(String(100), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    operator_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    camera = relationship("Camera", back_populates="events")
    evidence_items = relationship("Evidence", back_populates="event", cascade="all, delete-orphan")

    __table_args__ = (
        CheckConstraint("threat_score >= 0 AND threat_score <= 100", name="chk_threat_score_range"),
        Index("idx_events_timestamp_desc", timestamp.desc()),
        Index("idx_events_severity_timestamp", severity, timestamp.desc()),
        Index("idx_events_camera_timestamp", camera_id, timestamp.desc()),
        Index("idx_events_threat_score_desc", threat_score.desc()),
    )
