"""Integration tests for Threat Events API endpoints."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_event_lifecycle_and_canonical_contract(client: AsyncClient, auth_headers: dict):
    # 1. Create Camera prerequisite
    cam_payload = {
        "camera_id": "CAM-04",
        "name": "West Ravine Sentry",
        "location": "Sector 3A",
        "source_type": "file",
        "status": "online",
        "enabled": True
    }
    await client.post("/api/v1/cameras", json=cam_payload, headers=auth_headers)

    # 2. Ingest Canonical Event EVT-1024
    event_payload = {
        "event_id": "EVT-1024",
        "camera_id": "CAM-04",
        "track_id": "P104",
        "timestamp": "2026-09-07T18:30:00Z",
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
        "association_confidence": 0.92,
        "related_event_ids": []
    }
    res = await client.post("/api/v1/events", json=event_payload, headers=auth_headers)
    assert res.status_code in [201, 202]
    data = res.json()
    assert data["event_id"] == "EVT-1024"
    assert data["reasons_human"] == [
        "Restricted-zone entry",
        "Night-time movement",
        "Movement toward perimeter fence",
        "Loitering detected"
    ]

    # 3. Retrieve Event Details
    get_res = await client.get("/api/v1/events/EVT-1024")
    assert get_res.status_code == 200
    detail = get_res.json()
    assert detail["event_id"] == "EVT-1024"
    assert detail["bbox"] == [320, 180, 510, 620]
    assert detail["confidence"] == 0.94
    assert detail["ttf_seconds"] == 22
    assert detail["threat_score"] == 87
    assert detail["severity"] == "CRITICAL"
    assert detail["acknowledged"] is False

    # 4. Acknowledge Event
    ack_payload = {
        "operator": "operator-01",
        "note": "Verified hostile approach, alert dispatched",
        "disposition": "true_positive"
    }
    ack_res = await client.post("/api/v1/events/EVT-1024/acknowledge", json=ack_payload, headers=auth_headers)
    assert ack_res.status_code == 200
    ack_data = ack_res.json()
    assert ack_data["acknowledged"] is True
    assert ack_data["acknowledged_by"] == "operator-01"
    assert "[true_positive]" in ack_data["operator_note"]


@pytest.mark.asyncio
async def test_event_filtering_and_pagination(client: AsyncClient, auth_headers: dict):
    # Seed multiple test events
    events = [
        {
            "event_id": f"EVT-200{i}",
            "camera_id": "CAM-04",
            "track_id": f"P20{i}",
            "timestamp": f"2026-09-07T1{i}:00:00Z",
            "object_type": "person" if i % 2 == 0 else "vehicle",
            "bbox": [100, 100, 200, 200],
            "confidence": 0.85 + (i * 0.02),
            "zone": "restricted" if i < 3 else "perimeter",
            "night": bool(i % 2),
            "direction": "toward_fence",
            "dwell_seconds": i * 10,
            "ttf_seconds": 20 + i,
            "ttf_status": None,
            "threat_score": 50 + (i * 10),
            "severity": "CRITICAL" if i >= 3 else "LOW",
            "reasons": ["restricted_zone", "loitering"] if i < 3 else ["perimeter_approach"],
        }
        for i in range(1, 5)
    ]
    for ev in events:
        await client.post("/api/v1/events", json=ev, headers=auth_headers)

    # 1. Filter by severity
    res_crit = await client.get("/api/v1/events?severity=CRITICAL")
    assert res_crit.status_code == 200
    assert len(res_crit.json()) >= 2
    assert all(e["severity"] == "CRITICAL" for e in res_crit.json())

    # 2. Filter by minimum threat score
    res_score = await client.get("/api/v1/events?threat_score_min=80")
    assert res_score.status_code == 200
    assert all(e["threat_score"] >= 80 for e in res_score.json())

    # 3. Filter by reason
    res_reason = await client.get("/api/v1/events?reason=restricted_zone")
    assert res_reason.status_code == 200
    for e in res_reason.json():
        assert "restricted_zone" in e["reasons"]

    # 4. Pagination and X-Total-Count header
    res_page = await client.get("/api/v1/events?limit=2&offset=0")
    assert res_page.status_code == 200
    assert len(res_page.json()) == 2
    assert "x-total-count" in res_page.headers


@pytest.mark.asyncio
async def test_event_stats_summary(client: AsyncClient):
    res = await client.get("/api/v1/events/stats/summary")
    assert res.status_code == 200
    data = res.json()
    assert "total_events" in data
    assert "severity_counts" in data
    assert "camera_counts" in data
    assert "hourly_counts_last_24h" in data
    assert "top_reasons" in data
    assert "false_positive_rate" in data
