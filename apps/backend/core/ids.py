"""Identifier helpers and canonical ID format validators for IBVAP."""
import re
import uuid

EVENT_ID_REGEX = re.compile(r"^EVT-\d+$")
CAMERA_ID_REGEX = re.compile(r"^CAM[ -_]?[a-zA-Z0-9_\- ]+$", re.IGNORECASE)
EVIDENCE_ID_REGEX = re.compile(r"^EVD-[a-zA-Z0-9_-]+$")


def validate_event_id(event_id: str) -> bool:
    """Validate canonical format EVT-####."""
    return bool(EVENT_ID_REGEX.match(event_id))


def validate_camera_id(camera_id: str) -> bool:
    """Validate canonical or flexible camera ID format (starts with CAM)."""
    if not camera_id or not isinstance(camera_id, str):
        return False
    return bool(CAMERA_ID_REGEX.match(camera_id.strip()))


def generate_event_id(seq: int) -> str:
    """Generate sequential or formatted event ID."""
    return f"EVT-{seq:04d}"


def generate_evidence_id() -> str:
    """Generate unique evidence identifier."""
    return f"EVD-{uuid.uuid4().hex[:12].upper()}"


def generate_request_id() -> str:
    """Generate unique request identifier for telemetry/tracing."""
    return f"req-{uuid.uuid4().hex[:8]}"
