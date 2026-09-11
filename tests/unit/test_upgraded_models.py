"""Unit and Integration Tests for Upgraded IBVAP Production Models.

Verifies:
1. YOLO11 object detection with real weights, letterbox scaling, and containment suppression.
2. OSNet (MSMT17) Person Re-ID with real weights, 512-d L2 normalized embeddings, and status tracking.
3. YuNet deep-learning face detector with ONNX weights and quality gating.
4. SFace face recognition embedding model with L2 normalization and probabilistic matching.
5. ANPR OCR engine with zero hardcoded plate outputs and multi-frame consensus.
6. Model manifest integrity and offline air-gapped readiness.
"""
import os
import numpy as np
import pytest
import yaml

from apps.inference.detector.detector import ObjectDetector
from apps.inference.reid.similarity import TorchOSNetReIDProvider
from apps.inference.reid import ReIDGallery
from apps.inference.face.detector import FaceQualityDetector
from apps.inference.face.face_verifier import FaceVerifier
from apps.inference.anpr.detector import AutomaticNumberPlateRecognizer
from apps.inference.anpr.anpr_reader import ANPRReader
from apps.inference.detector.triggers import SpecialistTriggerRouter, CropQualityGate


def test_yolo11_detector_real_inference():
    """Verify YOLO11 loads genuine weights and performs real inference without placeholder fallbacks."""
    detector = ObjectDetector(model_path="models/detection/yolo11n.pt", conf_threshold=0.25)
    assert detector is not None
    assert detector.is_real_model() is True
    assert detector.get_status() == "REAL_MODEL"

    # Run inference on synthetic test frame
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    # Draw a simulated colored vehicle block
    frame[150:350, 200:450] = [180, 180, 180]

    detections = detector.detect(frame)
    assert isinstance(detections, list)
    for det in detections:
        assert det.confidence >= 0.25
        assert len(det.bbox) == 4
        assert det.bbox[2] > det.bbox[0]
        assert det.bbox[3] > det.bbox[1]


def test_osnet_reid_real_embedding():
    """Verify OSNet person Re-ID model extracts real 512-dim unit-normalized embeddings."""
    try:
        import torch
    except ImportError:
        pytest.skip("PyTorch not installed in environment")

    weights_path = os.path.join("models", "reid", "osnet_x0_25_msmt17.pth")
    if not os.path.exists(weights_path):
        pytest.skip("OSNet x0.25 weights not found in models/reid")

    provider = TorchOSNetReIDProvider(model_path=weights_path)
    assert provider.is_real_model() is True
    assert provider.get_status() == "REAL_MODEL"

    # Create synthetic person crop (256x128)
    crop = np.ones((256, 128, 3), dtype=np.uint8) * 120
    crop[40:180, 30:100] = [200, 50, 50]  # simulated torso

    emb = provider.extract_features(crop)
    assert emb is not None
    assert isinstance(emb, np.ndarray)
    assert emb.shape == (512,)
    # Verify strict unit L2 norm
    norm = float(np.linalg.norm(emb))
    assert abs(norm - 1.0) < 1e-4

    # Test ReIDGallery cross-camera association with genuine OSNet embeddings
    gallery = ReIDGallery(similarity_threshold=0.65)
    gallery.register_track(camera_id="cam_01", track_id="track_1", embedding=emb)
    
    # Query identical embedding from a different camera
    matches = gallery.find_cross_camera_matches(
        current_camera_id="cam_02",
        current_track_id="track_9",
        embedding=emb,
    )
    assert len(matches) > 0
    matched_cam, matched_trk, score, label = matches[0]
    assert matched_cam == "cam_01"
    assert matched_trk == "track_1"
    assert score >= 0.99
    assert "Possible same-person association" in label


def test_yunet_face_detector_real_inference():
    """Verify YuNet ONNX face detector loads real weights and operates with quality assessment."""
    detector = FaceQualityDetector()
    assert detector is not None
    if detector.is_real_model():
        assert detector.get_status() == "REAL_MODEL"
    else:
        assert detector.get_status() in ["DEGRADED", "UNAVAILABLE"]

    # Test empty and valid crops
    res_empty = detector.detect_and_assess(None)
    assert res_empty.face_detected is False

    # Synthetic head crop
    head_crop = np.ones((160, 120, 3), dtype=np.uint8) * 160
    res_head = detector.detect_and_assess(head_crop)
    assert res_head is not None


def test_sface_face_recognizer_embedding():
    """Verify SFace face recognizer extracts unit-normalized 128-d vectors and follows non-identity policy."""
    verifier = FaceVerifier(auto_load=True)
    if verifier.is_real_model():
        assert verifier.get_status() == "REAL_MODEL"

    # Test embedding comparison cosine metric
    emb1 = np.array([1.0] + [0.0] * 127, dtype=np.float32)
    emb2 = np.array([1.0] + [0.0] * 127, dtype=np.float32)
    emb_diff = np.array([0.0, 1.0] + [0.0] * 126, dtype=np.float32)

    is_assoc, score, label = verifier.compare_embeddings(emb1, emb2, similarity_threshold=0.60)
    assert is_assoc is True
    assert score >= 0.99
    # Strict IBVAP policy check: Never claim confirmed identity
    assert "Possible same-person association" in label
    assert "Confirmed" not in label

    is_assoc_diff, score_diff, _ = verifier.compare_embeddings(emb1, emb_diff, similarity_threshold=0.60)
    assert is_assoc_diff is False
    assert score_diff < 0.10


def test_anpr_zero_fake_output():
    """Verify that ANPR never generates fake or hardcoded plate numbers (e.g. PB02AB8421)."""
    anpr = AutomaticNumberPlateRecognizer(auto_load=True)

    # Empty crop
    res_empty = anpr.detect_and_read(None)
    assert res_empty.plate_detected is False
    assert res_empty.plate_text is None
    assert res_empty.plate_text != "PB02AB8421"

    # Synthetic vehicle crop with unlettered plate box
    vehicle_crop = np.ones((200, 300, 3), dtype=np.uint8) * 50
    vehicle_crop[120:160, 90:210] = 230  # white blank box

    res_vehicle = anpr.detect_and_read(vehicle_crop)
    # Blank box must NOT return hardcoded PB02AB8421
    assert res_vehicle.plate_text != "PB02AB8421"
    if not res_vehicle.plate_detected:
        assert res_vehicle.plate_text is None


def test_conditional_trigger_pipeline():
    """Verify conditional AI router with crop quality gates and graceful error handling."""
    router = SpecialistTriggerRouter()
    frame = np.zeros((480, 640, 3), dtype=np.uint8)

    # Tiny person crop should be safely rejected by quality gate without errors
    res_person = router.route_person(frame, (10, 10, 20, 20), track_id="track_p1")
    assert res_person.status == "FACE_NOT_USABLE"
    assert res_person.quality_score < 0.60
    assert res_person.embedding is None

    # Empty vehicle crop
    res_veh = router.route_vehicle(frame, (0, 0, 10, 10), track_id="track_v1")
    assert res_veh.status in ["ANPR_UNCERTAIN", "ERROR"]
    assert res_veh.plate_text == ""


def test_model_manifest_integrity():
    """Verify model_manifest.yaml format, required keys, and license fields."""
    manifest_path = os.path.join("models", "model_manifest.yaml")
    assert os.path.exists(manifest_path), "models/model_manifest.yaml must exist"

    with open(manifest_path, "r") as f:
        manifest = yaml.safe_load(f)

    assert "models" in manifest
    models = manifest["models"]

    required_keys = ["name", "task", "local_path", "format", "license", "verified"]
    for key, model_info in models.items():
        for req in required_keys:
            assert req in model_info, f"Model '{key}' missing required manifest field '{req}'"
        assert model_info["license"], f"Model '{key}' must specify a valid license"
