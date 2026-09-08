"""Unit tests for YOLO-based ObjectDetector."""
from pathlib import Path
import cv2
import numpy as np
import pytest

from apps.inference.detector.detector import ObjectDetector
from apps.inference.detector.schemas import DetectionResult


def test_object_detector_initialization_and_contracts():
    detector = ObjectDetector(model_path="yolo11n.pt", conf_threshold=0.5)
    assert detector.conf_threshold == 0.5
    assert detector.model_path == "yolo11n.pt"

    # Test detection contract on synthetic frame
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    detections = detector.detect(dummy_frame)
    assert isinstance(detections, list)


def test_object_detector_inference():
    model_path = "yolo11n.pt"
    image_path = r"C:\Users\Shravani\Desktop\test.jpg"

    if not Path(model_path).exists() or not Path(image_path).exists():
        pytest.skip(f"Model or test image not found locally ({model_path}, {image_path})")

    # 1. Load the image with OpenCV
    frame = cv2.imread(image_path)
    assert frame is not None, f"Failed to load image from {image_path}"
    assert isinstance(frame, np.ndarray), "Image frame must be a numpy ndarray"

    # 2. Create ObjectDetector with specified parameters
    detector = ObjectDetector(model_path=model_path, conf_threshold=0.5, device="cpu")

    # 3. Call load_model()
    detector.load_model()
    assert detector.model is not None, "Failed to load model in ObjectDetector"

    # 4. Call detect(frame)
    detections = detector.detect(frame)

    # 5. Verify detections are returned
    assert isinstance(detections, list), "detect() must return a list"
    assert len(detections) > 0, "Expected at least one detection returned"

    # 6. Verify at least one detection is 'person'
    person_detections = [d for d in detections if d.class_name == "person"]
    assert len(person_detections) > 0, (
        f"Expected at least one detection with class_name == 'person'. "
        f"Detections found: {[d.class_name for d in detections]}"
    )

    # 7-9. Verify structure
    for detection in detections:
        assert isinstance(detection, DetectionResult)
        assert 0.0 <= detection.confidence <= 1.0
        assert isinstance(detection.bbox, tuple)
        assert len(detection.bbox) == 4
        for coord in detection.bbox:
            assert isinstance(coord, int)
        x1, y1, x2, y2 = detection.bbox
        assert x1 < x2
        assert y1 < y2
