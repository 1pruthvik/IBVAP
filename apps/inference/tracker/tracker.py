"""ByteTrack-based Multi-Object Tracker for IBVAP."""
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from ultralytics.trackers.byte_tracker import BYTETracker
from ultralytics.trackers.basetrack import TrackState

from apps.inference.detector.schemas import DetectionResult
from . import TrackObject


class _DetectionContainer:
    """Internal adapter providing Ultralytics Results-compatible interface for BYTETracker."""

    def __init__(self, xywh: np.ndarray, conf: np.ndarray, cls: np.ndarray):
        self.xywh = xywh  # [center_x, center_y, width, height]
        self.conf = conf  # confidence scores
        self.cls = cls    # class indices

    def __len__(self) -> int:
        return len(self.conf)

    def __getitem__(self, idx: Any) -> "_DetectionContainer":
        return _DetectionContainer(
            xywh=self.xywh[idx],
            conf=self.conf[idx],
            cls=self.cls[idx]
        )


class ByteTrackTracker:
    """ByteTrack multi-object tracker for IBVAP.

    Associates detections across frames, maintains persistent deterministic track IDs,
    and returns standardized TrackObject instances conforming to the IBVAP Data Contract.
    """

    CLASS_PREFIX_MAP = {
        "person": "P",
        "car": "V",
        "truck": "V",
        "bus": "V",
        "motorcycle": "V",
        "vehicle": "V",
    }

    def __init__(
        self,
        track_high_thresh: float = 0.25,
        track_low_thresh: float = 0.1,
        new_track_thresh: float = 0.25,
        track_buffer: int = 30,
        match_thresh: float = 0.8,
        fuse_score: bool = True,
    ):
        """Initialize ByteTrack tracker with specified association thresholds."""
        self.args = SimpleNamespace(
            track_high_thresh=track_high_thresh,
            track_low_thresh=track_low_thresh,
            new_track_thresh=new_track_thresh,
            track_buffer=track_buffer,
            match_thresh=match_thresh,
            fuse_score=fuse_score,
        )
        self.tracker = BYTETracker(self.args)

        # Class string <-> integer ID mappings
        self._class_to_id: Dict[str, int] = {}
        self._id_to_class: Dict[int, str] = {}
        self._next_class_id: int = 0

        # Deterministic track ID formatting (e.g. P001, V001)
        self._track_id_map: Dict[int, str] = {}
        self._class_counters: Dict[str, int] = {}

    def _get_or_create_class_id(self, class_name: str) -> int:
        """Map class name string to integer ID for BYTETracker numeric indexing."""
        if class_name not in self._class_to_id:
            self._class_to_id[class_name] = self._next_class_id
            self._id_to_class[self._next_class_id] = class_name
            self._next_class_id += 1
        return self._class_to_id[class_name]

    def _format_track_id(self, raw_id: int, object_type: str) -> str:
        """Format raw integer track ID into persistent human-readable prefix + counter format (e.g. P001, V001)."""
        if raw_id not in self._track_id_map:
            obj_lower = object_type.lower()
            prefix = self.CLASS_PREFIX_MAP.get(obj_lower, obj_lower[0].upper() if obj_lower else "O")
            count = self._class_counters.get(prefix, 0) + 1
            self._class_counters[prefix] = count
            self._track_id_map[raw_id] = f"{prefix}{count:03d}"
        return self._track_id_map[raw_id]

    def reset(self) -> None:
        """Reset internal tracker states and ID mappings."""
        self.tracker.reset()
        self._track_id_map.clear()
        self._class_counters.clear()
        self._class_to_id.clear()
        self._id_to_class.clear()
        self._next_class_id = 0

    def update(
        self,
        detections: List[DetectionResult],
        camera_id: str = "CAM-01",
        timestamp: Optional[str] = None,
    ) -> List[TrackObject]:
        """Update tracker with frame detections and return active TrackObject list.

        Args:
            detections: List of DetectionResult objects from ObjectDetector.
            camera_id: Identifier for the source camera (e.g. CAM-01).
            timestamp: ISO 8601 timestamp; defaults to current UTC time if not provided.

        Returns:
            List of TrackObject instances conforming to IBVAP Data Contract.
        """
        if timestamp is None:
            timestamp = datetime.now(timezone.utc).isoformat()

        if not detections:
            # Feed empty detection container to allow tracker state decay
            empty_xywh = np.empty((0, 4), dtype=np.float32)
            empty_conf = np.empty((0,), dtype=np.float32)
            empty_cls = np.empty((0,), dtype=np.float32)
            container = _DetectionContainer(empty_xywh, empty_conf, empty_cls)
            self.tracker.update(container)
            return []

        # Convert DetectionResult list into [cx, cy, w, h], confidence, and class id
        xywh_list = []
        conf_list = []
        cls_list = []

        for det in detections:
            x1, y1, x2, y2 = det.bbox
            w = max(0.0, float(x2 - x1))
            h = max(0.0, float(y2 - y1))
            cx = float(x1) + w / 2.0
            cy = float(y1) + h / 2.0

            xywh_list.append([cx, cy, w, h])
            conf_list.append(float(det.confidence))
            cls_id = self._get_or_create_class_id(det.class_name)
            cls_list.append(float(cls_id))

        container = _DetectionContainer(
            xywh=np.asarray(xywh_list, dtype=np.float32),
            conf=np.asarray(conf_list, dtype=np.float32),
            cls=np.asarray(cls_list, dtype=np.float32),
        )

        self.tracker.update(container)

        track_objects: List[TrackObject] = []
        for track in self.tracker.tracked_stracks:
            # Activate track to ensure zero-latency availability for edge pipeline
            track.is_activated = True

            cls_id = int(round(track.cls))
            object_type = self._id_to_class.get(cls_id, "person")
            track_id = self._format_track_id(track.track_id, object_type)

            x1, y1, x2, y2 = track.xyxy
            x1_int = int(round(x1))
            y1_int = int(round(y1))
            x2_int = int(round(x2))
            y2_int = int(round(y2))

            # Guard against edge-case zero/negative dimensions
            if x2_int <= x1_int:
                x2_int = x1_int + 1
            if y2_int <= y1_int:
                y2_int = y1_int + 1

            conf = max(0.0, min(1.0, float(track.score)))

            track_objects.append(
                TrackObject(
                    track_id=track_id,
                    object_type=object_type,
                    bbox=(x1_int, y1_int, x2_int, y2_int),
                    confidence=round(conf, 4),
                    camera_id=camera_id,
                    timestamp=timestamp,
                )
            )

        return track_objects


# Convenient alias
ByteTracker = ByteTrackTracker
