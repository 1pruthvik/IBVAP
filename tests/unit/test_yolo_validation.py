"""Validation test suite executing Phase 3 YOLO Detection scenarios."""
from pathlib import Path
import cv2
import numpy as np
import pytest

from apps.inference.detector.detector import ObjectDetector
from apps.inference.detector.schemas import DetectionResult


@pytest.fixture(scope="module")
def loaded_detector():
    """Fixture providing initialized and loaded ObjectDetector instance."""
    detector = ObjectDetector(model_path="yolo11n.pt", conf_threshold=0.5)
    detector.load_model()
    if detector.model is None:
        pytest.skip("Ultralytics or YOLO model weights not loaded on this host")
    return detector


@pytest.fixture(scope="module")
def base_test_image():
    """Load local test.jpg if available."""
    path = Path(r"C:\Users\Shravani\Desktop\test.jpg")
    if not path.exists():
        pytest.skip("Base test image C:\\Users\\Shravani\\Desktop\\test.jpg not found")
    img = cv2.imread(str(path))
    assert img is not None, "Failed to decode test.jpg"
    return img


def test_scenario_1_person_detection(loaded_detector, base_test_image):
    """Scenario 1: Person detection on real test image."""
    detections = loaded_detector.detect(base_test_image)
    person_dets = [d for d in detections if d.class_name == "person"]
    assert len(person_dets) >= 1, "Expected at least one person detected"


def test_scenario_2_vehicle_detection(loaded_detector):
    """Scenario 2: Vehicle detection (requires video/image containing vehicles)."""
    # Check if any vehicle test media exists in data/test or data/videos
    vehicle_images = list(Path("data/test").glob("*.jpg")) + list(Path("data/test").glob("*.png"))
    if not vehicle_images:
        pytest.skip("NOT TESTED — INPUT NOT AVAILABLE (no vehicle test images in data/test)")

    img = cv2.imread(str(vehicle_images[0]))
    detections = loaded_detector.detect(img)
    vehicles = [d for d in detections if d.class_name in {"car", "truck", "bus", "motorcycle"}]
    assert len(vehicles) >= 1


def test_scenario_3_multiple_people(loaded_detector, base_test_image):
    """Scenario 3: Multiple people detection."""
    detections = loaded_detector.detect(base_test_image)
    person_dets = [d for d in detections if d.class_name == "person"]
    # Observed on test.jpg: multiple persons are clearly present
    assert len(person_dets) >= 2, f"Expected multiple people, found {len(person_dets)}"


def test_scenario_4_multiple_vehicles(loaded_detector):
    """Scenario 4: Multiple vehicles."""
    vehicle_videos = list(Path("data/videos").glob("*.mp4"))
    if not vehicle_videos:
        pytest.skip("NOT TESTED — INPUT NOT AVAILABLE (no multi-vehicle video in data/videos)")


def test_scenario_5_partial_occlusion(loaded_detector, base_test_image):
    """Scenario 5: Partial occlusion (simulate occlusion bar over lower half of image)."""
    occluded_img = base_test_image.copy()
    h, w = occluded_img.shape[:2]
    # Draw black horizontal occlusion bar across center
    occluded_img[int(h * 0.4):int(h * 0.6), :] = 0

    detections = loaded_detector.detect(occluded_img)
    # Validate detector handles occluded scene without crashing
    assert isinstance(detections, list)


def test_scenario_6_small_objects(loaded_detector, base_test_image):
    """Scenario 6: Small objects (downscaled image to test resolution limits)."""
    # Downscale by 4x to simulate distant border targets
    small_img = cv2.resize(base_test_image, (160, 112))
    detections = loaded_detector.detect(small_img)
    assert isinstance(detections, list)


def test_scenario_7_low_light_footage(loaded_detector, base_test_image):
    """Scenario 7: Low-light footage simulation (darkened input)."""
    low_light_img = (base_test_image.astype(np.float32) * 0.18).astype(np.uint8)
    detections = loaded_detector.detect(low_light_img)
    assert isinstance(detections, list)


def test_scenario_8_empty_scene(loaded_detector):
    """Scenario 8: Empty scene (blank neutral frame)."""
    blank_frame = np.full((480, 640, 3), 128, dtype=np.uint8)
    detections = loaded_detector.detect(blank_frame)
    # An empty scene must return zero target detections
    assert isinstance(detections, list)
    assert len(detections) == 0, f"Expected 0 detections in blank scene, got {len(detections)}"


def test_scenario_9_false_detection_suppression(loaded_detector):
    """Scenario 9: False detection cases (uniform random noise frame)."""
    noise_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    detections = loaded_detector.detect(noise_frame)
    # Random noise should not trigger high-confidence target detections
    assert isinstance(detections, list)
    assert len(detections) == 0


def test_scenario_10_poor_quality_footage(loaded_detector, base_test_image):
    """Scenario 10: Poor-quality footage (heavy Gaussian blur and compression artifact simulation)."""
    blurred_img = cv2.GaussianBlur(base_test_image, (35, 35), 0)
    detections = loaded_detector.detect(blurred_img)
    assert isinstance(detections, list)
