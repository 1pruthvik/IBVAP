"""Unit tests for ByteTrack-based Multi-Object Tracker."""
from pathlib import Path
import cv2
import numpy as np
import pytest

from apps.inference.detector.schemas import DetectionResult
from apps.inference.tracker import ByteTrackTracker, ByteTracker, TrackObject


def test_tracker_initialization():
    """Verify tracker can be created with default and customized parameters."""
    tracker = ByteTrackTracker()
    assert tracker is not None
    assert (tracker.tracker is not None or tracker.fallback_tracker is not None)

    # Verify alias works
    alias_tracker = ByteTracker(track_high_thresh=0.3, track_buffer=45)
    assert alias_tracker is not None
    assert alias_tracker.args.track_high_thresh == 0.3
    assert alias_tracker.args.track_buffer == 45


def test_tracker_update_with_detections():
    """Verify single frame detection processing conforms to TrackObject contract."""
    tracker = ByteTrackTracker()

    detections = [
        DetectionResult(
            class_name="person",
            confidence=0.92,
            bbox=(100, 120, 220, 350)
        )
    ]
    camera_id = "CAM-EAST-01"
    timestamp = "2026-09-08T18:30:00Z"

    track_objects = tracker.update(detections, camera_id=camera_id, timestamp=timestamp)

    # 1. TrackObject objects are returned
    assert isinstance(track_objects, list)
    assert len(track_objects) == 1
    track = track_objects[0]
    assert isinstance(track, TrackObject)

    # 2. track_id exists and follows prefix format
    assert isinstance(track.track_id, str)
    assert len(track.track_id) > 0
    assert track.track_id.startswith("P")

    # 3. object_type preserved
    assert track.object_type == "person"

    # 4. bbox is valid with 4 integer coordinates
    assert isinstance(track.bbox, tuple)
    assert len(track.bbox) == 4
    for coord in track.bbox:
        assert isinstance(coord, int)
    x1, y1, x2, y2 = track.bbox
    assert x1 < x2
    assert y1 < y2

    # 5. confidence is between 0 and 1
    assert 0.0 <= track.confidence <= 1.0

    # 6. camera_id and timestamp preserved
    assert track.camera_id == camera_id
    assert track.timestamp == timestamp


def test_tracker_persistent_track_ids_across_frames():
    """Verify ByteTrack associates detections across consecutive frames with persistent IDs."""
    tracker = ByteTrackTracker()

    # Frame 1: Person at initial position
    frame1_detections = [
        DetectionResult(
            class_name="person",
            confidence=0.95,
            bbox=(100, 100, 200, 300)
        )
    ]
    tracks_f1 = tracker.update(frame1_detections, camera_id="CAM-01")
    assert len(tracks_f1) == 1
    track_id_f1 = tracks_f1[0].track_id

    # Frame 2: Same person moved slightly (high IoU overlap)
    frame2_detections = [
        DetectionResult(
            class_name="person",
            confidence=0.93,
            bbox=(105, 102, 206, 303)
        )
    ]
    tracks_f2 = tracker.update(frame2_detections, camera_id="CAM-01")
    assert len(tracks_f2) == 1
    track_id_f2 = tracks_f2[0].track_id

    # Persistent track ID check
    assert track_id_f1 == track_id_f2, f"Track ID changed across frames: {track_id_f1} -> {track_id_f2}"


def test_tracker_empty_detections_handling():
    """Verify empty detections do not crash and return empty list."""
    tracker = ByteTrackTracker()

    # Empty frame initially
    tracks = tracker.update([], camera_id="CAM-01", timestamp="2026-09-08T18:31:00Z")
    assert isinstance(tracks, list)
    assert len(tracks) == 0

    # After active detections, an empty frame should also not crash
    det = [DetectionResult(class_name="person", confidence=0.9, bbox=(50, 50, 150, 250))]
    tracker.update(det, camera_id="CAM-01")
    tracks_after_empty = tracker.update([], camera_id="CAM-01")
    assert isinstance(tracks_after_empty, list)


def test_tracker_multi_class_prefix_formatting():
    """Verify class-specific prefixes (P for persons, V for vehicles)."""
    tracker = ByteTrackTracker()

    detections = [
        DetectionResult(class_name="person", confidence=0.88, bbox=(10, 10, 100, 200)),
        DetectionResult(class_name="car", confidence=0.85, bbox=(250, 200, 450, 400)),
    ]

    tracks = tracker.update(detections, camera_id="CAM-01")
    assert len(tracks) == 2

    types = {t.object_type: t for t in tracks}
    assert "person" in types
    assert "car" in types

    assert types["person"].track_id.startswith("P")
    assert types["car"].track_id.startswith("V")


def test_tracker_integration_with_detector():
    """End-to-end integration test connecting ObjectDetector output to ByteTrackTracker."""
    model_path = Path("yolo11n.pt")
    image_path = Path(r"C:\Users\Shravani\Desktop\test.jpg")

    if not model_path.exists() or not image_path.exists():
        pytest.skip("Integration assets yolo11n.pt or test.jpg not available")

    from apps.inference.detector.detector import ObjectDetector

    frame = cv2.imread(str(image_path))
    assert frame is not None

    detector = ObjectDetector(model_path=str(model_path), conf_threshold=0.5, device=0)
    detector.load_model()
    detections = detector.detect(frame)
    assert len(detections) > 0

    tracker = ByteTrackTracker()
    tracks = tracker.update(detections, camera_id="CAM-01", timestamp="2026-09-08T18:35:00Z")

    assert len(tracks) > 0
    for track in tracks:
        assert isinstance(track, TrackObject)
        assert 0.0 <= track.confidence <= 1.0
        assert len(track.bbox) == 4
        assert track.camera_id == "CAM-01"
