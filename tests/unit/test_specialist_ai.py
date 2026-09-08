"""Unit tests for Specialist AI models (Face Quality and ANPR License Plate OCR)."""
import numpy as np
import pytest

from apps.inference.face.detector import FaceQualityDetector
from apps.inference.face.schemas import FaceDetectionResult
from apps.inference.anpr.detector import AutomaticNumberPlateRecognizer
from apps.inference.anpr.schemas import PlateDetectionResult


def test_face_quality_detector_empty_frame():
    detector = FaceQualityDetector()
    res = detector.detect_and_assess(None)
    assert res.face_detected is False
    assert res.quality_score == 0.0


def test_face_quality_detector_small_crop():
    detector = FaceQualityDetector()
    small_crop = np.zeros((30, 20, 3), dtype=np.uint8)
    res = detector.detect_and_assess(small_crop)
    assert res.face_detected is False
    assert "too small" in res.explanation


def test_face_quality_detector_synthetic_face():
    detector = FaceQualityDetector()
    # Synthetic head crop
    head_crop = np.ones((120, 80, 3), dtype=np.uint8) * 150
    res = detector.detect_and_assess(head_crop)
    assert isinstance(res, FaceDetectionResult)


def test_anpr_detector_empty_crop():
    anpr = AutomaticNumberPlateRecognizer()
    res = anpr.detect_and_read(None)
    assert res.plate_detected is False


def test_anpr_detector_vehicle_contour():
    anpr = AutomaticNumberPlateRecognizer()
    # Create vehicle bumper crop with simulated plate rectangle (120x30 -> 4:1 aspect ratio)
    crop = np.ones((200, 300, 3), dtype=np.uint8) * 40
    # White rectangle plate
    crop[120:155, 90:210] = 240

    res = anpr.detect_and_read(crop)
    assert isinstance(res, PlateDetectionResult)
    if res.plate_detected:
        assert res.state_code is not None
        assert res.is_valid_format is True
