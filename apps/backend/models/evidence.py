"""Evidence artifact database model for IBVAP."""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Float, Boolean, DateTime, BigInteger,
    ForeignKey, Index
)
from sqlalchemy.types import JSON
from sqlalchemy.orm import relationship
from apps.backend.database.base import Base


def utc_now():
    return datetime.now(timezone.utc)


class Evidence(Base):
    __tablename__ = "evidence"

    evidence_id = Column(String(50), primary_key=True, index=True)
    event_id = Column(String(50), ForeignKey("events.event_id", ondelete="CASCADE"), nullable=False, index=True)
    camera_id = Column(String(50), ForeignKey("cameras.camera_id", ondelete="CASCADE"), nullable=False, index=True)
    image_path = Column(String(255), nullable=True)
    clip_path = Column(String(255), nullable=True)
    quality_score = Column(Float, default=0.0, nullable=False)
    quality_breakdown = Column(JSON, nullable=True)
    is_best_evidence = Column(Boolean, default=False, nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    bytes_size = Column(BigInteger, nullable=True)
    checksum_sha256 = Column(String(64), nullable=True)

    # Relationships
    event = relationship("ThreatEvent", back_populates="evidence_items")
    camera = relationship("Camera", back_populates="evidence_items")

    __table_args__ = (
        Index("idx_evidence_event_timestamp", event_id, timestamp.desc()),
        Index(
            "idx_best_evidence_per_event",
            event_id,
            unique=True,
            postgresql_where=(is_best_evidence.is_(True)),
            sqlite_where=(is_best_evidence.is_(True)),
        ),
    )
