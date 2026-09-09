"""Health, Readiness, and System Telemetry Services for IBVAP."""
import os
import shutil
import socket
from datetime import datetime, timezone, timedelta
from typing import Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from apps.backend.database.session import check_db_health
from apps.backend.services.cache import cache_service
from apps.backend.services.storage import get_storage
from apps.backend.models.camera import Camera
from apps.backend.models.event import ThreatEvent
from apps.backend.schemas.health import ReadinessResponse, DependencyHealth, SystemStatusResponse
from apps.backend.core.config import settings
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


class HealthService:
    """Monitors system readiness, underlying microservices, and storage utilization."""

    async def get_readiness(self) -> ReadinessResponse:
        db_status = await check_db_health()
        redis_status = await cache_service.check_health()
        storage_status = await get_storage().check_health()

        overall_status = "ok"
        if "down" in [db_status, redis_status, storage_status]:
            overall_status = "degraded" if db_status == "ok" else "down"

        return ReadinessResponse(
            status=overall_status,
            dependencies={
                "postgresql": DependencyHealth(status=db_status),
                "redis": DependencyHealth(status=redis_status),
                "storage": DependencyHealth(status=storage_status),
            }
        )

    async def get_system_status(self, db: AsyncSession) -> SystemStatusResponse:
        # 1. Camera counts
        total_cams = await db.execute(select(func.count()).select_from(Camera))
        cams_count = total_cams.scalar_one()

        online_cams = await db.execute(select(func.count()).select_from(Camera).where(Camera.status == "online"))
        online_count = online_cams.scalar_one()

        # 2. Events last hour
        one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
        events_res = await db.execute(
            select(func.count()).select_from(ThreatEvent).where(ThreatEvent.timestamp >= one_hour_ago)
        )
        events_last_hour = events_res.scalar_one()

        # 3. Storage disk usage
        storage_path = settings.LOCAL_STORAGE_PATH
        try:
            total, used, free = shutil.disk_usage(storage_path if os.path.exists(storage_path) else ".")
            used_pct = round((used / total) * 100.0, 2)
        except Exception:
            used_pct = 0.0

        # 4. Check offline/internet connectivity without blocking
        internet_ok = False
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.5)
            # Optional quick probe, never blocks or fails offline operation
            res = sock.connect_ex(("1.1.1.1", 53))
            sock.close()
            internet_ok = (res == 0)
        except Exception:
            internet_ok = False

        return SystemStatusResponse(
            cameras_online=online_count,
            cameras_total=cams_count,
            events_last_hour=events_last_hour,
            storage_used_percent=used_pct,
            internet_reachable=internet_ok,
            ai_engine_heartbeat=datetime.now(timezone.utc),
        )


health_service = HealthService()
