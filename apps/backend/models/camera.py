"""Camera database model for IBVAP."""
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Boolean, DateTime
from sqlalchemy.orm import relationship
from apps.backend.database.base import Base


def utc_now():
    return datetime.now(timezone.utc)


class Camera(Base):
    __tablename__ = "cameras"

    camera_id = Column(String(50), primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    location = Column(String(100), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    geom = Column(String(100), nullable=True)  # WKT/GeoJSON point representation (SRID 4326)
    source = Column(String(500), nullable=True)  # RTSP URL, webcam index, or video path
    fps = Column(Float, default=25.0, nullable=True)
    source_type = Column(String(20), default="rtsp", nullable=False)
    status = Column(String(20), default="online", nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    tracks = relationship("Track", back_populates="camera", cascade="all, delete-orphan")
    events = relationship("ThreatEvent", back_populates="camera", cascade="all, delete-orphan")
    evidence_items = relationship("Evidence", back_populates="camera", cascade="all, delete-orphan")
    health_records = relationship("CameraHealth", back_populates="camera", cascade="all, delete-orphan")
