"""Track Management Service for IBVAP."""
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc

from apps.backend.models.track import Track
from apps.backend.models.event import ThreatEvent
from apps.backend.schemas.track import TrackCreate, TrackResponse, TrackTimelineResponse
from apps.backend.core.exceptions import NotFoundException
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


class TrackService:
    """Object tracking queries, cross-camera timelines, and upserts."""

    async def list_tracks(
        self,
        db: AsyncSession,
        camera_id: Optional[str] = None,
        object_type: Optional[str] = None,
        from_ts: Optional[datetime] = None,
        to_ts: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[TrackResponse]:
        query = select(Track)
        filters = []
        if camera_id:
            filters.append(Track.camera_id == camera_id)
        if object_type:
            filters.append(Track.object_type == object_type)
        if from_ts:
            filters.append(Track.last_seen >= from_ts)
        if to_ts:
            filters.append(Track.first_seen <= to_ts)

        if filters:
            query = query.where(and_(*filters))

        query = query.order_by(desc(Track.last_seen)).limit(limit).offset(offset)
        res = await db.execute(query)
        tracks = res.scalars().all()
        return [TrackResponse.model_validate(t) for t in tracks]

    async def get_track_timeline(self, db: AsyncSession, track_id: str) -> TrackTimelineResponse:
        stmt = select(Track).where(Track.track_id == track_id).order_by(Track.first_seen.asc())
        res = await db.execute(stmt)
        track_entries = res.scalars().all()
        if not track_entries:
            raise NotFoundException(f"Track {track_id} not found.")

        cameras = list({t.camera_id for t in track_entries})
        first_seen = min(t.first_seen for t in track_entries)
        last_seen = max(t.last_seen for t in track_entries)
        obj_type = track_entries[0].object_type

        # Fetch associated events
        ev_stmt = select(ThreatEvent).where(ThreatEvent.track_id == track_id).order_by(ThreatEvent.timestamp.asc())
        ev_res = await db.execute(ev_stmt)
        events = ev_res.scalars().all()

        max_association = max([e.association_confidence for e in events if e.association_confidence is not None], default=None)

        event_items = [
            {
                "event_id": e.event_id,
                "camera_id": e.camera_id,
                "timestamp": e.timestamp.isoformat(),
                "threat_score": e.threat_score,
                "severity": e.severity,
                "zone": e.zone,
            }
            for e in events
        ]

        return TrackTimelineResponse(
            track_id=track_id,
            object_type=obj_type,
            first_seen=first_seen,
            last_seen=last_seen,
            cameras=cameras,
            association_confidence=max_association,
            event_count=len(events),
            events=event_items,
        )

    async def upsert_track(self, db: AsyncSession, track_in: TrackCreate) -> TrackResponse:
        now = datetime.now(timezone.utc)
        stmt = select(Track).where(
            and_(Track.track_id == track_in.track_id, Track.camera_id == track_in.camera_id)
        )
        res = await db.execute(stmt)
        track = res.scalar_one_or_none()

        if track:
            track.last_seen = track_in.last_seen or now
            track.confidence = track_in.confidence
            track.frame_count += track_in.frame_count
            track.object_type = track_in.object_type
        else:
            track = Track(
                track_id=track_in.track_id,
                camera_id=track_in.camera_id,
                object_type=track_in.object_type,
                confidence=track_in.confidence,
                frame_count=track_in.frame_count,
                first_seen=track_in.first_seen or now,
                last_seen=track_in.last_seen or now,
            )
            db.add(track)

        await db.commit()
        await db.refresh(track)
        logger.info("upserted_track", track_id=track.track_id, camera_id=track.camera_id)
        return TrackResponse.model_validate(track)


track_service = TrackService()
