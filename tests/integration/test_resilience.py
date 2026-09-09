"""Integration tests for System Resilience, Deduplication, and Outbox Fallback."""
import pytest
from httpx import AsyncClient
from apps.backend.services.outbox import outbox_service
from apps.backend.services.cache import cache_service
from apps.backend.services.event_service import event_service
from apps.backend.schemas.event import EventCreate


@pytest.mark.asyncio
async def test_event_idempotency_and_deduplication(client: AsyncClient, auth_headers: dict):
    # Setup camera prerequisite
    cam_payload = {
        "camera_id": "CAM-04",
        "name": "West Ravine Sentry",
        "location": "Sector 3A",
        "source_type": "file",
        "status": "online",
        "enabled": True
    }
    await client.post("/api/v1/cameras", json=cam_payload, headers=auth_headers)

    event_payload = {
        "event_id": "EVT-5001",
        "camera_id": "CAM-04",
        "track_id": "P500",
        "timestamp": "2026-09-07T18:30:00Z",
        "object_type": "person",
        "bbox": [100, 100, 200, 200],
        "confidence": 0.90,
        "zone": "restricted",
        "night": True,
        "direction": "toward_fence",
        "dwell_seconds": 15,
        "threat_score": 75,
        "severity": "HIGH",
        "reasons": ["restricted_zone"],
    }
    # First ingestion
    res1 = await client.post("/api/v1/events", json=event_payload, headers=auth_headers)
    assert res1.status_code in [200, 201, 202]

    # Second ingestion with identical event_id
    res2 = await client.post("/api/v1/events", json=event_payload, headers=auth_headers)
    assert res2.status_code in [200, 201]

    # Verify query returns exactly 1 item
    list_res = await client.get("/api/v1/events?track_id=P500")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1


@pytest.mark.asyncio
async def test_durable_outbox_zero_event_loss(client: AsyncClient, auth_headers: dict):
    # Setup camera prerequisite
    cam_payload = {
        "camera_id": "CAM-04",
        "name": "West Ravine Sentry",
        "location": "Sector 3A",
        "source_type": "file",
        "status": "online",
        "enabled": True
    }
    await client.post("/api/v1/cameras", json=cam_payload, headers=auth_headers)

    # Simulate DB outage by passing db=None directly to event_service
    outbox_event = EventCreate(
        event_id="EVT-5099",
        camera_id="CAM-04",
        track_id="P999_OUTBOX",
        timestamp="2026-09-07T18:30:00Z",
        object_type="person",
        bbox=[100, 100, 200, 200],
        confidence=0.91,
        zone="restricted",
        night=True,
        direction="toward_fence",
        dwell_seconds=25,
        threat_score=88,
        severity="CRITICAL",
        reasons=["restricted_zone", "loitering"],
    )

    resp, status_code = await event_service.ingest_event(db=None, event_in=outbox_event)
    assert status_code == 202
    assert resp.event_id == "EVT-5099"

    # Verify pending outbox count increased
    pending = await outbox_service.get_pending_count()
    assert pending >= 1

    # Now recover by draining outbox into the actual database
    import sys, os, importlib.util
    conftest_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "conftest.py"))
    spec = importlib.util.spec_from_file_location("local_conftest", conftest_path)
    conftest_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conftest_mod)
    outbox_service.session_factory = conftest_mod.TestingSessionLocal
    persisted = await outbox_service.process_outbox()
    assert persisted >= 1

    # Verify the event is now queryable via REST API
    res = await client.get("/api/v1/events/EVT-5099")
    assert res.status_code == 200
    assert res.json()["event_id"] == "EVT-5099"


@pytest.mark.asyncio
async def test_redis_failure_graceful_degradation():
    # Cache operations should not raise exceptions even when disconnected
    await cache_service.set("test_key", "test_value")
    val = await cache_service.get("test_key")
    assert val == "test_value"

    # Publish should succeed via fallback without error
    pub_res = await cache_service.publish("test_chan", "msg")
    assert pub_res >= 0
