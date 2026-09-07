"""Threat Event Management and Ingestion APIs."""
from typing import List, Optional
from fastapi import APIRouter
from apps.inference.threat.threat_engine import ThreatEvent

router = APIRouter()

# In-memory mock store for demonstration
_EVENT_STORE: List[ThreatEvent] = []


@router.get("", response_model=List[ThreatEvent])
async def list_events(severity: Optional[str] = None, camera_id: Optional[str] = None):
    """Query threat events with optional filtering."""
    results = _EVENT_STORE
    if severity:
        results = [e for e in results if e.severity.upper() == severity.upper()]
    if camera_id:
        results = [e for e in results if e.camera_id == camera_id]
    return results


@router.post("", response_model=ThreatEvent)
async def create_event(event: ThreatEvent):
    """Ingest new threat event produced by the inference engine."""
    _EVENT_STORE.append(event)
    return event
