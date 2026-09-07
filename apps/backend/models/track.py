"""Object Track database model for IBVAP."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.types import TypeDecorator, CHAR
from sqlalchemy.orm import relationship
from apps.backend.database.base import Base


class GUID(TypeDecorator):
    """Platform-independent GUID/UUID type."""
    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID())
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        elif dialect.name == "postgresql":
            return str(value)
        else:
            if not isinstance(value, uuid.UUID):
                return str(uuid.UUID(value))
            return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        if not isinstance(value, uuid.UUID):
            return uuid.UUID(value)
        return value


def utc_now():
    return datetime.now(timezone.utc)


class Track(Base):
    __tablename__ = "tracks"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    track_id = Column(String(50), nullable=False, index=True)
    camera_id = Column(String(50), ForeignKey("cameras.camera_id", ondelete="CASCADE"), nullable=False, index=True)
    object_type = Column(String(50), nullable=False)
    first_seen = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_seen = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    confidence = Column(Float, nullable=False)
    frame_count = Column(Integer, default=1, nullable=False)

    # Relationships
    camera = relationship("Camera", back_populates="tracks")

    __table_args__ = (
        UniqueConstraint("track_id", "camera_id", "first_seen", name="uq_track_camera_first_seen"),
        Index("idx_tracks_camera_last_seen", "camera_id", last_seen.desc()),
    )
