"""Evidence Management REST and Streaming Endpoints."""
import json
import re
from typing import List, Optional
from fastapi import (
    APIRouter, Depends, Query, Path, UploadFile, File,
    Form, Request, Response, status
)
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backend.api.deps import get_db, verify_api_key, verify_read_api_key
from apps.backend.schemas.evidence import EvidenceResponse, EvidenceDetailResponse
from apps.backend.services.evidence_service import evidence_service
from apps.backend.core.config import settings

router = APIRouter()


@router.post(
    "",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload evidence artifact"
)
async def upload_evidence(
    event_id: str = Form(..., pattern=r"^EVT-\d+$"),
    camera_id: str = Form(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    quality_breakdown: Optional[str] = Form(None, description="JSON string of quality metrics"),
    image: Optional[UploadFile] = File(None, description="Snapshot image artifact (JPEG/PNG)"),
    clip: Optional[UploadFile] = File(None, description="Video clip artifact (MP4)"),
    db: AsyncSession = Depends(get_db),
    _auth: str = Depends(verify_api_key),
):
    """
    Upload an evidence artifact for an incident. Calculates SHA256 checksum,
    computes deterministic quality score, persists to storage (with fallback),
    and updates the single best evidence flag for the event.
    """
    breakdown_dict = None
    if quality_breakdown:
        try:
            breakdown_dict = json.loads(quality_breakdown)
        except Exception:
            pass

    evidence = await evidence_service.upload_evidence(
        db=db,
        event_id=event_id,
        camera_id=camera_id,
        image_file=image,
        clip_file=clip,
        quality_breakdown=breakdown_dict,
    )
    return EvidenceResponse.model_validate(evidence)


@router.get(
    "/events/{event_id}/evidence",
    response_model=List[EvidenceResponse],
    summary="Get all evidence for an event"
)
async def get_event_evidence(
    event_id: str = Path(..., pattern=r"^EVT-\d+$"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve all evidence items for an incident, sorted with best evidence first."""
    items = await evidence_service.get_event_evidence_list(db, event_id)
    return [EvidenceResponse.model_validate(i) for i in items]


@router.get(
    "/{evidence_id}",
    response_model=EvidenceDetailResponse,
    summary="Get evidence metadata"
)
async def get_evidence(
    evidence_id: str = Path(..., description="Evidence identifier EVD-####"),
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve evidence metadata, storage location, and streaming URL."""
    evidence = await evidence_service.get_evidence_by_id(db, evidence_id)
    base_url = str(request.base_url).rstrip("/") if request else "http://localhost:8000"
    file_url = f"{base_url}/api/v1/evidence/{evidence_id}/file"

    return EvidenceDetailResponse(
        evidence_id=evidence.evidence_id,
        event_id=evidence.event_id,
        camera_id=evidence.camera_id,
        image_path=evidence.image_path,
        clip_path=evidence.clip_path,
        quality_score=evidence.quality_score,
        quality_breakdown=evidence.quality_breakdown or {},
        is_best_evidence=evidence.is_best_evidence,
        timestamp=evidence.timestamp,
        bytes_size=evidence.bytes_size,
        checksum_sha256=evidence.checksum_sha256,
        storage_backend=settings.STORAGE_BACKEND,
        file_info={"path": evidence.image_path or evidence.clip_path},
        download_url=file_url,
        file_url=file_url,
    )


@router.get("/{evidence_id}/file", summary="Stream evidence media artifact with Range support")
async def stream_evidence_file(
    request: Request,
    evidence_id: str = Path(..., description="Evidence identifier EVD-####"),
    db: AsyncSession = Depends(get_db),
):
    """
    Stream binary video or image file with HTTP 206 Partial Content Range support
    to ensure smooth playback and low memory usage.
    """
    range_header = request.headers.get("Range")
    start_byte = None
    end_byte = None

    if range_header:
        range_match = re.match(r"bytes=(\d+)-(\d*)", range_header)
        if range_match:
            start_byte = int(range_match.group(1))
            if range_match.group(2):
                end_byte = int(range_match.group(2))

    stream_gen, total_size, content_length, content_type = await evidence_service.stream_evidence_file(
        db, evidence_id, start_byte, end_byte
    )

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
        "Content-Type": content_type,
    }

    if start_byte is not None:
        end = end_byte if end_byte is not None else (total_size - 1)
        headers["Content-Range"] = f"bytes {start_byte}-{end}/{total_size}"
        return StreamingResponse(
            stream_gen,
            status_code=status.HTTP_206_PARTIAL_CONTENT,
            headers=headers,
            media_type=content_type,
        )

    return StreamingResponse(
        stream_gen,
        status_code=status.HTTP_200_OK,
        headers=headers,
        media_type=content_type,
    )
