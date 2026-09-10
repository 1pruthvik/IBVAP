"""Seed script to populate IBVAP with 6 border cameras, tracks, realistic canonical events, and health metrics."""
import asyncio
import os
import yaml
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from apps.backend.database.session import AsyncSessionLocal, engine
from apps.backend.database.base import Base
from apps.backend.models.camera import Camera
from apps.backend.models.track import Track
from apps.backend.models.event import ThreatEvent
from apps.backend.models.evidence import Evidence
from apps.backend.models.camera_health import CameraHealth
from apps.backend.core.logging import setup_logging, get_logger

setup_logging()
logger = get_logger(__name__)


async def seed_data():
    logger.info("starting_database_seeding")

    # Create tables if not present
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Read cameras.yaml
    yaml_path = os.path.join(os.path.dirname(__file__), "..", "configs", "cameras.yaml")
    with open(yaml_path, "r", encoding="utf-8") as f:
        config_data = yaml.safe_load(f)

    cameras_list = config_data.get("cameras", [])
    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as session:
        # 1. Seed Cameras
        for cam_data in cameras_list:
            stmt = select(Camera).where(Camera.camera_id == cam_data["camera_id"])
            res = await session.execute(stmt)
            existing = res.scalar_one_or_none()
            if not existing:
                cam = Camera(
                    camera_id=cam_data["camera_id"],
                    name=cam_data["name"],
                    location=cam_data.get("location"),
                    latitude=cam_data.get("latitude"),
                    longitude=cam_data.get("longitude"),
                    source_type=cam_data.get("source_type", "file"),
                    status="online",
                    enabled=cam_data.get("enabled", True),
                    created_at=now,
                    updated_at=now,
                )
                session.add(cam)
                logger.info("seeded_camera", camera_id=cam_data["camera_id"])

        await session.commit()

        # 2. Seed Camera Health
        for cam_data in cameras_list:
            health = CameraHealth(
                camera_id=cam_data["camera_id"],
                status="online",
                fps=cam_data.get("fps", 25.0),
                latency_ms=12.5,
                resolution="1920x1080",
                brightness=0.65,
                blur_score=145.0,
                contrast=0.72,
                frozen=False,
                dropped_frames=0,
                quality="good",
                recorded_at=now,
            )
            session.add(health)

        # 3. Seed Tracks
        tracks_data = [
            {"track_id": "P104", "camera_id": "CAM-04", "object_type": "person", "confidence": 0.94, "frame_count": 120},
            {"track_id": "P105", "camera_id": "CAM-01", "object_type": "person", "confidence": 0.88, "frame_count": 85},
            {"track_id": "V204", "camera_id": "CAM-03", "object_type": "vehicle", "confidence": 0.96, "frame_count": 210},
        ]
        for t in tracks_data:
            track = Track(
                track_id=t["track_id"],
                camera_id=t["camera_id"],
                object_type=t["object_type"],
                confidence=t["confidence"],
                frame_count=t["frame_count"],
                first_seen=now - timedelta(minutes=10),
                last_seen=now,
            )
            session.add(track)

        # 4. Seed Canonical Events
        events_data = [
            {
                "event_id": "EVT-1024",
                "camera_id": "CAM-04",
                "track_id": "P104",
                "timestamp": now - timedelta(minutes=5),
                "object_type": "person",
                "bbox": [320, 180, 510, 620],
                "confidence": 0.94,
                "zone": "restricted",
                "night": True,
                "direction": "toward_fence",
                "dwell_seconds": 31,
                "ttf_seconds": 22,
                "ttf_status": None,
                "threat_score": 87,
                "severity": "CRITICAL",
                "reasons": ["restricted_zone", "night_movement", "toward_fence", "loitering"],
                "association_confidence": 0.91,
                "related_event_ids": [],
            },
            {
                "event_id": "EVT-1025",
                "camera_id": "CAM-01",
                "track_id": "P105",
                "timestamp": now - timedelta(minutes=15),
                "object_type": "person",
                "bbox": [100, 150, 240, 420],
                "confidence": 0.88,
                "zone": "perimeter",
                "night": False,
                "direction": "parallel",
                "dwell_seconds": 12,
                "ttf_seconds": 45,
                "ttf_status": None,
                "threat_score": 65,
                "severity": "HIGH",
                "reasons": ["perimeter_approach", "loitering"],
                "association_confidence": 0.75,
                "related_event_ids": [],
            },
            {
                "event_id": "EVT-1026",
                "camera_id": "CAM-03",
                "track_id": "V204",
                "timestamp": now - timedelta(minutes=25),
                "object_type": "vehicle",
                "bbox": [400, 200, 750, 500],
                "confidence": 0.96,
                "zone": "warning",
                "night": True,
                "direction": "toward_fence",
                "dwell_seconds": 18,
                "ttf_seconds": 30,
                "ttf_status": None,
                "threat_score": 78,
                "severity": "HIGH",
                "reasons": ["speed_anomaly", "night_movement", "toward_fence"],
                "association_confidence": 0.82,
                "related_event_ids": [],
            },
            {
                "event_id": "EVT-1027",
                "camera_id": "CAM-02",
                "track_id": "P106",
                "timestamp": now - timedelta(hours=2),
                "object_type": "person",
                "bbox": [150, 200, 260, 480],
                "confidence": 0.72,
                "zone": "buffer",
                "night": False,
                "direction": "stationary",
                "dwell_seconds": 5,
                "ttf_seconds": None,
                "ttf_status": "speed_zero",
                "threat_score": 25,
                "severity": "LOW",
                "reasons": ["loitering"],
                "association_confidence": None,
                "related_event_ids": [],
            },
        ]

        for ev in events_data:
            stmt = select(ThreatEvent).where(ThreatEvent.event_id == ev["event_id"])
            res = await session.execute(stmt)
            if not res.scalar_one_or_none():
                event_obj = ThreatEvent(
                    event_id=ev["event_id"],
                    camera_id=ev["camera_id"],
                    track_id=ev["track_id"],
                    timestamp=ev["timestamp"],
                    event_type="threat",
                    object_type=ev["object_type"],
                    bbox=ev["bbox"],
                    confidence=ev["confidence"],
                    zone=ev["zone"],
                    night=ev["night"],
                    direction=ev["direction"],
                    dwell_seconds=ev["dwell_seconds"],
                    ttf_seconds=ev["ttf_seconds"],
                    ttf_status=ev["ttf_status"],
                    threat_score=ev["threat_score"],
                    severity=ev["severity"],
                    reasons=ev["reasons"],
                    association_confidence=ev["association_confidence"],
                    related_event_ids=ev["related_event_ids"],
                    acknowledged=False,
                    created_at=ev["timestamp"],
                )
                session.add(event_obj)
                logger.info("seeded_event", event_id=ev["event_id"])

        # 5. Seed Evidence for EVT-1024
        stmt = select(Evidence).where(Evidence.evidence_id == "EVD-1024-BEST")
        res = await session.execute(stmt)
        if not res.scalar_one_or_none():
            evd = Evidence(
                evidence_id="EVD-1024-BEST",
                event_id="EVT-1024",
                camera_id="CAM-04",
                image_path="data/evidence/CAM-04/EVT-1024/snapshot.jpg",
                clip_path="data/evidence/CAM-04/EVT-1024/clip.mp4",
                quality_score=0.91,
                quality_breakdown={
                    "size": 0.85,
                    "sharpness": 0.92,
                    "occlusion": 0.05,
                    "visibility": 0.95,
                    "face_visible": 0.90,
                    "plate_visible": 0.0,
                    "angle": 0.88
                },
                is_best_evidence=True,
                timestamp=now - timedelta(minutes=5),
                bytes_size=1048576,
                checksum_sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            )
            session.add(evd)

        await session.commit()
    logger.info("database_seeding_completed_successfully")


if __name__ == "__main__":
    asyncio.run(seed_data())
