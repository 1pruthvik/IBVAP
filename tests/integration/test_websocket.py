"""Integration tests for WebSocket Broadcasting, Subscriptions, and Filtering."""
import json
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock
from apps.backend.services.broadcaster import Broadcaster, ClientSubscription


@pytest.mark.asyncio
async def test_websocket_filtering_and_multiclient_dispatch():
    broadcaster = Broadcaster()

    # Create mock websockets for Client A and Client B
    mock_ws_a = AsyncMock()
    mock_ws_b = AsyncMock()

    client_a = ClientSubscription(mock_ws_a)
    client_b = ClientSubscription(mock_ws_b)

    # Client A wants min_severity=MEDIUM, all cameras
    broadcaster.update_subscription(client_a, {"min_severity": "MEDIUM", "camera_ids": []})

    # Client B wants min_severity=HIGH, only camera CAM-04
    broadcaster.update_subscription(client_b, {"min_severity": "HIGH", "camera_ids": ["CAM-04"]})

    broadcaster.active_clients.add(client_a)
    broadcaster.active_clients.add(client_b)

    # 1. Broadcast a MEDIUM event on CAM-04
    medium_event = {
        "event_id": "EVT-TEST-MED",
        "camera_id": "CAM-04",
        "severity": "MEDIUM",
        "threat_score": 55,
    }
    await broadcaster.broadcast("event.created", medium_event)

    # Client A should receive it (min_severity=MEDIUM)
    assert mock_ws_a.send_text.called
    sent_frame_a = json.loads(mock_ws_a.send_text.call_args[0][0])
    assert sent_frame_a["type"] == "event.created"
    assert sent_frame_a["data"]["event_id"] == "EVT-TEST-MED"

    # Client B should NOT receive it (requires HIGH)
    assert not mock_ws_b.send_text.called

    # Reset mocks
    mock_ws_a.reset_mock()
    mock_ws_b.reset_mock()

    # 2. Broadcast a HIGH event on CAM-01 (not in Client B's camera list)
    high_cam1_event = {
        "event_id": "EVT-TEST-HIGH-CAM1",
        "camera_id": "CAM-01",
        "severity": "HIGH",
        "threat_score": 75,
    }
    await broadcaster.broadcast("event.created", high_cam1_event)

    # Client A should receive it
    assert mock_ws_a.send_text.called
    # Client B should NOT receive it (filtered out by camera CAM-01)
    assert not mock_ws_b.send_text.called

    # Reset mocks
    mock_ws_a.reset_mock()
    mock_ws_b.reset_mock()

    # 3. Broadcast a HIGH event on CAM-04 (matches both)
    high_cam4_event = {
        "event_id": "EVT-TEST-HIGH-CAM4",
        "camera_id": "CAM-04",
        "severity": "HIGH",
        "threat_score": 80,
    }
    await broadcaster.broadcast("event.created", high_cam4_event)

    assert mock_ws_a.send_text.called
    assert mock_ws_b.send_text.called


@pytest.mark.asyncio
async def test_websocket_snapshot_and_replay():
    broadcaster = Broadcaster()
    mock_ws = AsyncMock()
    client = ClientSubscription(mock_ws)
    broadcaster.active_clients.add(client)

    # 1. Snapshot test
    events = [{"event_id": "EVT-SNAP-1", "severity": "HIGH"}]
    await broadcaster.send_snapshot(client, events)
    assert mock_ws.send_text.called
    snap_frame = json.loads(mock_ws.send_text.call_args[0][0])
    assert snap_frame["type"] == "snapshot"
    assert len(snap_frame["data"]["events"]) == 1

    # 2. Replay test
    mock_ws.reset_mock()
    await broadcaster.broadcast("event.created", {"event_id": "EVT-SEQ-1", "severity": "CRITICAL"})
    curr_seq = broadcaster.seq_counter

    await broadcaster.broadcast("event.created", {"event_id": "EVT-SEQ-2", "severity": "CRITICAL"})

    mock_ws.reset_mock()
    await broadcaster.handle_replay(client, after_seq=curr_seq)
    assert mock_ws.send_text.called
    replayed = json.loads(mock_ws.send_text.call_args[0][0])
    assert replayed["data"]["event_id"] == "EVT-SEQ-2"
