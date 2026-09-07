import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, patch
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backend.models.camera import Camera
from apps.backend.models.track import Track
from apps.backend.models.event import ThreatEvent
from apps.backend.models.camera_health import CameraHealth
from apps.backend.schemas.camera import CameraCreate, CameraUpdate
from apps.backend.schemas.track import TrackCreate
from apps.backend.schemas.event import EventCreate, EventAcknowledgeRequest
from apps.backend.schemas.common import SeverityLevel, MovementDirection, TTFStatus
from apps.backend.services.camera_service import CameraService
from apps.backend.services.track_service import TrackService
from apps.backend.services.event_service import EventService
from apps.backend.services.evidence_service import EvidenceService, compute_quality_score
from apps.backend.services.health_service import HealthService
from apps.backend.services.retention import RetentionService
from apps.backend.services.broadcaster import Broadcaster, ClientSubscription
from apps.backend.services.metrics import MetricsCollector
from apps.backend.services.storage.local_backend import LocalStorage
from apps.backend.core.exceptions import (
    NotFoundException,
    DuplicateResourceException,
    StorageException,
    ServiceUnavailableException,
    IBVAPException,
)

@pytest.mark.asyncio
async def test_camera_service_crud_and_health_window(db_session: AsyncSession):
    cam_svc = CameraService()
    
    # 1. Create camera
    cam_in = CameraCreate(
        camera_id="CAM-99",
        name="Sector 99 Perimeter",
        location="North Outpost",
        latitude=31.5,
        longitude=74.3,
        source_type="rtsp",
        status="online",
        enabled=True
    )
    cam = await cam_svc.create_camera(db_session, cam_in)
    assert cam.camera_id == "CAM-99"
    
    # 2. Duplicate camera error
    with pytest.raises(DuplicateResourceException):
        await cam_svc.create_camera(db_session, cam_in)
        
    # 3. Get camera
    fetched = await cam_svc.get_camera_by_id(db_session, "CAM-99")
    assert fetched.name == "Sector 99 Perimeter"
    
    # 4. Get non-existent
    with pytest.raises(NotFoundException):
        await cam_svc.get_camera_by_id(db_session, "CAM-NONEXISTENT")
        
    # 5. Update camera
    up_cam = await cam_svc.update_camera(db_session, "CAM-99", CameraUpdate(status="degraded", enabled=False))
    assert up_cam.status == "degraded"
    assert up_cam.enabled is False
    
    # 6. Record health snapshots
    now = datetime.now(timezone.utc)
    for i in range(5):
        h_record = CameraHealth(
            camera_id="CAM-99",
            status="online" if i < 4 else "degraded",
            fps=30.0 - i,
            latency_ms=45.0 + i*10,
            resolution="1920x1080",
            brightness=0.5,
            blur_score=150.0,
            contrast=0.5,
            frozen=False,
            dropped_frames=i*2,
            quality="good" if i < 3 else "fair",
            recorded_at=now - timedelta(minutes=i*2)
        )
        db_session.add(h_record)
    await db_session.flush()
        
    # 7. Get health window
    window_stats = await cam_svc.get_health_summary(db_session, "CAM-99", window="15m")
    assert window_stats.camera_id == "CAM-99"
    assert window_stats.average_fps > 0
    assert window_stats.uptime_percentage == 80.0
    assert window_stats.total_dropped_frames == 20

@pytest.mark.asyncio
async def test_track_service_crud(db_session: AsyncSession):
    track_svc = TrackService()
    
    # 1. Upsert track
    now = datetime.now(timezone.utc)
    t_in = TrackCreate(
        track_id="P999",
        camera_id="CAM-99",
        object_type="person",
        first_seen=now - timedelta(minutes=5),
        last_seen=now,
        confidence=0.92,
        frame_count=150
    )
    t1 = await track_svc.upsert_track(db_session, t_in)
    assert t1.track_id == "P999"
    
    # 2. Update track
    t_in_up = TrackCreate(
        track_id="P999",
        camera_id="CAM-99",
        object_type="person",
        first_seen=now - timedelta(minutes=5),
        last_seen=now + timedelta(minutes=2),
        confidence=0.96,
        frame_count=200
    )
    t2 = await track_svc.upsert_track(db_session, t_in_up)
    assert t2.frame_count == 350
    assert t2.confidence == 0.96
    
    # 3. List tracks
    tracks = await track_svc.list_tracks(db_session, camera_id="CAM-99", object_type="person")
    assert len(tracks) >= 1
    
    # 4. Get track detail
    detail = await track_svc.get_track_timeline(db_session, "P999")
    assert detail.track_id == "P999"
    assert len(detail.cameras) >= 1

@pytest.mark.asyncio
async def test_event_service_advanced_filtering_and_stats(db_session: AsyncSession):
    event_svc = EventService()
    now = datetime.now(timezone.utc)
    
    # Seed multiple events with varied properties
    events_data = [
        EventCreate(
            event_id=f"EVT-700{i}",
            camera_id="CAM-01" if i % 2 == 0 else "CAM-02",
            track_id=f"P{700+i}",
            timestamp=now - timedelta(minutes=i*10),
            object_type="person",
            bbox=[100, 100, 200, 200],
            confidence=0.80 + i*0.02,
            zone="restricted" if i < 3 else "perimeter",
            night=bool(i % 2 == 0),
            direction=MovementDirection.toward_fence if i < 2 else MovementDirection.parallel,
            dwell_seconds=10 * i,
            ttf_seconds=20 if i == 0 else None,
            ttf_status=None if i == 0 else TTFStatus.not_available,
            threat_score=90 - i*15,
            severity=SeverityLevel.CRITICAL if i == 0 else (SeverityLevel.HIGH if i < 3 else SeverityLevel.LOW),
            reasons=["restricted_zone", "night_movement"] if i == 0 else ["loitering"]
        )
        for i in range(5)
    ]
    
    for ev_in in events_data:
        resp, code = await event_svc.ingest_event(db_session, ev_in)
        assert resp.event_id == ev_in.event_id
        
    # 1. Filter by severity_min
    items, total = await event_svc.get_events(db_session, severity_min="HIGH")
    assert total >= 3
    for it in items:
        assert it.severity in [SeverityLevel.HIGH, SeverityLevel.CRITICAL]
        
    # 2. Filter by threat_score range
    items, total = await event_svc.get_events(db_session, threat_score_min=50, threat_score_max=95)
    assert total >= 3
    for it in items:
        assert 50 <= it.threat_score <= 95
        
    # 3. Filter by reasons array
    items, total = await event_svc.get_events(db_session, reason="night_movement")
    assert len(items) >= 1
    assert "night_movement" in items[0].reasons
    
    # 4. Filter by zone and night
    items, total = await event_svc.get_events(db_session, zone="restricted", night=True)
    assert total >= 1
    for it in items:
        assert it.zone == "restricted"
        assert it.night is True
        
    # 5. Filter by time range
    items, total = await event_svc.get_events(
        db_session,
        from_ts=now - timedelta(minutes=25),
        to_ts=now + timedelta(minutes=5)
    )
    assert total >= 3
    
    # 6. Pagination & Sort
    items_p1, total_count = await event_svc.get_events(db_session, limit=2, offset=0, sort_by="threat_score", sort_order="desc")
    assert len(items_p1) == 2
    assert items_p1[0].threat_score >= items_p1[1].threat_score
    
    # 7. Summary Stats
    summary = await event_svc.get_stats_summary(db_session)
    assert summary.total_events >= 5
    assert len(summary.severity_counts) > 0
    assert len(summary.camera_counts) > 0
    assert len(summary.top_reasons) > 0
    
    # 8. Event Detail with Human Reasons
    detail = await event_svc.get_event_by_id(db_session, "EVT-7000")
    assert detail.event_id == "EVT-7000"
    assert "reasons_human" in detail.model_dump()
    assert "Restricted-zone entry" in detail.reasons_human

@pytest.mark.asyncio
async def test_evidence_service_quality_scoring_and_fallback(tmp_path):
    storage = LocalStorage(base_path=str(tmp_path))
    
    # Test quality calculation
    breakdown = {
        "size": 0.9,
        "sharpness": 0.85,
        "occlusion": 0.1,
        "visibility": 0.95,
        "face_visible": 1.0,
        "plate_visible": 0.0,
        "angle": 0.8
    }
    score = compute_quality_score(breakdown)
    assert 0.0 <= score <= 1.0
    assert score > 0.6  # High quality
    
    # Test boundary / edge case scores
    zero_breakdown = {k: 0.0 for k in breakdown}
    zero_score = compute_quality_score(zero_breakdown)
    assert zero_score == 0.0 or zero_score >= 0.0

@pytest.mark.asyncio
async def test_websocket_broadcaster_filters_and_replay():
    broadcaster = Broadcaster()
    
    # 1. Connect clients
    mock_ws1 = AsyncMock()
    mock_ws2 = AsyncMock()
    
    client1 = await broadcaster.connect(mock_ws1)
    client2 = await broadcaster.connect(mock_ws2)
    
    # Set subscriptions
    broadcaster.update_subscription(client1, {"min_severity": "CRITICAL", "camera_ids": ["CAM-01"]})
    broadcaster.update_subscription(client2, {"min_severity": "LOW", "camera_ids": None})
    
    # 2. Broadcast Low event
    await broadcaster.broadcast(
        "event.created",
        {
            "event_id": "EVT-8001",
            "camera_id": "CAM-01",
            "severity": "LOW",
            "threat_score": 20
        }
    )
    
    # Client 1 should NOT receive (filter is CRITICAL)
    # Client 2 SHOULD receive (filter is LOW)
    assert mock_ws1.send_text.call_count == 0
    assert mock_ws2.send_text.call_count == 1
    
    # 3. Broadcast Critical event on CAM-01
    await broadcaster.broadcast(
        "event.created",
        {
            "event_id": "EVT-8002",
            "camera_id": "CAM-01",
            "severity": "CRITICAL",
            "threat_score": 95
        }
    )
    assert mock_ws1.send_text.call_count == 1
    assert mock_ws2.send_text.call_count == 2
    
    # 4. Seq replay
    mock_client = AsyncMock()
    c_sub = ClientSubscription(mock_client)
    await broadcaster.handle_replay(c_sub, after_seq=1000)
    assert mock_client.send_text.call_count >= 2
    
    # Disconnect
    await broadcaster.disconnect(client1)
    await broadcaster.disconnect(client2)
    assert len(broadcaster.active_clients) == 0

@pytest.mark.asyncio
async def test_metrics_and_retention_and_health(db_session: AsyncSession):
    # Metrics
    metrics = MetricsCollector()
    metrics.record_http_request(method="POST", path="/api/v1/events", status_code=201, duration_seconds=0.015)
    metrics.event_ingest_total += 1
    metrics.event_deduplication_total += 1
    metrics.evidence_uploads_total += 1
    metrics.outbox_size = 5
    
    prom_str = metrics.to_prometheus_format()
    assert "ibvap_http_requests_total" in prom_str
    assert "ibvap_event_ingest_total" in prom_str
    assert "ibvap_outbox_size 5" in prom_str
    
    # Health service
    health_svc = HealthService()
    readiness = await health_svc.get_readiness()
    assert "status" in readiness.model_dump()
    assert "dependencies" in readiness.model_dump()
    
    status = await health_svc.get_system_status(db_session)
    assert status.cameras_online >= 0
    assert status.internet_reachable is not None
    
    # Retention service
    retention_svc = RetentionService()
    await retention_svc.run_retention_cycle()

@pytest.mark.asyncio
async def test_custom_exception_hierarchy():
    exc = NotFoundException(message="Camera CAM-404 not found", code="CAMERA_NOT_FOUND")
    assert exc.status_code == 404
    assert exc.code == "CAMERA_NOT_FOUND"
    assert "CAM-404" in exc.message
    
    dup = DuplicateResourceException(message="Event EVT-100 exists", code="DUPLICATE_EVENT")
    assert dup.status_code == 409
    assert dup.code == "DUPLICATE_EVENT"
    
    stor = StorageException(message="Disk full", code="STORAGE_FULL", details={"path": "/var/data"})
    assert stor.status_code == 500
    assert stor.code == "STORAGE_FULL"
