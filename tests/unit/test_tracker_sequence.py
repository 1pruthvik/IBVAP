"""Sequence tracking test for ByteTrackTracker across multiple simulated video frames."""
import pytest
from apps.inference.detector.schemas import DetectionResult
from apps.inference.tracker import ByteTrackTracker, TrackObject


def test_tracker_five_frame_sequence():
    """Simulate a 5-frame sequence with 2 moving persons and 1 moving car."""
    tracker = ByteTrackTracker()
    camera_id = "CAM-01"

    # Define simulated bounding boxes across 5 consecutive frames
    # Objects move by small deltas so IoU remains high for ByteTrack association
    sequence_frames = [
        # Frame 1
        [
            DetectionResult(class_name="person", confidence=0.94, bbox=(100, 150, 160, 320)),
            DetectionResult(class_name="person", confidence=0.91, bbox=(300, 180, 360, 350)),
            DetectionResult(class_name="car", confidence=0.89, bbox=(500, 250, 700, 420)),
        ],
        # Frame 2
        [
            DetectionResult(class_name="person", confidence=0.95, bbox=(104, 152, 164, 322)),
            DetectionResult(class_name="person", confidence=0.92, bbox=(303, 182, 363, 352)),
            DetectionResult(class_name="car", confidence=0.90, bbox=(508, 251, 708, 421)),
        ],
        # Frame 3
        [
            DetectionResult(class_name="person", confidence=0.93, bbox=(108, 155, 168, 325)),
            DetectionResult(class_name="person", confidence=0.90, bbox=(306, 185, 366, 355)),
            DetectionResult(class_name="car", confidence=0.91, bbox=(516, 253, 716, 423)),
        ],
        # Frame 4
        [
            DetectionResult(class_name="person", confidence=0.96, bbox=(112, 158, 172, 328)),
            DetectionResult(class_name="person", confidence=0.93, bbox=(309, 188, 369, 358)),
            DetectionResult(class_name="car", confidence=0.88, bbox=(524, 254, 724, 424)),
        ],
        # Frame 5
        [
            DetectionResult(class_name="person", confidence=0.94, bbox=(116, 160, 176, 330)),
            DetectionResult(class_name="person", confidence=0.91, bbox=(312, 190, 372, 360)),
            DetectionResult(class_name="car", confidence=0.92, bbox=(532, 255, 732, 425)),
        ],
    ]

    p1_ids = []
    p2_ids = []
    car_ids = []

    # 1. Feed each frame to ByteTrackTracker and collect TrackObject outputs
    for frame_idx, detections in enumerate(sequence_frames, start=1):
        timestamp = f"2026-09-08T18:40:0{frame_idx}Z"
        tracks = tracker.update(detections, camera_id=camera_id, timestamp=timestamp)

        # Verify TrackObject list is returned with all 3 objects active
        assert isinstance(tracks, list)
        assert len(tracks) == 3, f"Frame {frame_idx} expected 3 tracks, got {len(tracks)}"

        # 5. & 6. Verify schema, camera_id, bbox, and confidence for every returned TrackObject
        for track in tracks:
            assert isinstance(track, TrackObject)
            assert track.camera_id == camera_id
            assert track.timestamp == timestamp
            assert 0.0 <= track.confidence <= 1.0

            # Valid bbox with four integer coordinates
            assert isinstance(track.bbox, tuple)
            assert len(track.bbox) == 4
            for coord in track.bbox:
                assert isinstance(coord, int)
            x1, y1, x2, y2 = track.bbox
            assert x1 < x2, f"Invalid bbox width: x1={x1}, x2={x2}"
            assert y1 < y2, f"Invalid bbox height: y1={y1}, y2={y2}"

        # Separate tracks by spatial position / object type to track persistent IDs
        # Person 1 is on the left (x1 ~ 100-120)
        # Person 2 is in the middle (x1 ~ 300-320)
        # Car is on the right (x1 ~ 500-540)
        p1 = [t for t in tracks if t.object_type == "person" and t.bbox[0] < 200]
        p2 = [t for t in tracks if t.object_type == "person" and t.bbox[0] >= 200]
        cars = [t for t in tracks if t.object_type == "car"]

        assert len(p1) == 1, f"Frame {frame_idx}: expected 1 track for Person 1, found {len(p1)}"
        assert len(p2) == 1, f"Frame {frame_idx}: expected 1 track for Person 2, found {len(p2)}"
        assert len(cars) == 1, f"Frame {frame_idx}: expected 1 track for Car, found {len(cars)}"

        p1_ids.append(p1[0].track_id)
        p2_ids.append(p2[0].track_id)
        car_ids.append(cars[0].track_id)

    # 2. Verify Person 1 keeps the same track_id across all 5 frames
    assert len(set(p1_ids)) == 1, f"Person 1 track ID changed across frames: {p1_ids}"
    assert p1_ids[0].startswith("P"), f"Person 1 ID should start with 'P', got {p1_ids[0]}"

    # 2. Verify Person 2 keeps the same track_id across all 5 frames
    assert len(set(p2_ids)) == 1, f"Person 2 track ID changed across frames: {p2_ids}"
    assert p2_ids[0].startswith("P"), f"Person 2 ID should start with 'P', got {p2_ids[0]}"

    # 3. Verify Person 1 and Person 2 have distinct track IDs
    assert p1_ids[0] != p2_ids[0], f"Person 1 and Person 2 share identical track ID: {p1_ids[0]}"

    # 4. Verify Car keeps a persistent vehicle-prefixed track ID across all 5 frames
    assert len(set(car_ids)) == 1, f"Car track ID changed across frames: {car_ids}"
    assert car_ids[0].startswith("V"), f"Car ID should start with 'V', got {car_ids[0]}"

    # 7. Verify a frame with no detections does not crash the tracker
    empty_tracks = tracker.update([], camera_id=camera_id, timestamp="2026-09-08T18:40:06Z")
    assert isinstance(empty_tracks, list)
    assert len(empty_tracks) == 0
