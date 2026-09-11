"""Real-time WebSocket Broadcaster, Subscription Manager, and Event Replay."""
import json
import asyncio
from datetime import datetime, timezone
from typing import Dict, Set, Optional, List, Any
from fastapi import WebSocket, WebSocketDisconnect
from apps.backend.core.config import settings
from apps.backend.services.cache import cache_service
from apps.backend.services.metrics import metrics_collector
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)

SEVERITY_WEIGHTS = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}


class ClientSubscription:
    """Represents a connected client with active subscriptions, backpressure queue, and filters."""

    def __init__(self, websocket: WebSocket):
        self.websocket = websocket
        self.min_severity: Optional[str] = None
        self.camera_ids: Set[str] = set()
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=settings.WS_MAX_QUEUE_SIZE)
        self.last_seen: datetime = datetime.now(timezone.utc)
        self.is_alive = True


class Broadcaster:
    """Manages WebSocket clients, Pub/Sub fanout, filtering, snapshots, and replay."""

    def __init__(self):
        self.active_clients: Set[ClientSubscription] = set()
        self.seq_counter: int = 1000
        self.recent_events_buffer: List[Dict[str, Any]] = []
        self.max_buffer_size: int = 500
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> ClientSubscription:
        await websocket.accept()
        client = ClientSubscription(websocket)
        async with self._lock:
            self.active_clients.add(client)
            metrics_collector.ws_connections_active = len(self.active_clients)
            metrics_collector.ws_connections_total += 1
        logger.info("websocket_client_connected", total_active=len(self.active_clients))
        return client

    async def disconnect(self, client: ClientSubscription):
        client.is_alive = False
        async with self._lock:
            if client in self.active_clients:
                self.active_clients.remove(client)
                metrics_collector.ws_connections_active = len(self.active_clients)
                metrics_collector.ws_disconnects_total += 1
        logger.info("websocket_client_disconnected", remaining_active=len(self.active_clients))

    def update_subscription(self, client: ClientSubscription, payload: dict):
        """Update client filter parameters."""
        client.min_severity = payload.get("min_severity")
        camera_ids = payload.get("camera_ids")
        if camera_ids is not None:
            client.camera_ids = set(camera_ids)
        logger.info(
            "client_subscription_updated",
            min_severity=client.min_severity,
            cameras=list(client.camera_ids),
        )

    def _matches_filter(self, client: ClientSubscription, message_type: str, data: dict) -> bool:
        """Evaluate if an event passes client severity and camera filter."""
        if message_type not in ["event.created", "event.acknowledged"]:
            return True  # System messages, heartbeats, snapshots always delivered

        # Camera filter
        cam_id = data.get("camera_id")
        if client.camera_ids and cam_id and cam_id not in client.camera_ids:
            return False

        # Severity filter
        if client.min_severity:
            evt_severity = data.get("severity", "LOW")
            min_wt = SEVERITY_WEIGHTS.get(client.min_severity.upper(), 1)
            evt_wt = SEVERITY_WEIGHTS.get(evt_severity.upper(), 1)
            if evt_wt < min_wt:
                return False

        return True

    def _format_frame(self, msg_type: str, data: Any) -> Dict[str, Any]:
        self.seq_counter += 1
        return {
            "type": msg_type,
            "ts": datetime.now(timezone.utc).isoformat(),
            "seq": self.seq_counter,
            "data": data,
        }

    async def broadcast(self, msg_type: str, data: Any):
        """Broadcast a message frame to all matching clients."""
        frame = self._format_frame(msg_type, data)
        raw_json = json.dumps(frame)

        # Store in buffer for snapshot / replay
        if msg_type in ["event.created", "event.acknowledged"]:
            self.recent_events_buffer.append(frame)
            if len(self.recent_events_buffer) > self.max_buffer_size:
                self.recent_events_buffer.pop(0)

        # Publish to Redis channel (if available)
        await cache_service.publish(settings.REDIS_CHANNEL_EVENTS, raw_json)

        # Fan-out to connected clients
        dead_clients = []
        async with self._lock:
            clients = list(self.active_clients)

        async def send_to_client(client: ClientSubscription):
            if not client.is_alive:
                return
            if not self._matches_filter(client, msg_type, data):
                return

            try:
                # Handle bounded queue backpressure
                if client.queue.full():
                    metrics_collector.ws_queue_overflow_total += 1
                    logger.warning("websocket_client_queue_full_dropping_frame")
                    try:
                        client.queue.get_nowait()
                    except asyncio.QueueEmpty:
                        pass
                await client.websocket.send_text(raw_json)
                metrics_collector.ws_messages_sent += 1
            except Exception as e:
                logger.warning("websocket_send_failed", error=str(e))
                dead_clients.append(client)

        if clients:
            await asyncio.gather(*[send_to_client(c) for c in clients], return_exceptions=True)

        for dc in dead_clients:
            await self.disconnect(dc)

    async def send_snapshot(self, client: ClientSubscription, events: List[Dict[str, Any]]):
        """Send current incident snapshot to a freshly connected client."""
        snapshot_frame = self._format_frame(
            "snapshot",
            {"events": events[: settings.WS_SNAPSHOT_LIMIT]}
        )
        try:
            await client.websocket.send_text(json.dumps(snapshot_frame))
        except Exception as e:
            logger.warning("websocket_snapshot_send_failed", error=str(e))

    async def handle_replay(self, client: ClientSubscription, after_seq: int):
        """Replay missed frames to client requesting resume."""
        missed = [f for f in self.recent_events_buffer if f["seq"] > after_seq]
        logger.info("replaying_missed_frames", count=len(missed), after_seq=after_seq)
        for frame in missed:
            if self._matches_filter(client, frame["type"], frame["data"]):
                try:
                    await client.websocket.send_text(json.dumps(frame))
                except Exception:
                    break


    def broadcast_sync(self, msg_type: str, data: Any):
        """Thread-safe synchronous broadcast helper for background OpenCV / Streamer threads."""
        try:
            loop = getattr(self, "loop", None)
            if loop and loop.is_running():
                asyncio.run_coroutine_threadsafe(self.broadcast(msg_type, data), loop)
            else:
                try:
                    cur_loop = asyncio.get_event_loop()
                    if cur_loop.is_running():
                        asyncio.run_coroutine_threadsafe(self.broadcast(msg_type, data), cur_loop)
                except Exception:
                    pass
        except Exception:
            pass


broadcaster = Broadcaster()
