"""Data Retention and Downsampling Background Worker."""
import asyncio
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, delete, and_
from apps.backend.database import session as sess_module
from apps.backend.models.event import ThreatEvent
from apps.backend.models.evidence import Evidence
from apps.backend.models.camera_health import CameraHealth
from apps.backend.core.config import settings
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


class RetentionService:
    """Prunes expired evidence and downsamples historical health metrics."""

    def __init__(self):
        self._running = False

    async def run_retention_cycle(self):
        now = datetime.now(timezone.utc)
        evidence_cutoff = now - timedelta(days=settings.EVIDENCE_RETENTION_DAYS)
        low_evidence_cutoff = now - timedelta(days=3)  # aggressive prune for LOW evidence
        health_cutoff = now - timedelta(days=settings.HEALTH_RETENTION_DAYS)

        try:
            async with sess_module.AsyncSessionLocal() as session:
                # 1. Prune LOW severity evidence older than 3 days
                low_ev_stmt = (
                    select(Evidence.evidence_id)
                    .join(ThreatEvent, Evidence.event_id == ThreatEvent.event_id)
                    .where(and_(ThreatEvent.severity == "LOW", Evidence.timestamp < low_evidence_cutoff))
                )
                low_res = await session.execute(low_ev_stmt)
                low_ids = low_res.scalars().all()
                if low_ids:
                    del_stmt = delete(Evidence).where(Evidence.evidence_id.in_(low_ids))
                    await session.execute(del_stmt)
                    logger.info("pruned_low_severity_evidence", count=len(low_ids))

                # 2. Prune old general evidence beyond retention window
                gen_del = delete(Evidence).where(Evidence.timestamp < evidence_cutoff)
                await session.execute(gen_del)

                # 3. Prune historical camera health older than 7 days
                health_del = delete(CameraHealth).where(CameraHealth.recorded_at < health_cutoff)
                await session.execute(health_del)

                await session.commit()
                logger.info("retention_cycle_completed_successfully")

        except Exception as e:
            logger.error("retention_cycle_error", error=str(e))

    async def run_worker(self):
        self._running = True
        logger.info("retention_worker_started")
        await asyncio.sleep(5.0)
        while self._running:
            await self.run_retention_cycle()
            # Run once every 12 hours
            await asyncio.sleep(12 * 3600)

    def stop_worker(self):
        self._running = False


retention_service = RetentionService()
