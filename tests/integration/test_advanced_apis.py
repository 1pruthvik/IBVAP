import pytest
import io
from datetime import datetime, timezone, timedelta
from httpx import AsyncClient
from apps.backend.core.config import settings

@pytest.mark.asyncio
async def test_health_and_system_status_endpoints(client: AsyncClient):
    # 1. Liveness
    res = await client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] in ["healthy", "ok"]
    
    # 2. Readiness
    res = await client.get("/api/v1/health/ready")
    assert res.status_code == 200
    data = res.json()
    assert "status" in data
    assert "dependencies" in data
    assert "postgresql" in data["dependencies"]
    
    # 3. System status
    res = await client.get("/api/v1/system/status")
    assert res.status_code == 200
    data = res.json()
    assert "cameras_online" in data
    assert "cameras_total" in data
    assert "storage_used_percent" in data
    
    # 4. Prometheus metrics
    res = await client.get("/api/v1/metrics")
    assert res.status_code == 200
    assert "ibvap_http_requests_total" in res.text

@pytest.mark.asyncio
async def test_evidence_file_streaming_and_range_requests(client: AsyncClient, auth_headers: dict):
    # Create an event first
    ev_payload = {
        "event_id": "EVT-9001",
        "camera_id": "CAM-01",
        "track_id": "P901",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "object_type": "vehicle",
        "bbox": [100, 100, 300, 300],
        "confidence": 0.95,
        "zone": "restricted",
        "night": True,
        "direction": "toward_fence",
        "dwell_seconds": 45,
        "ttf_seconds": 15,
        "ttf_status": None,
        "threat_score": 88,
        "severity": "CRITICAL",
        "reasons": ["restricted_zone", "night_movement"]
    }
    ev_res = await client.post("/api/v1/events", json=ev_payload, headers=auth_headers)
    assert ev_res.status_code == 201
    
    # Upload a mock video clip (1024 bytes)
    fake_video_bytes = b"IBVAP_SIMULATED_VIDEO_DATA_" * 38  # ~1026 bytes
    files = {
        "clip": ("test_clip.mp4", io.BytesIO(fake_video_bytes), "video/mp4"),
    }
    data = {
        "event_id": "EVT-9001",
        "camera_id": "CAM-01",
        "quality_breakdown": '{"size": 0.9, "sharpness": 0.8, "occlusion": 0.1, "visibility": 0.9, "face_visible": 0.0, "plate_visible": 1.0, "angle": 0.8}'
    }
    up_res = await client.post("/api/v1/evidence", data=data, files=files, headers={"X-IBVAP-Key": settings.API_KEY})
    assert up_res.status_code == 201
    evd_meta = up_res.json()
    evd_id = evd_meta["evidence_id"]
    
    # 1. Fetch metadata
    meta_res = await client.get(f"/api/v1/evidence/{evd_id}")
    assert meta_res.status_code == 200
    assert meta_res.json()["evidence_id"] == evd_id
    
    # 2. Fetch full file stream
    file_res = await client.get(f"/api/v1/evidence/{evd_id}/file")
    assert file_res.status_code == 200
    assert file_res.headers["content-type"] == "video/mp4"
    assert len(file_res.content) == len(fake_video_bytes)
    
    # 3. HTTP Range partial content request (bytes=0-199)
    range_res = await client.get(
        f"/api/v1/evidence/{evd_id}/file",
        headers={"Range": "bytes=0-199"}
    )
    assert range_res.status_code == 206
    assert len(range_res.content) == 200
    assert "bytes 0-199/" in range_res.headers.get("content-range", "")

@pytest.mark.asyncio
async def test_camera_crud_and_health_telemetry_flow(client: AsyncClient, auth_headers: dict):
    # 1. Create camera
    cam_payload = {
        "camera_id": "CAM-77",
        "name": "Border Ridge Sensor",
        "location": "North Ridge Sector 7",
        "latitude": 32.1,
        "longitude": 75.4,
        "source_type": "rtsp",
        "status": "online",
        "enabled": True
    }
    res = await client.post("/api/v1/cameras", json=cam_payload, headers=auth_headers)
    assert res.status_code == 201
    
    # 2. Post telemetry snapshot
    h_payload = {
        "status": "online",
        "fps": 29.5,
        "latency_ms": 38.0,
        "resolution": "1920x1080",
        "brightness": 0.6,
        "blur_score": 180.0,
        "contrast": 0.55,
        "frozen": False,
        "dropped_frames": 0,
        "quality": "good"
    }
    h_res = await client.post("/api/v1/cameras/CAM-77/health", json=h_payload, headers=auth_headers)
    assert h_res.status_code == 201
    
    # 3. Get camera health window
    w_res = await client.get("/api/v1/cameras/CAM-77/health?window=15m")
    assert w_res.status_code == 200
    w_data = w_res.json()
    assert w_data["camera_id"] == "CAM-77"
    assert w_data["average_fps"] > 0
    
    # 4. Patch camera
    patch_res = await client.patch(
        "/api/v1/cameras/CAM-77",
        json={"status": "degraded", "enabled": True},
        headers=auth_headers
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "degraded"

@pytest.mark.asyncio
async def test_event_pagination_and_total_count_headers(client: AsyncClient, auth_headers: dict):
    # Ingest test event
    ev_payload = {
        "event_id": "EVT-9002",
        "camera_id": "CAM-01",
        "track_id": "P902",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "object_type": "person",
        "bbox": [100, 100, 200, 200],
        "confidence": 0.90,
        "zone": "restricted",
        "night": True,
        "direction": "toward_fence",
        "dwell_seconds": 15,
        "ttf_seconds": 25,
        "ttf_status": None,
        "threat_score": 75,
        "severity": "HIGH",
        "reasons": ["restricted_zone"]
    }
    await client.post("/api/v1/events", json=ev_payload, headers=auth_headers)
    
    # Query first page limit=1
    p1 = await client.get("/api/v1/events?limit=1&offset=0")
    assert p1.status_code == 200
    assert "X-Total-Count" in p1.headers
    total_count = int(p1.headers["X-Total-Count"])
    assert total_count >= 1
    assert len(p1.json()) == 1
    
    # Large offset (empty page)
    p_empty = await client.get("/api/v1/events?limit=10&offset=10000")
    assert p_empty.status_code == 200
    assert p_empty.json() == []
