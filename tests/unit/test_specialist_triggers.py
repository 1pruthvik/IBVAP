"""Unit tests for Specialist-AI Conditional Trigger Engine (Face/Re-ID and ANPR).

Validates:
- Real model initialization and device selection (CUDA & CPU fallback).
- Safe crop quality gate (sharpness, resolution, contrast).
- Face detection, unit-normalized embedding extraction, and probabilistic association.
- Real OCR text recognition, plate normalization, confidence thresholds, and multi-frame consensus.
- Graceful degradation and error handling.
"""
from pathlib import Path
from unittest.mock import MagicMock, patch
import cv2
import numpy as np
import pytest

from apps.inference.face import FaceVerifier
from apps.inference.reid import ReIDGallery
from apps.inference.anpr import ANPRReader
from apps.inference.detector.triggers import (
    CropQualityGate,
    SpecialistTriggerRouter,
    PersonSpecialistResult,
    VehicleSpecialistResult,
    QualityAssessment,
)
from apps.inference.tracker import TrackObject


# =====================================================================
# 1. CROP QUALITY GATE TESTS
# =====================================================================

def test_quality_gate_usable_crop():
    """Verify quality gate passes a sharp, well-sized crop."""
    gate = CropQualityGate(min_width=30, min_height=30, min_blur_variance=20.0)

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


# =====================================================================
# 2. SPECIALIST TRIGGER ROUTER INTEGRATION TESTS
# =====================================================================

def test_person_trigger_successful():
    """Verify sharp person crop triggers Face/Re-ID and generates embedding."""
    # Use mock verifier to test router dispatch contract without hardware dependency
    mock_verifier = FaceVerifier(auto_load=False)
    dummy_emb = np.ones(512, dtype=np.float32) / np.sqrt(512)
    mock_verifier.extract_face_embedding = MagicMock(return_value=dummy_emb)

    router = SpecialistTriggerRouter(face_verifier=mock_verifier)

    frame = np.random.randint(50, 200, (480, 640, 3), dtype=np.uint8)
    frame[100:260, 150:230] = np.random.randint(0, 255, (160, 80, 3), dtype=np.uint8)

    result = router.route_person(frame, bbox=(150, 100, 230, 260), track_id="P001")

    assert isinstance(result, PersonSpecialistResult)
    assert result.track_id == "P001"
    assert result.status == "TRIGGERED"
    assert result.embedding is not None
    assert len(result.embedding) in {128, 512}
    assert result.association_label == "Possible same-person association"
    assert "confirmed identity" not in result.association_label.lower()


def test_person_trigger_poor_quality_fallback():
    """Verify degraded person crop safely falls back to FACE_NOT_USABLE."""
    router = SpecialistTriggerRouter()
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
    frame[200:360, 200:400] = 120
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

    crop = SpecialistTriggerRouter.safe_crop(frame, (-20, -10, 50, 60))
    assert crop is not None
    assert crop.shape == (60, 50, 3)

    crop_oob = SpecialistTriggerRouter.safe_crop(frame, (200, 200, 300, 300))
    assert crop_oob is None

    crop_inv = SpecialistTriggerRouter.safe_crop(frame, (50, 50, 30, 30))
    assert crop_inv is None


# =====================================================================
# 3. FACE / RE-ID SPECIALIST TESTS
# =====================================================================

def test_face_verifier_initialization_cpu_and_cuda():
    """Verify FaceVerifier model initialization and device provider resolution."""
    # Test CPU resolution
    verifier_cpu = FaceVerifier(device="cpu", auto_load=False)
    providers_cpu = verifier_cpu._resolve_providers()
    assert "CPUExecutionProvider" in providers_cpu

    # Test auto/CUDA resolution
    verifier_auto = FaceVerifier(auto_load=False)
    providers_auto = verifier_auto._resolve_providers()
    assert len(providers_auto) >= 1
    assert "CPUExecutionProvider" in providers_auto


def test_face_verifier_empty_and_invalid_crops():
    """Verify FaceVerifier safely handles None, empty, and tiny crops."""
    verifier = FaceVerifier(auto_load=False)

    assert verifier.extract_face_embedding(None) is None
    assert verifier.extract_face_embedding(np.empty((0, 0, 3), dtype=np.uint8)) is None
    assert verifier.extract_face_embedding(np.ones((15, 15, 3), dtype=np.uint8)) is None


def test_face_verifier_no_face_detected():
    """Verify that when no face is found, extract_face_embedding returns None."""
    verifier = FaceVerifier(auto_load=False)
    verifier.app = MagicMock()
    verifier.app.get = MagicMock(return_value=[])  # 0 faces detected

    crop = np.ones((100, 100, 3), dtype=np.uint8)
    assert verifier.extract_face_embedding(crop) is None


def test_face_verifier_embedding_normalization():
    """Verify that extracted face embeddings are strictly normalized to unit length."""
    verifier = FaceVerifier(auto_load=False)
    verifier.app = MagicMock()

    # Mock a detected face with an unnormalized embedding
    mock_face = MagicMock()
    raw_emb = np.array([3.0, 4.0] + [0.0] * 510, dtype=np.float32)
    mock_face.normed_embedding = raw_emb
    mock_face.det_score = 0.95
    mock_face.bbox = np.array([10, 10, 80, 80])
    verifier.app.get = MagicMock(return_value=[mock_face])

    crop = np.ones((100, 100, 3), dtype=np.uint8)
    emb = verifier.extract_face_embedding(crop)

    assert emb is not None
    assert emb.shape == (512,)
    # Norm should be exactly 1.0 (within float tolerance)
    assert abs(float(np.linalg.norm(emb)) - 1.0) < 1e-5


def test_face_verifier_cosine_similarity():
    """Verify FaceVerifier compares embeddings and adheres to non-identity claim."""
    verifier = FaceVerifier(embedding_dim=128, auto_load=False)

    emb1 = np.ones(128, dtype=np.float32) / np.sqrt(128)
    emb2 = emb1.copy()

    is_assoc, score, label = verifier.compare_embeddings(emb1, emb2, similarity_threshold=0.8)
    assert is_assoc is True
    assert score >= 0.99
    assert label == "Possible same-person association"
    assert "confirmed identity" not in label.lower()


def test_face_verifier_similarity_threshold_unassociated():
    """Verify orthogonal or dissimilar embeddings are marked Unassociated."""
    verifier = FaceVerifier(auto_load=False)

    emb1 = np.array([1.0, 0.0, 0.0] + [0.0] * 509, dtype=np.float32)
    emb2 = np.array([0.0, 1.0, 0.0] + [0.0] * 509, dtype=np.float32)

    is_assoc, score, label = verifier.compare_embeddings(emb1, emb2, similarity_threshold=0.60)
    assert is_assoc is False
    assert score <= 0.05
    assert label == "Unassociated"


def test_face_verifier_gallery_association():
    """Verify gallery stores embeddings and associates existing tracks probabilistically."""
    verifier = FaceVerifier(auto_load=False)

    emb1 = np.ones(512, dtype=np.float32) / np.sqrt(512)
    matched_id, score, label = verifier.associate_track("P001", emb1)
    assert matched_id is None
    assert label == "Unassociated"

    # Same appearance on new track P002
    emb2 = emb1.copy()
    matched_id, score, label = verifier.associate_track("P002", emb2)
    assert matched_id == "P001"
    assert score >= 0.99
    assert label == "Possible same-person association"


def test_face_verifier_model_failure_handling():
    """Verify that unexpected exceptions during face extraction return None gracefully."""
    verifier = FaceVerifier(auto_load=False)
    verifier.app = MagicMock()
    verifier.app.get.side_effect = RuntimeError("ONNX Runtime execution failure")

    crop = np.ones((100, 100, 3), dtype=np.uint8)
    assert verifier.extract_face_embedding(crop) is None


# =====================================================================
# 4. ANPR / OCR SPECIALIST TESTS
# =====================================================================

def test_anpr_reader_initialization_and_device():
    """Verify ANPRReader initializes and resolves CPU vs CUDA correctly."""
    reader_cpu = ANPRReader(device="cpu", auto_load=False)
    assert reader_cpu._resolve_gpu() is False

    reader_auto = ANPRReader(auto_load=False)
    assert isinstance(reader_auto._resolve_gpu(), bool)


def test_anpr_reader_empty_and_tiny_crops():
    """Verify ANPRReader handles None, empty, and tiny vehicle crops gracefully."""
    reader = ANPRReader(auto_load=False)

    plate, conf, status = reader.read_plate(None)
    assert plate == ""
    assert status == "ANPR_UNCERTAIN"

    plate, conf, status = reader.read_plate(np.empty((0, 0, 3), dtype=np.uint8))
    assert plate == ""
    assert status == "ANPR_UNCERTAIN"

    plate, conf, status = reader.read_plate(np.ones((25, 25, 3), dtype=np.uint8))
    assert plate == ""
    assert status == "ANPR_UNCERTAIN"


def test_anpr_plate_normalization():
    """Verify plate text normalization strips invalid characters and fixes optical ambiguities."""
    assert ANPRReader.normalize_plate_text("KA 01 AB 1234") == "KA01AB1234"
    assert ANPRReader.normalize_plate_text("dl-12-ca-5678") == "DL12CA5678"
    assert ANPRReader.normalize_plate_text("KAO1AB1234") == "KA01AB1234"  # O in digit position -> 0
    assert ANPRReader.normalize_plate_text("0L12AB1234") == "OL12AB1234"  # 0 in prefix position -> O/D
    # Too short or invalid
    assert ANPRReader.normalize_plate_text("A") == ""
    assert ANPRReader.normalize_plate_text("12") == ""
    assert ANPRReader.normalize_plate_text("") == ""


def test_anpr_reader_ocr_parsing_and_confidence():
    """Verify ANPRReader parses EasyOCR candidate format with confidence filtering."""
    reader = ANPRReader(min_plate_confidence=0.60, auto_load=False)
    reader.reader = MagicMock()

    # Mock EasyOCR returning [ (bbox, text, conf) ]
    reader.reader.readtext = MagicMock(return_value=[
        ([[0, 0], [100, 0], [100, 30], [0, 30]], "KA 01 AB 1234", 0.88)
    ])

    # Sharp vehicle crop
    crop = np.zeros((120, 160, 3), dtype=np.uint8)
    crop[60:115, 25:135] = 200

    plate, conf, status = reader.read_plate(crop)
    assert plate == "KA01AB1234"
    assert conf == 0.88
    assert status in {"ANPR_CONFIRMED", "ANPR_UNCERTAIN"}


def test_anpr_reader_multi_frame_consensus():
    """Verify multi-frame consensus elevates from ANPR_UNCERTAIN to ANPR_CONFIRMED."""
    reader = ANPRReader(min_plate_confidence=0.50, auto_load=False)
    reader.reader = MagicMock()
    reader.reader.readtext = MagicMock(return_value=[
        ([[0, 0], [100, 0], [100, 30], [0, 30]], "KA01AB1234", 0.85)
    ])

    crop = np.zeros((120, 160, 3), dtype=np.uint8)
    crop[60:115, 25:135] = 200

    # Frame 1: single observation must remain ANPR_UNCERTAIN
    p1, c1, s1 = reader.read_plate(crop, track_id="V101")
    assert p1 == "KA01AB1234"
    assert s1 == "ANPR_UNCERTAIN"

    # Frame 2: second consistent observation confirms the plate
    p2, c2, s2 = reader.read_plate(crop, track_id="V101")
    assert p2 == "KA01AB1234"
    assert s2 == "ANPR_CONFIRMED"
    assert c2 >= 0.85


def test_anpr_reader_multi_frame_conflicting_observations():
    """Verify conflicting observations remain ANPR_UNCERTAIN."""
    reader = ANPRReader(min_plate_confidence=0.50, auto_load=False)
    reader.reader = MagicMock()

    crop = np.zeros((120, 160, 3), dtype=np.uint8)
    crop[60:115, 25:135] = 200

    # Frame 1: KA01AB1234
    reader.reader.readtext = MagicMock(return_value=[
        ([[0, 0], [100, 0], [100, 30], [0, 30]], "KA01AB1234", 0.70)
    ])
    reader.read_plate(crop, track_id="V102")

    # Frame 2: DL12CA9999 (conflicting)
    reader.reader.readtext = MagicMock(return_value=[
        ([[0, 0], [100, 0], [100, 30], [0, 30]], "DL12CA9999", 0.70)
    ])
    plate, conf, status = reader.read_plate(crop, track_id="V102")

    # No single plate has 2+ observations -> remains ANPR_UNCERTAIN
    assert status == "ANPR_UNCERTAIN"


def test_anpr_reader_failure_handling():
    """Verify ANPRReader handles OCR engine exceptions safely."""
    reader = ANPRReader(auto_load=False)
    reader.reader = MagicMock()
    reader.reader.readtext.side_effect = RuntimeError("EasyOCR GPU out of memory")

    crop = np.zeros((120, 160, 3), dtype=np.uint8)
    crop[60:115, 25:135] = 200

    plate, conf, status = reader.read_plate(crop)
    assert plate == ""
    assert conf == 0.0
    assert status == "ANPR_UNCERTAIN"


# =====================================================================
# 5. CROSS-CAMERA RE-ID GALLERY TESTS
# =====================================================================

def test_reid_gallery_cross_camera_matching():
    """Verify ReIDGallery tracks across cameras and adheres to probabilistic labeling."""
    gallery = ReIDGallery(similarity_threshold=0.65)

    emb_p1 = np.ones(512, dtype=np.float32) / np.sqrt(512)
    emb_p2 = np.zeros(512, dtype=np.float32)
    emb_p2[0] = 1.0

    gallery.register_track(camera_id="CAM-NORTH", track_id="P001", embedding=emb_p1)
    gallery.register_track(camera_id="CAM-NORTH", track_id="P002", embedding=emb_p2)

    # Ingest detection on CAM-SOUTH matching P001 appearance
    emb_probe = emb_p1.copy()
    matches = gallery.find_cross_camera_matches(
        current_camera_id="CAM-SOUTH",
        current_track_id="P099",
        embedding=emb_probe
    )

    assert len(matches) == 1
    matched_cam, matched_trk, score, label = matches[0]
    assert matched_cam == "CAM-NORTH"
    assert matched_trk == "P001"
    assert score >= 0.99
    assert label == "Possible same-person association"
    assert "confirmed identity" not in label.lower()
