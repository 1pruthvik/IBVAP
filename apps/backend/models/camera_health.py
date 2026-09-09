"""Camera Health telemetry database model for IBVAP."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Integer, Boolean, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from apps.backend.database.base import Base
from apps.backend.models.track import GUID


def utc_now():
    return datetime.now(timezone.utc)


class CameraHealth(Base):
    __tablename__ = "camera_health"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    camera_id = Column(String(50), ForeignKey("cameras.camera_id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(20), default="online", nullable=False)
    fps = Column(Float, default=0.0, nullable=False)
    latency_ms = Column(Float, default=0.0, nullable=False)
    resolution = Column(String(50), default="1920x1080", nullable=False)
    brightness = Column(Float, default=0.0, nullable=False)
    blur_score = Column(Float, default=0.0, nullable=False)
    contrast = Column(Float, default=0.0, nullable=False)
    frozen = Column(Boolean, default=False, nullable=False)
    dropped_frames = Column(Integer, default=0, nullable=False)
    quality = Column(String(20), default="good", nullable=False)
    recorded_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    # Relationships
    camera = relationship("Camera", back_populates="health_records")

    __table_args__ = (
        Index("idx_camera_health_recorded_at_desc", camera_id, recorded_at.desc()),
    )
