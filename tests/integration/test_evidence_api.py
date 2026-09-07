"""Integration tests for Evidence Upload, Quality Ranking, and Streaming."""
import json
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_evidence_upload_best_selection_and_streaming(client: AsyncClient, auth_headers: dict):
    # 0. Setup Camera prerequisite
    cam_payload = {
        "camera_id": "CAM-04",
        "name": "West Ravine Sentry",
        "location": "Sector 3A",
        "source_type": "file",
        "status": "online",
        "enabled": True
    }
    await client.post("/api/v1/cameras", json=cam_payload, headers=auth_headers)

    # 1. Setup test event
    event_payload = {
        "event_id": "EVT-8888",
        "camera_id": "CAM-04",
        "track_id": "P888",
        "timestamp": "2026-09-07T18:30:00Z",
        "object_type": "person",
        "bbox": [100, 100, 200, 200],
        "confidence": 0.90,
        "zone": "restricted",
        "night": True,
        "direction": "toward_fence",
        "dwell_seconds": 20,
        "threat_score": 85,
        "severity": "HIGH",
        "reasons": ["restricted_zone"],
    }
    res_ev = await client.post("/api/v1/events", json=event_payload, headers=auth_headers)
    assert res_ev.status_code == 201

    # 2. Upload Candidate 1 (Low Quality)
    low_breakdown = json.dumps({"size": 0.2, "sharpness": 0.3, "occlusion": 0.8})
    form_headers = {"X-IBVAP-Key": auth_headers["X-IBVAP-Key"]}
    file1 = {"image": ("test_low.jpg", b"low_quality_image_bytes_1234567890", "image/jpeg")}
    res1 = await client.post(
        "/api/v1/evidence",
        data={"event_id": "EVT-8888", "camera_id": "CAM-04", "quality_breakdown": low_breakdown},
        files=file1,
        headers=form_headers,
    )
    assert res1.status_code == 201
    ev1 = res1.json()

    # 3. Upload Candidate 2 (High Quality)
    high_breakdown = json.dumps({"size": 0.9, "sharpness": 0.95, "occlusion": 0.05, "visibility": 0.95})
    file2 = {"image": ("test_high.jpg", b"high_quality_image_bytes_header_data_payload_end", "image/jpeg")}
    res2 = await client.post(
        "/api/v1/evidence",
        data={"event_id": "EVT-8888", "camera_id": "CAM-04", "quality_breakdown": high_breakdown},
        files=file2,
        headers=form_headers,
    )
    assert res2.status_code == 201
    ev2 = res2.json()

    # 4. Upload Candidate 3 (Medium Quality)
    med_breakdown = json.dumps({"size": 0.6, "sharpness": 0.6, "occlusion": 0.3})
    file3 = {"image": ("test_med.jpg", b"med_quality_image_bytes_456", "image/jpeg")}
    res3 = await client.post(
        "/api/v1/evidence",
        data={"event_id": "EVT-8888", "camera_id": "CAM-04", "quality_breakdown": med_breakdown},
        files=file3,
        headers=form_headers,
    )
    assert res3.status_code == 201

    # 5. Verify Evidence List (Sorted Best First, exactly one best evidence)
    list_res = await client.get("/api/v1/evidence/events/EVT-8888/evidence")
    assert list_res.status_code == 200
    items = list_res.json()
    assert len(items) == 3

    # Best evidence must be the first item and must be Candidate 2
    assert items[0]["is_best_evidence"] is True
    assert items[0]["evidence_id"] == ev2["evidence_id"]
    assert items[0]["checksum_sha256"] is not None

    # Other items must have is_best_evidence == False
    assert items[1]["is_best_evidence"] is False
    assert items[2]["is_best_evidence"] is False

    # 6. Test Full File Streaming
    best_id = items[0]["evidence_id"]
    stream_res = await client.get(f"/api/v1/evidence/{best_id}/file")
    assert stream_res.status_code == 200
    assert stream_res.content == b"high_quality_image_bytes_header_data_payload_end"

    # 7. Test Partial Content HTTP Range Streaming
    range_res = await client.get(f"/api/v1/evidence/{best_id}/file", headers={"Range": "bytes=0-11"})
    assert range_res.status_code == 206
    assert range_res.content == b"high_quality"
    assert "Content-Range" in range_res.headers
