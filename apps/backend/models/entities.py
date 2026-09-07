"""SQLAlchemy Models as defined in Section 11 of IBVAP specification."""
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, JSON, ForeignKey
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Camera(Base):
    __tablename__ = "cameras"

    camera_id = Column(String(50), primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    location = Column(String(100), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    source_type = Column(String(20), default="rtsp")
    status = Column(String(20), default="online")
    created_at = Column(DateTime, default=datetime.utcnow)


class Track(Base):
    __tablename__ = "tracks"

    track_id = Column(String(50), primary_key=True, index=True)
    camera_id = Column(String(50), ForeignKey("cameras.camera_id"), index=True)
    object_type = Column(String(50), nullable=False)
    first_seen = Column(DateTime, default=datetime.utcnow)
    last_seen = Column(DateTime, default=datetime.utcnow)
    confidence = Column(Float, nullable=False)


class ThreatEventModel(Base):
    __tablename__ = "events"

    event_id = Column(String(50), primary_key=True, index=True)
    camera_id = Column(String(50), ForeignKey("cameras.camera_id"), index=True)
    track_id = Column(String(50), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    event_type = Column(String(50), default="threat")
    threat_score = Column(Integer, nullable=False)
    severity = Column(String(20), nullable=False)
    reasons = Column(JSON, default=list)
    ttf_seconds = Column(Integer, nullable=True)


class EvidenceModel(Base):
    __tablename__ = "evidence"

    evidence_id = Column(String(50), primary_key=True, index=True)
    event_id = Column(String(50), ForeignKey("events.event_id"), index=True)
    camera_id = Column(String(50), ForeignKey("cameras.camera_id"))
    image_path = Column(String(255), nullable=True)
    clip_path = Column(String(255), nullable=True)
    quality_score = Column(Float, default=1.0)
    is_best_evidence = Column(Boolean, default=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
