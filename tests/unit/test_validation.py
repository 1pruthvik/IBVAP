"""Unit tests for Pydantic validations, canonical contracts, reason mappings, and quality scoring."""
import pytest
from datetime import datetime, timezone
from pydantic import ValidationError

from apps.backend.schemas.event import EventCreate
from apps.backend.schemas.common import (
    SeverityLevel,
    MovementDirection,
    TTFStatus,
    map_reasons_to_human,
)
from apps.backend.core.ids import (
    validate_event_id,
    validate_camera_id,
    generate_event_id,
    generate_evidence_id,
)
from apps.backend.services.evidence_service import compute_quality_score


def test_valid_canonical_event():
    valid_data = {
        "event_id": "EVT-1024",
        "camera_id": "CAM-04",
        "track_id": "P104",
        "timestamp": "2026-09-07T18:30:00Z",
        "object_type": "person",
        "bbox": [320, 180, 510, 620],
        "confidence": 0.94,
        "zone": "restricted",
        "night": True,
        "direction": "toward_fence",
        "dwell_seconds": 31,
        "ttf_seconds": 22,
        "ttf_status": None,
        "threat_score": 87,
        "severity": "CRITICAL",
        "reasons": ["restricted_zone", "night_movement", "toward_fence", "loitering"]
    }
    event = EventCreate(**valid_data)
    assert event.event_id == "EVT-1024"
    assert event.confidence == 0.94
    assert event.ttf_seconds == 22
    assert event.threat_score == 87
    assert event.severity == SeverityLevel.CRITICAL


def test_invalid_bbox_coordinates():
    data = {
        "event_id": "EVT-1024",
        "camera_id": "CAM-04",
        "track_id": "P104",
        "timestamp": "2026-09-07T18:30:00Z",
        "object_type": "person",
        "bbox": [510, 180, 320, 620],  # x1 > x2 is invalid!
        "confidence": 0.94,
        "zone": "restricted",
        "night": True,
        "direction": "toward_fence",
        "dwell_seconds": 31,
        "threat_score": 87,
        "severity": "CRITICAL",
        "reasons": ["restricted_zone"]
    }
    with pytest.raises(ValidationError) as exc:
        EventCreate(**data)
    assert "x1" in str(exc.value)


def test_confidence_boundary_validation():
    data = {
        "event_id": "EVT-1024",
        "camera_id": "CAM-04",
        "track_id": "P104",
        "timestamp": "2026-09-07T18:30:00Z",
        "object_type": "person",
        "bbox": [100, 100, 200, 200],
        "confidence": 1.5,  # > 1.0 is invalid!
        "zone": "restricted",
        "night": True,
        "direction": "toward_fence",
        "dwell_seconds": 10,
        "threat_score": 50,
        "severity": "MEDIUM",
        "reasons": ["restricted_zone"]
    }
    with pytest.raises(ValidationError):
        EventCreate(**data)


def test_threat_score_boundary_validation():
    data = {
        "event_id": "EVT-1024",
        "camera_id": "CAM-04",
        "track_id": "P104",
        "timestamp": "2026-09-07T18:30:00Z",
        "object_type": "person",
        "bbox": [100, 100, 200, 200],
        "confidence": 0.8,
        "zone": "restricted",
        "night": True,
        "direction": "toward_fence",
        "dwell_seconds": 10,
        "threat_score": 150,  # > 100 is invalid!
        "severity": "CRITICAL",
        "reasons": ["restricted_zone"]
    }
    with pytest.raises(ValidationError):
        EventCreate(**data)


def test_ttf_null_preservation():
    data = {
        "event_id": "EVT-1025",
        "camera_id": "CAM-01",
        "track_id": "P105",
        "timestamp": "2026-09-07T18:30:00Z",
        "object_type": "person",
        "bbox": [100, 100, 200, 200],
        "confidence": 0.85,
        "zone": "buffer",
        "night": False,
        "direction": "stationary",
        "dwell_seconds": 5,
        "ttf_seconds": None,
        "ttf_status": "speed_zero",
        "threat_score": 30,
        "severity": "LOW",
        "reasons": ["loitering"]
    }
    event = EventCreate(**data)
    assert event.ttf_seconds is None
    assert event.ttf_status == TTFStatus.speed_zero


def test_empty_reasons_rejected():
    data = {
        "event_id": "EVT-1024",
        "camera_id": "CAM-04",
        "track_id": "P104",
        "timestamp": "2026-09-07T18:30:00Z",
        "object_type": "person",
        "bbox": [100, 100, 200, 200],
        "confidence": 0.8,
        "zone": "restricted",
        "night": True,
        "direction": "toward_fence",
        "dwell_seconds": 10,
        "threat_score": 50,
        "severity": "MEDIUM",
        "reasons": []  # Empty reasons not allowed
    }
    with pytest.raises(ValidationError):
        EventCreate(**data)


def test_human_reason_mapping():
    reasons = ["restricted_zone", "night_movement", "toward_fence", "loitering"]
    human_reasons = map_reasons_to_human(reasons)
    assert human_reasons == [
        "Restricted-zone entry",
        "Night-time movement",
        "Movement toward perimeter fence",
        "Loitering detected"
    ]


def test_id_validation_and_generation():
    assert validate_event_id("EVT-1024") is True
    assert validate_event_id("INVALID-1024") is False
    assert validate_camera_id("CAM-01") is True
    assert validate_camera_id("CAM-PERIMETER-02") is True
    assert validate_camera_id("WRONG_CAM") is False

    assert generate_event_id(42) == "EVT-0042"
    evd_id = generate_evidence_id()
    assert evd_id.startswith("EVD-")


def test_deterministic_evidence_quality_scoring():
    breakdown_high = {
        "size": 0.9,
        "sharpness": 0.95,
        "occlusion": 0.0,
        "visibility": 0.9,
        "face_visible": 0.9,
        "plate_visible": 0.0,
        "angle": 0.9,
    }
    score_high = compute_quality_score(breakdown_high)
    assert 0.85 <= score_high <= 1.0

    breakdown_low = {
        "size": 0.2,
        "sharpness": 0.1,
        "occlusion": 0.9,
        "visibility": 0.2,
        "face_visible": 0.0,
        "plate_visible": 0.0,
        "angle": 0.1,
    }
    score_low = compute_quality_score(breakdown_low)
    assert 0.0 <= score_low <= 0.3
    assert score_high > score_low
