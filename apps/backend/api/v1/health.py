"""Health, Telemetry, and Prometheus Metrics Endpoints."""
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backend.api.deps import get_db
from apps.backend.schemas.health import ReadinessResponse, SystemStatusResponse
from apps.backend.services.health_service import health_service
from apps.backend.services.metrics import metrics_collector
from apps.backend.core.config import settings

router = APIRouter()


@router.get("/health", summary="Liveness probe")
async def liveness_check():
    """Fast liveness check indicating the API process is alive."""
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "offline_ready": True,
    }


@router.get("/health/ready", response_model=ReadinessResponse, summary="Readiness probe")
async def readiness_check():
    """Deep readiness check validating individual subsystem status (PostgreSQL, Redis, Storage)."""
    return await health_service.get_readiness()


@router.get("/system/status", response_model=SystemStatusResponse, summary="System overview and status")
async def system_status(db: AsyncSession = Depends(get_db)):
    """Retrieve operational system overview, camera counts, incident rates, and storage capacity."""
    return await health_service.get_system_status(db)


@router.get("/metrics", summary="Prometheus metrics format")
async def prometheus_metrics():
    """Export Prometheus format metrics for observability scraping."""
    content = metrics_collector.to_prometheus_format()
    return Response(content=content, media_type="text/plain; version=0.0.4; charset=utf-8")
