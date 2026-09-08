"""Unit tests for YOLO-based ObjectDetector."""
from pathlib import Path
import cv2
import numpy as np
import pytest

from apps.inference.detector.detector import ObjectDetector
from apps.inference.detector.schemas import DetectionResult


def test_object_detector_inference():
    model_path = "yolo11n.pt"
    image_path = r"C:\Users\Shravani\Desktop\test.jpg"

    assert Path(model_path).exists(), f"Model file not found at {model_path}"
    assert Path(image_path).exists(), f"Test image not found at {image_path}"

    # 1. Load the image with OpenCV
    frame = cv2.imread(image_path)
    assert frame is not None, f"Failed to load image from {image_path}"
    assert isinstance(frame, np.ndarray), "Image frame must be a numpy ndarray"

    # 2. Create ObjectDetector with specified parameters
    detector = ObjectDetector(model_path=model_path, conf_threshold=0.5, device=0)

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

    # 7. Verify every detection is a DetectionResult
    # 8. Verify confidence is between 0 and 1
    # 9. Verify bbox has four integer coordinates
    for detection in detections:
        assert isinstance(detection, DetectionResult), (
            f"Expected DetectionResult instance, got {type(detection)}"
        )
        assert 0.0 <= detection.confidence <= 1.0, (
            f"Confidence {detection.confidence} out of range [0.0, 1.0]"
        )
        assert isinstance(detection.bbox, tuple), (
            f"bbox must be a tuple, got {type(detection.bbox)}"
        )
        assert len(detection.bbox) == 4, (
            f"bbox must contain exactly 4 coordinates, got {len(detection.bbox)}"
        )
        for coord in detection.bbox:
            assert isinstance(coord, int), (
                f"bbox coordinate {coord} is not an int (type: {type(coord)})"
            )

        x1, y1, x2, y2 = detection.bbox
        assert x1 < x2, f"Invalid bbox coordinates: x1 ({x1}) >= x2 ({x2})"
        assert y1 < y2, f"Invalid bbox coordinates: y1 ({y1}) >= y2 ({y2})"
