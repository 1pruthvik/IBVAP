"""Camera and Camera Health Service for IBVAP."""
import os
import json
import yaml
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, desc, and_

from apps.backend.models.camera import Camera
from apps.backend.models.camera_health import CameraHealth
from apps.backend.schemas.camera import CameraCreate, CameraUpdate, CameraResponse, CameraDetailResponse
from apps.backend.schemas.health import (
    CameraHealthCreate,
    CameraHealthResponse,
    CameraHealthSummaryResponse,
)
from apps.backend.services.cache import cache_service
from apps.backend.services.broadcaster import broadcaster
from apps.backend.core.exceptions import NotFoundException, DuplicateResourceException
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


class CameraService:
    """Camera lifecycle and health monitoring service."""

    async def list_cameras(
        self,
        db: AsyncSession,
        status: Optional[str] = None,
        enabled: Optional[bool] = None,
    ) -> List[CameraResponse]:
        query = select(Camera)
        filters = []
        if status:
            filters.append(Camera.status == status)
        if enabled is not None:
            filters.append(Camera.enabled == enabled)
        if filters:
            query = query.where(and_(*filters))

        res = await db.execute(query)
        cameras = res.scalars().all()
        result = []

        for cam in cameras:
            # Check hot cache for latest health
            hot_health = await cache_service.get_hot_camera_health(cam.camera_id)
            if not hot_health:
                h_stmt = (
                    select(CameraHealth)
                    .where(CameraHealth.camera_id == cam.camera_id)
                    .order_by(CameraHealth.recorded_at.desc())
                    .limit(1)
                )
                h_res = await db.execute(h_stmt)
                latest_record = h_res.scalar_one_or_none()
                if latest_record:
                    hot_health = {
                        "fps": latest_record.fps,
                        "latency_ms": latest_record.latency_ms,
                        "status": latest_record.status,
                        "quality": latest_record.quality,
                    }

            cam_dict = {
                "camera_id": cam.camera_id,
                "name": cam.name,
                "location": cam.location,
                "latitude": cam.latitude,
                "longitude": cam.longitude,
                "source": cam.source,
                "fps": cam.fps,
                "source_type": cam.source_type,
                "status": cam.status,
                "enabled": cam.enabled,
                "created_at": cam.created_at,
                "updated_at": cam.updated_at,
                "latest_health": hot_health,
            }
            result.append(CameraResponse(**cam_dict))

        return result

    def sync_yaml(self, cameras: List[Camera]):
        """Persist registered cameras to configs/cameras.yaml."""
        try:
            config_path = "configs/cameras.yaml"
            os.makedirs(os.path.dirname(config_path), exist_ok=True)
            data = {
                "cameras": [
                    {
                        "camera_id": c.camera_id,
                        "name": c.name,
                        "location": c.location or "",
                        "source": c.source or "0",
                        "source_type": c.source_type or "rtsp",
                        "fps": float(c.fps or 25.0),
                        "enabled": bool(c.enabled),
                        "latitude": float(c.latitude or 31.1048),
                        "longitude": float(c.longitude or 77.1734),
                    }
                    for c in cameras
                ]
            }
            with open(config_path, "w") as f:
                yaml.dump(data, f, default_flow_style=False)
        except Exception as e:
            logger.warning(f"Failed to sync configs/cameras.yaml: {e}")

    async def get_camera_by_id(self, db: AsyncSession, camera_id: str) -> CameraDetailResponse:
        stmt = select(Camera).where(Camera.camera_id == camera_id)
        res = await db.execute(stmt)
        cam = res.scalar_one_or_none()
        if not cam:
            raise NotFoundException(f"Camera {camera_id} not found.")

        hot_health = await cache_service.get_hot_camera_health(camera_id)
        return CameraDetailResponse(
            camera_id=cam.camera_id,
            name=cam.name,
            location=cam.location,
            latitude=cam.latitude,
            longitude=cam.longitude,
            source=cam.source,
            fps=cam.fps,
            source_type=cam.source_type,
            status=cam.status,
            enabled=cam.enabled,
            created_at=cam.created_at,
            updated_at=cam.updated_at,
            latest_health=hot_health,
            zones=[{"zone_id": "ZONE-01", "type": "restricted", "name": f"{cam.name} Restricted Buffer"}],
            fence_geometry={"type": "LineString", "coordinates": [[77.172, 31.104], [77.174, 31.105]]},
        )

    async def create_camera(self, db: AsyncSession, cam_in: CameraCreate) -> CameraResponse:
        stmt = select(Camera).where(Camera.camera_id == cam_in.camera_id)
        res = await db.execute(stmt)
        if res.scalar_one_or_none():
            raise DuplicateResourceException(f"Camera with ID {cam_in.camera_id} already exists.")

        now = datetime.now(timezone.utc)
        cam = Camera(
            camera_id=cam_in.camera_id,
            name=cam_in.name,
            location=cam_in.location,
            latitude=cam_in.latitude,
            longitude=cam_in.longitude,
            source=cam_in.source,
            fps=cam_in.fps or 25.0,
            source_type=cam_in.source_type.value if hasattr(cam_in.source_type, 'value') else str(cam_in.source_type),
            status=cam_in.status.value if hasattr(cam_in.status, 'value') else str(cam_in.status),
            enabled=cam_in.enabled,
            created_at=now,
            updated_at=now,
        )
        db.add(cam)
        await db.commit()
        await db.refresh(cam)

        all_res = await db.execute(select(Camera))
        self.sync_yaml(all_res.scalars().all())

        logger.info("created_camera", camera_id=cam.camera_id)
        return CameraResponse.model_validate(cam)

    async def update_camera(self, db: AsyncSession, camera_id: str, cam_up: CameraUpdate) -> CameraResponse:
        stmt = select(Camera).where(Camera.camera_id == camera_id)
        res = await db.execute(stmt)
        cam = res.scalar_one_or_none()
        if not cam:
            raise NotFoundException(f"Camera {camera_id} not found.")

        old_status = cam.status
        update_data = cam_up.model_dump(exclude_unset=True)
        if "source_type" in update_data and update_data["source_type"]:
            update_data["source_type"] = update_data["source_type"].value if hasattr(update_data["source_type"], 'value') else str(update_data["source_type"])
        if "status" in update_data and update_data["status"]:
            update_data["status"] = update_data["status"].value if hasattr(update_data["status"], 'value') else str(update_data["status"])

        for key, val in update_data.items():
            setattr(cam, key, val)

        cam.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(cam)

        all_res = await db.execute(select(Camera))
        self.sync_yaml(all_res.scalars().all())

        if cam.status != old_status:
            await broadcaster.broadcast("camera.status_changed", {
                "camera_id": cam.camera_id,
                "old_status": old_status,
                "new_status": cam.status,
            })

        logger.info("updated_camera", camera_id=cam.camera_id)
        return CameraResponse.model_validate(cam)

    async def delete_camera(self, db: AsyncSession, camera_id: str) -> bool:
        stmt = select(Camera).where(Camera.camera_id == camera_id)
        res = await db.execute(stmt)
        cam = res.scalar_one_or_none()
        if not cam:
            raise NotFoundException(f"Camera {camera_id} not found.")

        await db.delete(cam)
        await db.commit()

        all_res = await db.execute(select(Camera))
        self.sync_yaml(all_res.scalars().all())
        logger.info("deleted_camera", camera_id=camera_id)
        return True

    async def record_health(
        self,
        db: AsyncSession,
        camera_id: str,
        health_in: CameraHealthCreate
    ) -> CameraHealthResponse:
        # Verify camera exists
        stmt = select(Camera).where(Camera.camera_id == camera_id)
        res = await db.execute(stmt)
        cam = res.scalar_one_or_none()
        if not cam:
            raise NotFoundException(f"Camera {camera_id} not found.")

        now = datetime.now(timezone.utc)
        health_dict = health_in.model_dump()
        health_dict["camera_id"] = camera_id
        health_dict["recorded_at"] = now.isoformat()

        # Update Redis hot state
        await cache_service.set_hot_camera_health(camera_id, health_dict)

        # Update camera current status if changed
        if cam.status != health_in.status.value:
            cam.status = health_in.status.value
            cam.updated_at = now
            await broadcaster.broadcast("camera.status_changed", {
                "camera_id": camera_id,
                "status": cam.status
            })

        # Persist historical record to database
        health_record = CameraHealth(
            camera_id=camera_id,
            status=health_in.status.value,
            fps=health_in.fps,
            latency_ms=health_in.latency_ms,
            resolution=health_in.resolution,
            brightness=health_in.brightness,
            blur_score=health_in.blur_score,
            contrast=health_in.contrast,
            frozen=health_in.frozen,
            dropped_frames=health_in.dropped_frames,
            quality=health_in.quality.value,
            recorded_at=now,
        )
        db.add(health_record)
        await db.commit()
        await db.refresh(health_record)

        # Broadcast live telemetry frame
        await broadcaster.broadcast("camera.health", health_dict)
        return CameraHealthResponse.model_validate(health_record)

    async def get_health_summary(
        self,
        db: AsyncSession,
        camera_id: str,
        window: str = "15m"
    ) -> CameraHealthSummaryResponse:
        minutes = 15
        if window.endswith("m"):
            try:
                minutes = int(window[:-1])
            except ValueError:
                pass
        elif window.endswith("h"):
            try:
                minutes = int(window[:-1]) * 60
            except ValueError:
                pass

        since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        stmt = (
            select(CameraHealth)
            .where(and_(CameraHealth.camera_id == camera_id, CameraHealth.recorded_at >= since))
            .order_by(CameraHealth.recorded_at.desc())
        )
        res = await db.execute(stmt)
        records = res.scalars().all()

        if not records:
            return CameraHealthSummaryResponse(
                camera_id=camera_id,
                window=window,
                latest_health=None,
                average_fps=0.0,
                uptime_percentage=100.0,
                total_dropped_frames=0,
            )

        latest = records[0]
        avg_fps = round(sum(r.fps for r in records) / len(records), 2)
        total_dropped = sum(r.dropped_frames for r in records)
        online_count = sum(1 for r in records if r.status == "online")
        uptime_pct = round((online_count / len(records)) * 100.0, 2)

        return CameraHealthSummaryResponse(
            camera_id=camera_id,
            window=window,
            latest_health=CameraHealthCreate(
                status=latest.status,
                fps=latest.fps,
                latency_ms=latest.latency_ms,
                resolution=latest.resolution,
                brightness=latest.brightness,
                blur_score=latest.blur_score,
                contrast=latest.contrast,
                frozen=latest.frozen,
                dropped_frames=latest.dropped_frames,
                quality=latest.quality,
            ),
            average_fps=avg_fps,
            uptime_percentage=uptime_pct,
            total_dropped_frames=total_dropped,
        )


camera_service = CameraService()
