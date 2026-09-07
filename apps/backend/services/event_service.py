"""Event Management Service: Ingestion, Deduplication, Filtering, Stats, and Acknowledgement."""
import json
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, asc

from apps.backend.models.event import ThreatEvent
from apps.backend.models.evidence import Evidence
from apps.backend.schemas.event import (
    EventCreate,
    EventResponse,
    EventDetailResponse,
    EventAcknowledgeRequest,
    EventStatsSummary,
    HourlyCount,
    ReasonCount,
)
from apps.backend.schemas.common import map_reasons_to_human, SEVERITY_WEIGHTS
from apps.backend.services.broadcaster import broadcaster
from apps.backend.services.outbox import outbox_service
from apps.backend.services.cache import cache_service
from apps.backend.services.metrics import metrics_collector
from apps.backend.core.exceptions import NotFoundException, DuplicateResourceException
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


class EventService:
    """Manages lifecycle of threat events from external CV/threat pipelines."""

    async def ingest_event(
        self,
        db: Optional[AsyncSession],
        event_in: EventCreate
    ) -> Tuple[EventResponse, int]:
        """
        Ingest event with strict deduplication, PostgreSQL persistence,
        fallback to durable outbox, and WebSocket broadcast.
        Returns (EventResponse, status_code).
        """
        metrics_collector.event_ingest_total += 1
        event_dict = event_in.model_dump()
        event_id = event_in.event_id

        # 1. Check for duplicate event in PostgreSQL
        if db is not None:
            try:
                stmt = select(ThreatEvent).where(ThreatEvent.event_id == event_id)
                res = await db.execute(stmt)
                existing = res.scalar_one_or_none()
                if existing:
                    metrics_collector.event_deduplication_total += 1
                    logger.info("duplicate_event_received_suppressing", event_id=event_id)
                    resp = EventResponse.model_validate(existing)
                    return resp, 200
            except Exception as e:
                logger.warning("db_check_failed_during_ingest", error=str(e))

        # 2. Attempt Persistence to PostgreSQL
        persisted = False
        event_obj = None
        if db is not None:
            try:
                event_obj = ThreatEvent(
                    event_id=event_in.event_id,
                    camera_id=event_in.camera_id,
                    track_id=event_in.track_id,
                    timestamp=event_in.timestamp,
                    event_type=event_in.event_type or "threat",
                    object_type=event_in.object_type,
                    bbox=event_in.bbox,
                    confidence=event_in.confidence,
                    zone=event_in.zone,
                    night=event_in.night,
                    direction=event_in.direction.value,
                    dwell_seconds=event_in.dwell_seconds,
                    ttf_seconds=event_in.ttf_seconds,
                    ttf_status=event_in.ttf_status.value if event_in.ttf_status else None,
                    threat_score=event_in.threat_score,
                    severity=event_in.severity.value,
                    reasons=event_in.reasons,
                    association_confidence=event_in.association_confidence,
                    related_event_ids=event_in.related_event_ids or [],
                    acknowledged=False,
                    created_at=datetime.now(timezone.utc),
                )
                db.add(event_obj)
                await db.commit()
                await db.refresh(event_obj)
                persisted = True
                logger.info("event_persisted_to_postgresql", event_id=event_id)
            except Exception as e:
                await db.rollback()
                metrics_collector.postgres_failures += 1
                logger.error("postgres_event_persistence_failed_using_outbox", error=str(e), event_id=event_id)
                persisted = False

        # 3. Fallback to Durable Outbox if DB failed or unavailable
        if not persisted:
            await outbox_service.enqueue_event(event_dict)
            resp = EventResponse(**event_dict)
            # Broadcast even if stored in outbox for zero latency edge alerts
            await broadcaster.broadcast("event.created", resp.model_dump(mode="json"))
            return resp, 202

        # 4. Construct Response and Broadcast
        resp = EventResponse.model_validate(event_obj)
        resp_data = resp.model_dump(mode="json")
        await broadcaster.broadcast("event.created", resp_data)
        return resp, 201

    async def get_events(
        self,
        db: AsyncSession,
        limit: int = 50,
        offset: int = 0,
        sort_by: str = "timestamp",
        sort_order: str = "desc",
        severity: Optional[str] = None,
        severity_min: Optional[str] = None,
        camera_id: Optional[str] = None,
        track_id: Optional[str] = None,
        object_type: Optional[str] = None,
        event_type: Optional[str] = None,
        threat_score_min: Optional[int] = None,
        threat_score_max: Optional[int] = None,
        from_ts: Optional[datetime] = None,
        to_ts: Optional[datetime] = None,
        zone: Optional[str] = None,
        night: Optional[bool] = None,
        reason: Optional[str] = None,
        acknowledged: Optional[bool] = None,
    ) -> Tuple[List[EventResponse], int]:
        """Query threat events with rich filtering and pagination."""
        query = select(ThreatEvent)
        count_query = select(func.count()).select_from(ThreatEvent)
        filters = []

        if severity:
            filters.append(ThreatEvent.severity == severity.upper())

        if severity_min:
            min_wt = SEVERITY_WEIGHTS.get(severity_min.upper(), 1)
            allowed_severities = [s for s, wt in SEVERITY_WEIGHTS.items() if wt >= min_wt]
            filters.append(ThreatEvent.severity.in_(allowed_severities))

        if camera_id:
            filters.append(ThreatEvent.camera_id == camera_id)

        if track_id:
            filters.append(ThreatEvent.track_id == track_id)

        if object_type:
            filters.append(ThreatEvent.object_type == object_type)

        if event_type:
            filters.append(ThreatEvent.event_type == event_type)

        if threat_score_min is not None:
            filters.append(ThreatEvent.threat_score >= threat_score_min)

        if threat_score_max is not None:
            filters.append(ThreatEvent.threat_score <= threat_score_max)

        if from_ts:
            filters.append(ThreatEvent.timestamp >= from_ts)

        if to_ts:
            filters.append(ThreatEvent.timestamp <= to_ts)

        if zone:
            filters.append(ThreatEvent.zone == zone)

        if night is not None:
            filters.append(ThreatEvent.night == night)

        if acknowledged is not None:
            filters.append(ThreatEvent.acknowledged == acknowledged)

        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))

        # Handle Sorting
        sort_col = ThreatEvent.threat_score if sort_by == "threat_score" else ThreatEvent.timestamp
        query = query.order_by(desc(sort_col) if sort_order.lower() == "desc" else asc(sort_col))

        # Get total count
        count_res = await db.execute(count_query)
        total_count = count_res.scalar_one()

        # Apply pagination
        query = query.limit(limit).offset(offset)
        res = await db.execute(query)
        events = res.scalars().all()

        # In-memory reason filtering for database portability (JSON column)
        event_list = []
        for ev in events:
            if reason:
                reasons_list = ev.reasons if isinstance(ev.reasons, list) else []
                if reason not in reasons_list:
                    continue
            event_list.append(EventResponse.model_validate(ev))

        return event_list, total_count

    async def get_event_by_id(self, db: AsyncSession, event_id: str) -> EventDetailResponse:
        """Retrieve full event details with evidence and associations."""
        stmt = select(ThreatEvent).where(ThreatEvent.event_id == event_id)
        res = await db.execute(stmt)
        event = res.scalar_one_or_none()
        if not event:
            raise NotFoundException(f"Event {event_id} not found.")

        # Load evidence
        ev_stmt = select(Evidence).where(Evidence.event_id == event_id).order_by(Evidence.is_best_evidence.desc())
        ev_res = await db.execute(ev_stmt)
        evidence_items = [
            {
                "evidence_id": e.evidence_id,
                "image_path": e.image_path,
                "clip_path": e.clip_path,
                "quality_score": e.quality_score,
                "quality_breakdown": e.quality_breakdown,
                "is_best_evidence": e.is_best_evidence,
                "bytes_size": e.bytes_size,
                "checksum_sha256": e.checksum_sha256,
            }
            for e in ev_res.scalars().all()
        ]

        # Load related events if available
        related_list = []
        if event.related_event_ids:
            rel_stmt = select(ThreatEvent).where(ThreatEvent.event_id.in_(event.related_event_ids))
            rel_res = await db.execute(rel_stmt)
            related_list = [
                {
                    "event_id": r.event_id,
                    "camera_id": r.camera_id,
                    "timestamp": r.timestamp.isoformat(),
                    "severity": r.severity,
                    "threat_score": r.threat_score,
                }
                for r in rel_res.scalars().all()
            ]

        # Cross-camera association details
        associations = []
        if event.association_confidence:
            associations.append({
                "track_id": event.track_id,
                "confidence": event.association_confidence,
                "related_camera_ids": [r["camera_id"] for r in related_list] if related_list else []
            })

        base_resp = EventResponse.model_validate(event)
        return EventDetailResponse(
            **base_resp.model_dump(),
            evidence=evidence_items,
            related_events=related_list,
            cross_camera_associations=associations,
        )

    async def acknowledge_event(
        self,
        db: AsyncSession,
        event_id: str,
        ack_req: EventAcknowledgeRequest,
    ) -> EventResponse:
        """Acknowledge an incident and broadcast updates to connected operators."""
        stmt = select(ThreatEvent).where(ThreatEvent.event_id == event_id)
        res = await db.execute(stmt)
        event = res.scalar_one_or_none()
        if not event:
            raise NotFoundException(f"Event {event_id} not found.")

        now = datetime.now(timezone.utc)
        event.acknowledged = True
        event.acknowledged_by = ack_req.operator
        event.acknowledged_at = now
        event.operator_note = f"[{ack_req.disposition.value}] {ack_req.note or ''}".strip()

        await db.commit()
        await db.refresh(event)

        resp = EventResponse.model_validate(event)
        resp_data = resp.model_dump(mode="json")
        await broadcaster.broadcast("event.acknowledged", resp_data)
        logger.info("event_acknowledged", event_id=event_id, operator=ack_req.operator)
        return resp

    async def get_stats_summary(self, db: AsyncSession) -> EventStatsSummary:
        """Calculate aggregate incident metrics, 24h hourly distribution, and top reasons."""
        now = datetime.now(timezone.utc)
        twenty_four_hours_ago = now - timedelta(hours=24)

        # 1. Total events
        total_res = await db.execute(select(func.count()).select_from(ThreatEvent))
        total_events = total_res.scalar_one()

        # 2. Severity Counts
        sev_stmt = select(ThreatEvent.severity, func.count()).group_by(ThreatEvent.severity)
        sev_res = await db.execute(sev_stmt)
        severity_counts = {row[0]: row[1] for row in sev_res.all()}
        for s in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]:
            severity_counts.setdefault(s, 0)

        # 3. Camera Counts
        cam_stmt = select(ThreatEvent.camera_id, func.count()).group_by(ThreatEvent.camera_id)
        cam_res = await db.execute(cam_stmt)
        camera_counts = {row[0]: row[1] for row in cam_res.all()}

        # 4. Hourly Counts for last 24 hours
        h_stmt = (
            select(ThreatEvent.timestamp)
            .where(ThreatEvent.timestamp >= twenty_four_hours_ago)
        )
        h_res = await db.execute(h_stmt)
        hourly_map: Dict[str, int] = {}
        for i in range(24):
            hour_str = (now - timedelta(hours=23 - i)).strftime("%Y-%m-%d %H:00")
            hourly_map[hour_str] = 0

        for ts in h_res.scalars().all():
            if ts:
                h_key = ts.strftime("%Y-%m-%d %H:00")
                if h_key in hourly_map:
                    hourly_map[h_key] += 1

        hourly_counts = [HourlyCount(hour=k, count=v) for k, v in hourly_map.items()]

        # 5. Top Reasons & False Positive Rate
        all_events_res = await db.execute(select(ThreatEvent.reasons, ThreatEvent.operator_note))
        reason_freq: Dict[str, int] = {}
        false_positives = 0
        total_reviewed = 0

        for r_list, note in all_events_res.all():
            if isinstance(r_list, list):
                for r in r_list:
                    reason_freq[r] = reason_freq.get(r, 0) + 1
            if note:
                total_reviewed += 1
                if "[false_positive]" in note:
                    false_positives += 1

        sorted_reasons = sorted(reason_freq.items(), key=lambda x: x[1], reverse=True)[:5]
        top_reasons = [
            ReasonCount(
                reason=r,
                reason_human=map_reasons_to_human([r])[0],
                count=c,
            )
            for r, c in sorted_reasons
        ]

        fp_rate = round(false_positives / total_reviewed, 4) if total_reviewed > 0 else 0.0

        return EventStatsSummary(
            total_events=total_events,
            severity_counts=severity_counts,
            camera_counts=camera_counts,
            hourly_counts_last_24h=hourly_counts,
            top_reasons=top_reasons,
            false_positive_rate=fp_rate,
        )


event_service = EventService()
