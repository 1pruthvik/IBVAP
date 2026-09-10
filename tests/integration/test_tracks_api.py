"""Integration tests for Object Tracking APIs."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_track_upsert_and_timeline(client: AsyncClient, auth_headers: dict):
    # 1. Upsert Track
    track_payload = {
        "track_id": "P999",
        "camera_id": "CAM-04",
        "object_type": "person",
        "confidence": 0.93,
        "frame_count": 45
    }
    up_res = await client.post("/api/v1/tracks", json=track_payload, headers=auth_headers)
    assert up_res.status_code == 201
    assert up_res.json()["track_id"] == "P999"

    # 2. List Tracks
    list_res = await client.get("/api/v1/tracks?camera_id=CAM-04")
    assert list_res.status_code == 200
    assert any(t["track_id"] == "P999" for t in list_res.json())

    # 3. Get Track Timeline
    tl_res = await client.get("/api/v1/tracks/P999")
    assert tl_res.status_code == 200
    tl_data = tl_res.json()
    assert tl_data["track_id"] == "P999"
    assert "CAM-04" in tl_data["cameras"]
