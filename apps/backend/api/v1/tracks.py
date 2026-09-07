"""Object Track Management REST Endpoints."""
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backend.api.deps import get_db, verify_api_key, verify_read_api_key
from apps.backend.schemas.track import TrackCreate, TrackResponse, TrackTimelineResponse
from apps.backend.services.track_service import track_service

router = APIRouter()


@router.get("", response_model=List[TrackResponse], summary="List object tracks")
async def list_tracks(
    camera_id: Optional[str] = Query(None, description="Camera identifier CAM-xx"),
    object_type: Optional[str] = Query(None, description="Object classification (e.g. person, vehicle)"),
    from_ts: Optional[datetime] = Query(None, alias="from", description="From ISO timestamp"),
    to_ts: Optional[datetime] = Query(None, alias="to", description="To ISO timestamp"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve historical and active object tracks across border cameras."""
    return await track_service.list_tracks(
        db=db,
        camera_id=camera_id,
        object_type=object_type,
        from_ts=from_ts,
        to_ts=to_ts,
        limit=limit,
        offset=offset,
    )


@router.get("/{track_id}", response_model=TrackTimelineResponse, summary="Get track timeline")
async def get_track(
    track_id: str = Path(..., description="Track identifier e.g. P104"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve the continuous track movement timeline across all border sectors."""
    return await track_service.get_track_timeline(db, track_id)


@router.post(
    "",
    response_model=TrackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upsert track telemetry"
)
async def upsert_track(
    track_in: TrackCreate,
    db: AsyncSession = Depends(get_db),
    _auth: str = Depends(verify_api_key),
):
    """Upsert object track data from external tracking algorithms."""
    return await track_service.upsert_track(db, track_in)
