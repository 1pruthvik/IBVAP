"""Camera Management REST Endpoints."""
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backend.api.deps import get_db, verify_api_key, verify_read_api_key
from apps.backend.schemas.camera import CameraCreate, CameraUpdate, CameraResponse, CameraDetailResponse
from apps.backend.schemas.health import (
    CameraHealthCreate,
    CameraHealthResponse,
    CameraHealthSummaryResponse,
)
from apps.backend.services.camera_service import camera_service

router = APIRouter()


@router.get("", response_model=List[CameraResponse], summary="List cameras")
async def list_cameras(
    status: Optional[str] = Query(None, description="Filter by camera status (online, offline, degraded)"),
    enabled: Optional[bool] = Query(None, description="Filter by enabled state"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve all registered camera nodes with their latest telemetry snapshots."""
    return await camera_service.list_cameras(db, status=status, enabled=enabled)


@router.get("/{camera_id}", response_model=CameraDetailResponse, summary="Get camera details")
async def get_camera(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve camera metadata, associated zones, fence geometry, and live status."""
    return await camera_service.get_camera_by_id(db, camera_id)


@router.post("", response_model=CameraResponse, status_code=status.HTTP_201_CREATED, summary="Create camera")
async def create_camera(
    cam_in: CameraCreate,
    db: AsyncSession = Depends(get_db),
    _auth: str = Depends(verify_api_key),
):
    """Register a new camera edge node into the platform."""
    return await camera_service.create_camera(db, cam_in)


@router.patch("/{camera_id}", response_model=CameraResponse, summary="Update camera")
async def update_camera(
    cam_up: CameraUpdate,
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    db: AsyncSession = Depends(get_db),
    _auth: str = Depends(verify_api_key),
):
    """Update camera configuration or enabled status."""
    return await camera_service.update_camera(db, camera_id, cam_up)


@router.get("/{camera_id}/health", response_model=CameraHealthSummaryResponse, summary="Get camera health summary")
async def get_camera_health(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    window: str = Query("15m", description="Time window for aggregation e.g. 15m, 1h, 24h"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Calculate aggregated uptime percentage, average FPS, and dropped frames."""
    return await camera_service.get_health_summary(db, camera_id, window=window)


@router.post(
    "/{camera_id}/health",
    response_model=CameraHealthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record camera health telemetry"
)
async def record_camera_health(
    health_in: CameraHealthCreate,
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    db: AsyncSession = Depends(get_db),
    _auth: str = Depends(verify_api_key),
):
    """Record live camera health metrics, update hot Redis cache, and persist historical record."""
    return await camera_service.record_health(db, camera_id, health_in)
