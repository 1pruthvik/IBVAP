"""Threat Event Ingestion, Query, Filter, Stats, and Acknowledgement Endpoints."""
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Path, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backend.api.deps import get_db, verify_api_key, verify_read_api_key
from apps.backend.schemas.event import (
    EventCreate,
    EventResponse,
    EventDetailResponse,
    EventAcknowledgeRequest,
    EventStatsSummary,
)
from apps.backend.services.event_service import event_service

router = APIRouter()


@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest canonical threat event"
)
async def ingest_event(
    event_in: EventCreate,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _auth: str = Depends(verify_api_key),
):
    """
    Ingest a canonical threat event from an external AI pipeline.
    Ensures idempotency, persists to PostgreSQL, broadcasts to WebSocket,
    and seamlessly falls back to durable outbox on persistence errors.
    """
    event_resp, status_code = await event_service.ingest_event(db, event_in)
    response.status_code = status_code
    return event_resp


@router.get(
    "/stats/summary",
    response_model=EventStatsSummary,
    summary="Get aggregated event statistics"
)
async def get_event_stats(
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve aggregate severity distribution, 24h timeline, top reasons, and false positive rates."""
    return await event_service.get_stats_summary(db)


@router.get("", response_model=List[EventResponse], summary="Query and filter events")
async def get_events(
    response: Response,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    sort: str = Query("timestamp", pattern=r"^(timestamp|threat_score)$"),
    order: str = Query("desc", pattern=r"^(asc|desc)$"),
    severity: Optional[str] = Query(None, description="Exact severity filter: LOW, MEDIUM, HIGH, CRITICAL"),
    severity_min: Optional[str] = Query(None, description="Minimum severity threshold: LOW, MEDIUM, HIGH, CRITICAL"),
    camera_id: Optional[str] = Query(None, description="Camera ID CAM-xx"),
    track_id: Optional[str] = Query(None, description="Track ID e.g. P104"),
    object_type: Optional[str] = Query(None, description="Object type e.g. person, vehicle"),
    event_type: Optional[str] = Query(None, description="Event type e.g. threat"),
    threat_score_min: Optional[int] = Query(None, ge=0, le=100),
    threat_score_max: Optional[int] = Query(None, ge=0, le=100),
    from_ts: Optional[datetime] = Query(None, alias="from", description="From ISO timestamp"),
    to_ts: Optional[datetime] = Query(None, alias="to", description="To ISO timestamp"),
    zone: Optional[str] = Query(None, description="Zone name"),
    night: Optional[bool] = Query(None, description="Nighttime flag"),
    reason: Optional[str] = Query(None, description="Snake_case reason query inside reasons array"),
    acknowledged: Optional[bool] = Query(None, description="Filter by acknowledged state"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """
    Query historical threat events with multi-criteria filtering, sorting, and pagination.
    Sets X-Total-Count header with matching record count.
    """
    events, total_count = await event_service.get_events(
        db=db,
        limit=limit,
        offset=offset,
        sort_by=sort,
        sort_order=order,
        severity=severity,
        severity_min=severity_min,
        camera_id=camera_id,
        track_id=track_id,
        object_type=object_type,
        event_type=event_type,
        threat_score_min=threat_score_min,
        threat_score_max=threat_score_max,
        from_ts=from_ts,
        to_ts=to_ts,
        zone=zone,
        night=night,
        reason=reason,
        acknowledged=acknowledged,
    )
    response.headers["X-Total-Count"] = str(total_count)
    return events


@router.get("/{event_id}", response_model=EventDetailResponse, summary="Get event details")
async def get_event_detail(
    event_id: str = Path(..., pattern=r"^EVT-\d+$"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve full incident details including reasons, evidence artifacts, and cross-camera correlations."""
    return await event_service.get_event_by_id(db, event_id)


@router.post(
    "/{event_id}/acknowledge",
    response_model=EventResponse,
    summary="Acknowledge event incident"
)
async def acknowledge_event(
    ack_req: EventAcknowledgeRequest,
    event_id: str = Path(..., pattern=r"^EVT-\d+$"),
    db: AsyncSession = Depends(get_db),
    _auth: str = Depends(verify_api_key),
):
    """Acknowledge an incident with operator identity, disposition, and operational notes."""
    return await event_service.acknowledge_event(db, event_id, ack_req)
