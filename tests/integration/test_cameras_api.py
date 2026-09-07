"""Integration tests for Camera & Health REST Endpoints."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_camera_crud_and_health_monitoring(client: AsyncClient, auth_headers: dict):
    # 1. Create Camera
    cam_payload = {
        "camera_id": "CAM-TEST-01",
        "name": "Perimeter Thermal Test",
        "location": "Sector 9Z",
        "latitude": 31.1090,
        "longitude": 77.1780,
        "source_type": "rtsp",
        "status": "online",
        "enabled": True,
    }
    create_res = await client.post("/api/v1/cameras", json=cam_payload, headers=auth_headers)
    assert create_res.status_code == 201
    assert create_res.json()["camera_id"] == "CAM-TEST-01"

    # 2. Get Camera Details
    get_res = await client.get("/api/v1/cameras/CAM-TEST-01")
    assert get_res.status_code == 200
    detail = get_res.json()
    assert detail["name"] == "Perimeter Thermal Test"
    assert "zones" in detail

    # 3. Patch Camera
    patch_res = await client.patch("/api/v1/cameras/CAM-TEST-01", json={"location": "Sector 9Z - Relocated"}, headers=auth_headers)
    assert patch_res.status_code == 200
    assert patch_res.json()["location"] == "Sector 9Z - Relocated"

    # 4. Record Camera Health
    health_payload = {
        "status": "online",
        "fps": 24.8,
        "latency_ms": 14.2,
        "resolution": "1920x1080",
        "brightness": 0.60,
        "blur_score": 130.0,
        "contrast": 0.70,
        "frozen": False,
        "dropped_frames": 0,
        "quality": "good"
    }
    h_res = await client.post("/api/v1/cameras/CAM-TEST-01/health", json=health_payload, headers=auth_headers)
    assert h_res.status_code == 201
    assert h_res.json()["camera_id"] == "CAM-TEST-01"

    # 5. Get Health Summary
    sum_res = await client.get("/api/v1/cameras/CAM-TEST-01/health?window=15m")
    assert sum_res.status_code == 200
    sum_data = sum_res.json()
    assert sum_data["average_fps"] > 0
    assert sum_data["uptime_percentage"] == 100.0
