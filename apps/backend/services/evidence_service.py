"""Evidence Service: Deterministic Quality Scoring, Artifact Storage, and Streaming."""
import os
import yaml
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, Tuple, AsyncIterator
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from fastapi import UploadFile

from apps.backend.models.evidence import Evidence
from apps.backend.models.event import ThreatEvent
from apps.backend.services.storage import get_storage
from apps.backend.core.ids import generate_evidence_id
from apps.backend.core.exceptions import NotFoundException, StorageException, IBVAPException
from apps.backend.services.metrics import metrics_collector
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mkv", ".mov"}
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB


def load_evidence_weights() -> Dict[str, float]:
    """Load deterministic quality weights from configs/system.yaml."""
    yaml_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "configs", "system.yaml")
    try:
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            weights = data.get("evidence", {}).get("weights", {})
            if weights:
                return weights
    except Exception as e:
        logger.warning("failed_to_load_system_yaml_weights_using_defaults", error=str(e))

    return {
        "size": 0.20,
        "sharpness": 0.25,
        "occlusion": 0.15,
        "visibility": 0.15,
        "face_visible": 0.10,
        "plate_visible": 0.05,
        "angle": 0.10,
    }


def compute_quality_score(breakdown: Optional[Dict[str, float]]) -> float:
    """Calculate deterministic evidence quality score between 0.0 and 1.0."""
    if not breakdown:
        return 0.5

    weights = load_evidence_weights()
    score = 0.0
    total_weight = 0.0

    for factor, weight in weights.items():
        val = float(breakdown.get(factor, 0.0))
        # Occlusion penalty (less occlusion means higher score)
        if factor == "occlusion":
            score += (1.0 - max(0.0, min(1.0, val))) * weight
        else:
            score += max(0.0, min(1.0, val)) * weight
        total_weight += weight

    if total_weight > 0:
        score = score / total_weight

    return round(max(0.0, min(1.0, score)), 4)


class EvidenceService:
    """Evidence management, scoring, storage, and retrieval."""

    def __init__(self):
        self.storage = get_storage()

    def _validate_file(self, filename: str, content: bytes, is_video: bool = False):
        ext = os.path.splitext(filename)[1].lower()
        allowed = ALLOWED_VIDEO_EXTENSIONS if is_video else ALLOWED_IMAGE_EXTENSIONS
        if ext not in allowed:
            raise IBVAPException(
                code="INVALID_FILE_TYPE",
                message=f"File extension '{ext}' is not permitted. Allowed: {list(allowed)}",
                status_code=400,
            )
        if len(content) > MAX_FILE_SIZE:
            raise IBVAPException(
                code="FILE_TOO_LARGE",
                message=f"File size {len(content)} bytes exceeds maximum allowed limit of {MAX_FILE_SIZE} bytes.",
                status_code=400,
            )

    async def upload_evidence(
        self,
        db: AsyncSession,
        event_id: str,
        camera_id: str,
        image_file: Optional[UploadFile] = None,
        clip_file: Optional[UploadFile] = None,
        quality_breakdown: Optional[Dict[str, float]] = None,
    ) -> Evidence:
        """Process evidence upload, store files, compute quality, and update best evidence."""
        # 1. Verify event exists
        stmt = select(ThreatEvent).where(ThreatEvent.event_id == event_id)
        res = await db.execute(stmt)
        event = res.scalar_one_or_none()
        if not event:
            raise NotFoundException(f"Threat event {event_id} does not exist.")

        evidence_id = generate_evidence_id()
        image_path = None
        clip_path = None
        total_bytes = 0
        checksum_sha256 = None

        try:
            # 2. Process image
            if image_file:
                image_bytes = await image_file.read()
                self._validate_file(image_file.filename, image_bytes, is_video=False)
                object_key = f"{camera_id}/{event_id}/{evidence_id}_snapshot{os.path.splitext(image_file.filename)[1]}"
                stored_path, b_size, sha256 = await self.storage.put_object(
                    object_key,
                    image_bytes,
                    content_type=image_file.content_type or "image/jpeg",
                )
                image_path = stored_path
                total_bytes += b_size
                checksum_sha256 = sha256

            # 3. Process video clip
            if clip_file:
                clip_bytes = await clip_file.read()
                self._validate_file(clip_file.filename, clip_bytes, is_video=True)
                object_key = f"{camera_id}/{event_id}/{evidence_id}_clip{os.path.splitext(clip_file.filename)[1]}"
                stored_path, b_size, sha256 = await self.storage.put_object(
                    object_key,
                    clip_bytes,
                    content_type=clip_file.content_type or "video/mp4",
                )
                clip_path = stored_path
                total_bytes += b_size
                if not checksum_sha256:
                    checksum_sha256 = sha256

            # 4. Compute quality score
            quality_score = compute_quality_score(quality_breakdown)

            # 5. Persist evidence record
            evidence = Evidence(
                evidence_id=evidence_id,
                event_id=event_id,
                camera_id=camera_id,
                image_path=image_path,
                clip_path=clip_path,
                quality_score=quality_score,
                quality_breakdown=quality_breakdown or {},
                is_best_evidence=False,
                timestamp=datetime.now(timezone.utc),
                bytes_size=total_bytes,
                checksum_sha256=checksum_sha256,
            )
            db.add(evidence)
            await db.flush()

            # 6. Recalculate best evidence for this event atomically
            await self.recalculate_best_evidence(db, event_id)
            await db.commit()
            await db.refresh(evidence)

            metrics_collector.evidence_uploads_total += 1
            return evidence

        except Exception as e:
            await db.rollback()
            metrics_collector.evidence_failures_total += 1
            logger.error("evidence_upload_failed", event_id=event_id, error=str(e))
            raise

    async def recalculate_best_evidence(self, db: AsyncSession, event_id: str):
        """Deterministically determine the single best evidence item per event."""
        stmt = (
            select(Evidence)
            .where(Evidence.event_id == event_id)
            .order_by(Evidence.quality_score.desc(), Evidence.timestamp.asc())
        )
        res = await db.execute(stmt)
        items = list(res.scalars().all())

        if not items:
            return

        best_item = items[0]
        for item in items:
            item.is_best_evidence = False
        await db.flush()

        best_item.is_best_evidence = True

    async def get_event_evidence_list(self, db: AsyncSession, event_id: str) -> List[Evidence]:
        """Return all evidence for an event, sorted with best evidence first."""
        stmt = (
            select(Evidence)
            .where(Evidence.event_id == event_id)
            .order_by(Evidence.is_best_evidence.desc(), Evidence.quality_score.desc())
        )
        res = await db.execute(stmt)
        return list(res.scalars().all())

    async def get_evidence_by_id(self, db: AsyncSession, evidence_id: str) -> Evidence:
        stmt = select(Evidence).where(Evidence.evidence_id == evidence_id)
        res = await db.execute(stmt)
        evidence = res.scalar_one_or_none()
        if not evidence:
            raise NotFoundException(f"Evidence record {evidence_id} not found.")
        return evidence

    async def stream_evidence_file(
        self,
        db: AsyncSession,
        evidence_id: str,
        start_byte: Optional[int] = None,
        end_byte: Optional[int] = None,
    ) -> Tuple[AsyncIterator[bytes], int, int, str]:
        evidence = await self.get_evidence_by_id(db, evidence_id)
        target_path = evidence.image_path or evidence.clip_path
        if not target_path:
            raise NotFoundException(f"No binary artifact stored for evidence {evidence_id}")

        return await self.storage.get_object_stream(target_path, start_byte, end_byte)


evidence_service = EvidenceService()
