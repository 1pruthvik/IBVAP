"""Durable Outbox Service for Zero Event Loss."""
import os
import json
import asyncio
from typing import List, Dict, Any, Optional
from sqlalchemy import select
from apps.backend.core.config import settings
from apps.backend.database import session as sess_module
from apps.backend.models.event import ThreatEvent
from apps.backend.services.metrics import metrics_collector
from apps.backend.core.logging import get_logger

try:
    import aiofiles
    HAS_AIOFILES = True
except ImportError:
    HAS_AIOFILES = False

logger = get_logger(__name__)


class OutboxService:
    """Manages append-only JSONL outbox queue and background replay worker."""

    def __init__(self, outbox_dir: Optional[str] = None):
        self.outbox_dir = outbox_dir or settings.OUTBOX_DIR
        os.makedirs(self.outbox_dir, exist_ok=True)
        self.outbox_file = os.path.join(self.outbox_dir, "events_outbox.jsonl")
        self._running = False
        self._lock = asyncio.Lock()

    async def _append_line(self, line: str):
        if HAS_AIOFILES:
            async with aiofiles.open(self.outbox_file, "a", encoding="utf-8") as f:
                await f.write(line + "\n")
        else:
            def _sync_append():
                with open(self.outbox_file, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            await asyncio.to_thread(_sync_append)

    async def _read_all_lines(self) -> List[str]:
        if not os.path.exists(self.outbox_file):
            return []
        if HAS_AIOFILES:
            async with aiofiles.open(self.outbox_file, "r", encoding="utf-8") as f:
                return await f.readlines()
        else:
            def _sync_read():
                with open(self.outbox_file, "r", encoding="utf-8") as f:
                    return f.readlines()
            return await asyncio.to_thread(_sync_read)

    async def _write_all_lines(self, lines: List[str]):
        if HAS_AIOFILES:
            async with aiofiles.open(self.outbox_file, "w", encoding="utf-8") as f:
                for line in lines:
                    await f.write(line + "\n")
        else:
            def _sync_write():
                with open(self.outbox_file, "w", encoding="utf-8") as f:
                    for line in lines:
                        f.write(line + "\n")
            await asyncio.to_thread(_sync_write)

    async def enqueue_event(self, event_dict: Dict[str, Any]) -> None:
        """Atomically append an event to the persistent JSONL outbox."""
        async with self._lock:
            line = json.dumps(event_dict, default=str)
            await self._append_line(line)
            metrics_collector.outbox_size = await self.get_pending_count()
        logger.warn(
            "event_enqueued_to_outbox",
            event_id=event_dict.get("event_id"),
            outbox_file=self.outbox_file,
        )

    async def get_pending_count(self) -> int:
        if not os.path.exists(self.outbox_file):
            return 0
        try:
            lines = await self._read_all_lines()
            return sum(1 for line in lines if line.strip())
        except Exception:
            return 0

    async def process_outbox(self) -> int:
        """Drain and persist all pending outbox records into PostgreSQL."""
        if not os.path.exists(self.outbox_file):
            return 0

        async with self._lock:
            lines_to_keep = []
            persisted_count = 0

            lines = await self._read_all_lines()
            if not lines:
                return 0

            metrics_collector.outbox_retries += 1

            for line in lines:
                line_str = line.strip()
                if not line_str:
                    continue
                try:
                    event_data = json.loads(line_str)
                    success = await self._persist_event_to_db(event_data)
                    if success:
                        persisted_count += 1
                        metrics_collector.outbox_processed_total += 1
                    else:
                        lines_to_keep.append(line_str)
                except Exception as e:
                    logger.error("outbox_entry_processing_error", error=str(e), line=line_str)
                    lines_to_keep.append(line_str)

            # Rewrite outbox with any remaining unpersisted items
            await self._write_all_lines(lines_to_keep)

            metrics_collector.outbox_size = len(lines_to_keep)

            if persisted_count > 0:
                logger.info(
                    "outbox_records_drained_to_postgres",
                    persisted_count=persisted_count,
                    remaining=len(lines_to_keep),
                )
            return persisted_count

    async def _persist_event_to_db(self, ev: Dict[str, Any]) -> bool:
        try:
            from datetime import datetime
            factory = getattr(self, "session_factory", None) or sess_module.AsyncSessionLocal
            async with factory() as session:
                # Check for existing idempotency
                stmt = select(ThreatEvent).where(ThreatEvent.event_id == ev["event_id"])
                res = await session.execute(stmt)
                if not res.scalar_one_or_none():
                    ts = ev["timestamp"]
                    if isinstance(ts, str):
                        ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                    
                    event_obj = ThreatEvent(
                        event_id=ev["event_id"],
                        camera_id=ev["camera_id"],
                        track_id=ev["track_id"],
                        timestamp=ts,
                        event_type=ev.get("event_type", "threat"),
                        object_type=ev["object_type"],
                        bbox=ev["bbox"],
                        confidence=ev["confidence"],
                        zone=ev["zone"],
                        night=ev["night"],
                        direction=ev["direction"],
                        dwell_seconds=ev["dwell_seconds"],
                        ttf_seconds=ev.get("ttf_seconds"),
                        ttf_status=ev.get("ttf_status"),
                        threat_score=ev["threat_score"],
                        severity=ev["severity"],
                        reasons=ev["reasons"],
                        association_confidence=ev.get("association_confidence"),
                        related_event_ids=ev.get("related_event_ids", []),
                        acknowledged=ev.get("acknowledged", False),
                    )
                    session.add(event_obj)
                    await session.commit()
                return True
        except Exception as e:
            logger.warning("outbox_db_persist_retry_failed", event_id=ev.get("event_id"), error=str(e))
            return False

    async def run_worker(self):
        """Background worker loop continuously draining outbox."""
        self._running = True
        logger.info("outbox_worker_started")
        await asyncio.sleep(2.0)
        while self._running:
            try:
                await self.process_outbox()
            except Exception as e:
                logger.error("outbox_worker_exception", error=str(e))
            await asyncio.sleep(settings.OUTBOX_RETRY_INTERVAL_SECONDS)

    def stop_worker(self):
        self._running = False


outbox_service = OutboxService()
