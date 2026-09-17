"""WebSocket Real-Time Notification and Streaming Endpoint."""
import json
import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from apps.backend.database import session as sess_module
from apps.backend.models.event import ThreatEvent
from apps.backend.services.broadcaster import broadcaster
from apps.backend.core.config import settings
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


@router.websocket("/ws/events")
async def websocket_events_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time threat notifications, camera status changes,
    interactive subscriptions, heartbeats, snapshots, and event replay.
    """
    client = await broadcaster.connect(websocket)

    # 1. Send initial snapshot of recent events
    try:
        async with sess_module.AsyncSessionLocal() as session:
            stmt = select(ThreatEvent).order_by(ThreatEvent.timestamp.desc()).limit(settings.WS_SNAPSHOT_LIMIT)
            res = await session.execute(stmt)
            recent_events = [
                {
                    "event_id": e.event_id,
                    "camera_id": e.camera_id,
                    "track_id": e.track_id,
                    "timestamp": e.timestamp.isoformat(),
                    "object_type": e.object_type,
                    "bbox": e.bbox,
                    "confidence": e.confidence,
                    "zone": e.zone,
                    "night": e.night,
                    "direction": e.direction,
                    "threat_score": e.threat_score,
                    "severity": e.severity,
                    "reasons": e.reasons,
                    "acknowledged": e.acknowledged,
                }
                for e in res.scalars().all()
            ]
            await broadcaster.send_snapshot(client, recent_events)
    except Exception as e:
        logger.warning("failed_to_send_initial_ws_snapshot", error=str(e))

    # 2. Heartbeat background task
    async def heartbeat_loop():
        while client.is_alive:
            await asyncio.sleep(settings.WS_HEARTBEAT_SECONDS)
            if client.is_alive:
                try:
                    await websocket.send_text(json.dumps({
                        "type": "heartbeat",
                        "ts": datetime.now(timezone.utc).isoformat(),
                    }))
                except Exception:
                    break

    heartbeat_task = asyncio.create_task(heartbeat_loop())

    # 3. Client message receive loop
    try:
        while True:
            text_data = await websocket.receive_text()
            client.last_seen = datetime.now(timezone.utc)
            try:
                msg = json.loads(text_data)
                msg_type = msg.get("type")

                if msg_type == "subscribe":
                    broadcaster.update_subscription(client, msg)
                elif msg_type == "resume":
                    after_seq = msg.get("after_seq", 0)
                    await broadcaster.handle_replay(client, after_seq)
                elif msg_type == "ping":
                    await websocket.send_text(json.dumps({
                        "type": "pong",
                        "ts": datetime.now(timezone.utc).isoformat(),
                    }))
            except json.JSONDecodeError:
                logger.warning("invalid_websocket_json_received", payload=text_data)
    except WebSocketDisconnect:
        logger.info("websocket_disconnected_cleanly")
    except Exception as e:
        logger.warning("websocket_exception", error=str(e))
    finally:
        heartbeat_task.cancel()
        await broadcaster.disconnect(client)
