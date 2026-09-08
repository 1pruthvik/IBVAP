"""Unit tests for Specialist-AI Conditional Trigger Engine (Face/Re-ID and ANPR)."""
from pathlib import Path
import cv2
import numpy as np
import pytest

from apps.inference.face import FaceVerifier
from apps.inference.anpr import ANPRReader
from apps.inference.detector.triggers import (
    CropQualityGate,
    SpecialistTriggerRouter,
    PersonSpecialistResult,
    VehicleSpecialistResult,
    QualityAssessment,
)
from apps.inference.tracker import TrackObject


def test_quality_gate_usable_crop():
    """Verify quality gate passes a sharp, well-sized crop."""
    gate = CropQualityGate(min_width=30, min_height=30, min_blur_variance=20.0)

    # Create a sharp, high-contrast synthetic image
    sharp_img = np.zeros((100, 80, 3), dtype=np.uint8)
    sharp_img[::4, ::4] = 255
    sharp_img[1::4, 1::4] = 128

    assessment = gate.evaluate(sharp_img)
    assert assessment.is_usable is True
    assert assessment.reason == "USABLE"
    assert 0.6 <= assessment.score <= 1.0


def test_quality_gate_blurry_crop():
    """Verify quality gate rejects a severely blurred crop."""
    gate = CropQualityGate(min_width=30, min_height=30, min_blur_variance=50.0)

    # Uniform or blurry image (zero Laplacian variance)
    blurry_img = np.full((100, 80, 3), 128, dtype=np.uint8)

    assessment = gate.evaluate(blurry_img)
    assert assessment.is_usable is False
    assert assessment.reason in {"BLURRY", "LOW_CONTRAST"}


def test_quality_gate_small_crop():
    """Verify quality gate rejects a tiny crop below resolution threshold."""
    gate = CropQualityGate(min_width=30, min_height=30)
    tiny_img = np.ones((10, 15, 3), dtype=np.uint8)

    assessment = gate.evaluate(tiny_img)
    assert assessment.is_usable is False
    assert assessment.reason == "TOO_SMALL"


def test_quality_gate_empty_crop():
    """Verify quality gate handles None and empty arrays safely."""
    gate = CropQualityGate()
    assert gate.evaluate(None).is_usable is False
    assert gate.evaluate(np.empty((0, 0, 3), dtype=np.uint8)).is_usable is False


def test_person_trigger_successful():
    """Verify sharp person crop triggers Face/Re-ID and generates embedding."""
    router = SpecialistTriggerRouter()

    # Create a mock frame and bounding box
    frame = np.random.randint(50, 200, (480, 640, 3), dtype=np.uint8)
    # Add high-frequency facial texture in the person region
    frame[100:260, 150:230] = np.random.randint(0, 255, (160, 80, 3), dtype=np.uint8)

    result = router.route_person(frame, bbox=(150, 100, 230, 260), track_id="P001")

    assert isinstance(result, PersonSpecialistResult)
    assert result.track_id == "P001"
    assert result.status == "TRIGGERED"
    assert result.embedding is not None
    assert len(result.embedding) == 128
    # Verify mandatory probabilistic label
    assert result.association_label == "Possible same-person association"
    assert "confirmed identity" not in result.association_label.lower()


def test_person_trigger_poor_quality_fallback():
    """Verify degraded person crop safely falls back to FACE_NOT_USABLE."""
    router = SpecialistTriggerRouter()

    # Completely flat image (low contrast, no facial features)
    frame = np.full((480, 640, 3), 100, dtype=np.uint8)

    result = router.route_person(frame, bbox=(150, 100, 230, 260), track_id="P002")

    assert isinstance(result, PersonSpecialistResult)
    assert result.track_id == "P002"
    assert result.status == "FACE_NOT_USABLE"
    assert result.embedding is None


def test_vehicle_trigger_anpr_flow():
    """Verify vehicle crop routes to ANPR reader and returns valid result."""
    router = SpecialistTriggerRouter()

    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    # Vehicle box with contrast in lower region for plate candidate
    frame[200:360, 200:400] = 120
    # Simulate high contrast license plate characters
    frame[310:340, 260:340] = np.random.randint(0, 255, (30, 80, 3), dtype=np.uint8)

    result = router.route_vehicle(frame, bbox=(200, 200, 400, 360), track_id="V001")

    assert isinstance(result, VehicleSpecialistResult)
    assert result.track_id == "V001"
    assert result.status in {"ANPR_CONFIRMED", "ANPR_UNCERTAIN"}
    assert 0.0 <= result.confidence <= 1.0


def test_vehicle_trigger_poor_quality_fallback():
    """Verify tiny or featureless vehicle crop falls back to ANPR_UNCERTAIN."""
    router = SpecialistTriggerRouter()

    frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Degenerate tiny vehicle crop
    result = router.route_vehicle(frame, bbox=(10, 10, 25, 25), track_id="V002")

    assert isinstance(result, VehicleSpecialistResult)
    assert result.track_id == "V002"
    assert result.status == "ANPR_UNCERTAIN"


def test_specialist_router_process_track_dispatch():
    """Verify dispatcher processes TrackObject by object_type."""
    router = SpecialistTriggerRouter()
    frame = np.random.randint(0, 255, (400, 400, 3), dtype=np.uint8)

    person_track = TrackObject(
        track_id="P001",
        object_type="person",
        bbox=(50, 50, 150, 250),
        confidence=0.92,
        camera_id="CAM-01",
        timestamp="2026-09-08T19:00:00Z"
    )

    car_track = TrackObject(
        track_id="V001",
        object_type="car",
        bbox=(100, 100, 300, 280),
        confidence=0.88,
        camera_id="CAM-01",
        timestamp="2026-09-08T19:00:00Z"
    )

    unknown_track = TrackObject(
        track_id="O001",
        object_type="chair",
        bbox=(10, 10, 50, 50),
        confidence=0.70,
        camera_id="CAM-01",
        timestamp="2026-09-08T19:00:00Z"
    )

    res_person = router.process_track(frame, person_track)
    res_car = router.process_track(frame, car_track)
    res_unknown = router.process_track(frame, unknown_track)

    assert isinstance(res_person, PersonSpecialistResult)
    assert isinstance(res_car, VehicleSpecialistResult)
    assert res_unknown is None


def test_specialist_router_safe_crop_boundary_handling():
    """Verify safe_crop handles out-of-bounds coordinates without crashing."""
    frame = np.ones((100, 100, 3), dtype=np.uint8)

    # Partially out of bounds
    crop = SpecialistTriggerRouter.safe_crop(frame, (-20, -10, 50, 60))
    assert crop is not None
    assert crop.shape == (60, 50, 3)

    # Completely out of bounds
    crop_oob = SpecialistTriggerRouter.safe_crop(frame, (200, 200, 300, 300))
    assert crop_oob is None

    # Inverted coordinates
    crop_inv = SpecialistTriggerRouter.safe_crop(frame, (50, 50, 30, 30))
    assert crop_inv is None


def test_face_verifier_cosine_similarity():
    """Verify FaceVerifier compares embeddings and adheres to non-identity claim."""
    verifier = FaceVerifier(embedding_dim=128)

    emb1 = np.ones(128, dtype=np.float32) / np.sqrt(128)
    emb2 = emb1.copy()

    is_assoc, score, label = verifier.compare_embeddings(emb1, emb2, similarity_threshold=0.8)
    assert is_assoc is True
    assert score >= 0.99
    assert label == "Possible same-person association"
    assert "confirmed identity" not in label.lower()
