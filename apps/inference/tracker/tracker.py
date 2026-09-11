"""Multi-Object Tracker implementations (ByteTrack & SimpleTrackState) for IBVAP."""
from datetime import datetime, timezone
import math
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

try:
    from ultralytics.trackers.byte_tracker import BYTETracker
    from ultralytics.trackers.basetrack import TrackState
except ImportError:
    BYTETracker = None
    TrackState = None

from apps.inference.detector.schemas import DetectionResult
from .schemas import TrackObject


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
        if BYTETracker is not None:
            self.tracker = BYTETracker(self.args)
            self.fallback_tracker = None
        else:
            self.tracker = None
            self.fallback_tracker = SimpleTrackState(iou_threshold=0.3, max_lost_frames=track_buffer)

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
        if self.tracker is not None:
            self.tracker.reset()
        if self.fallback_tracker is not None:
            self.fallback_tracker.reset()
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
        """Update tracker with frame detections and return active TrackObject list."""
        if timestamp is None:
            timestamp = datetime.now(timezone.utc).isoformat()

        if self.fallback_tracker is not None:
            return self.fallback_tracker.update(detections, camera_id=camera_id, timestamp_str=timestamp)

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


class SimpleTrackState:
    """Maintains active track states, persistent IDs across moving frames, and immediate expiry on exit."""

    def __init__(self, iou_threshold: float = 0.12, max_lost_frames: int = 25, min_hits: int = 1):
        self.iou_threshold = iou_threshold
        self.max_lost_frames = max_lost_frames
        self.min_hits = min_hits
        self._next_id = 100
        # track_id -> dict(bbox, class_name, confidence, lost_frames, last_timestamp, hit_count, vx, vy)
        self.active_tracks: Dict[str, dict] = {}

    def update(
        self,
        detections: List[DetectionResult],
        camera_id: str = "CAM-01",
        timestamp_str: Optional[str] = None,
    ) -> List[TrackObject]:
        """Match detections to existing tracks using velocity prediction or spawn new track IDs."""
        if timestamp_str is None:
            timestamp_str = datetime.now(timezone.utc).isoformat()
        matched_det_indices = set()
        matched_track_ids = set()

        updated_tracks: List[TrackObject] = []
        vehicle_set = {"car", "truck", "bus", "motorcycle", "vehicle", "bicycle"}

        # 1. Match existing tracks using predicted position (velocity + IoU + centroid distance)
        # Prioritize older established tracks first (sorted by hit_count descending)
        sorted_track_ids = sorted(
            self.active_tracks.keys(),
            key=lambda tid: self.active_tracks[tid].get("hit_count", 1),
            reverse=True,
        )

        for track_id in sorted_track_ids:
            tdata = self.active_tracks.get(track_id)
            if not tdata:
                continue

            best_score = 0.0
            best_idx = -1
            t_bbox = tdata["bbox"]
            vx = tdata.get("vx", 0.0)
            vy = tdata.get("vy", 0.0)

            # Velocity-predicted bounding box
            pred_bbox = (
                int(t_bbox[0] + vx),
                int(t_bbox[1] + vy),
                int(t_bbox[2] + vx),
                int(t_bbox[3] + vy),
            )
            tw = max(1, t_bbox[2] - t_bbox[0])
            th = max(1, t_bbox[3] - t_bbox[1])
            diag = math.hypot(tw, th)
            max_search_dist = max(diag * 3.5, 160.0)

            for i, det in enumerate(detections):
                if i in matched_det_indices:
                    continue
                # Match identical or compatible vehicle/person classes
                is_c_veh = det.class_name in vehicle_set
                is_t_veh = tdata["class_name"] in vehicle_set
                if det.class_name != tdata["class_name"] and not (is_c_veh and is_t_veh):
                    continue

                iou_curr = self._calculate_iou(t_bbox, det.bbox)
                iou_pred = self._calculate_iou(pred_bbox, det.bbox)
                max_iou = max(iou_curr, iou_pred)

                dist_curr = self._center_distance(t_bbox, det.bbox)
                dist_pred = self._center_distance(pred_bbox, det.bbox)
                min_dist = min(dist_curr, dist_pred)

                if max_iou >= self.iou_threshold:
                    score = 2.0 + max_iou
                elif min_dist <= max_search_dist:
                    norm_dist = min_dist / max_search_dist
                    score = max(0.20, 1.8 - norm_dist)
                else:
                    score = 0.0

                if score > best_score:
                    best_score = score
                    best_idx = i

            if best_score > 0.0 and best_idx != -1:
                matched_det_indices.add(best_idx)
                matched_track_ids.add(track_id)
                det = detections[best_idx]

                # Calculate velocity with exponential smoothing
                curr_cx = (det.bbox[0] + det.bbox[2]) / 2.0
                curr_cy = (det.bbox[1] + det.bbox[3]) / 2.0
                prev_cx = (t_bbox[0] + t_bbox[2]) / 2.0
                prev_cy = (t_bbox[1] + t_bbox[3]) / 2.0
                new_vx = 0.5 * (curr_cx - prev_cx) + 0.5 * vx
                new_vy = 0.5 * (curr_cy - prev_cy) + 0.5 * vy

                # Smooth bounding box update to prevent jitter while following moving vehicle
                smooth_bbox = (
                    int(0.80 * det.bbox[0] + 0.20 * t_bbox[0]),
                    int(0.80 * det.bbox[1] + 0.20 * t_bbox[1]),
                    int(0.80 * det.bbox[2] + 0.20 * t_bbox[2]),
                    int(0.80 * det.bbox[3] + 0.20 * t_bbox[3]),
                )

                tdata["bbox"] = smooth_bbox
                tdata["confidence"] = det.confidence
                tdata["lost_frames"] = 0
                tdata["hit_count"] = tdata.get("hit_count", 1) + 1
                tdata["last_timestamp"] = timestamp_str
                tdata["vx"] = new_vx
                tdata["vy"] = new_vy

                if tdata["hit_count"] >= self.min_hits:
                    updated_tracks.append(
                        TrackObject(
                            track_id=track_id,
                            object_type=tdata["class_name"],
                            bbox=smooth_bbox,
                            confidence=det.confidence,
                            camera_id=camera_id,
                            timestamp=timestamp_str,
                        )
                    )
            else:
                tdata["lost_frames"] += 1
                if tdata["lost_frames"] <= self.max_lost_frames:
                    # Coast forward using estimated velocity so bbox smoothly tracks object
                    coasted_bbox = (
                        int(t_bbox[0] + vx),
                        int(t_bbox[1] + vy),
                        int(t_bbox[2] + vx),
                        int(t_bbox[3] + vy),
                    )
                    tdata["bbox"] = coasted_bbox
                    if tdata.get("hit_count", 1) >= self.min_hits and tdata["lost_frames"] <= 8:
                        updated_tracks.append(
                            TrackObject(
                                track_id=track_id,
                                object_type=tdata["class_name"],
                                bbox=coasted_bbox,
                                confidence=max(0.3, tdata.get("confidence", 0.8) * 0.95),
                                camera_id=camera_id,
                                timestamp=timestamp_str,
                            )
                        )
                else:
                    self.active_tracks.pop(track_id, None)

        # 2. Spawn new tracks only for genuinely new detections not near any active track
        for i, det in enumerate(detections):
            if i not in matched_det_indices:
                # Check proximity against existing active tracks to prevent spawning duplicate boxes
                is_duplicate = False
                for t_id, t_info in self.active_tracks.items():
                    if self._calculate_iou(det.bbox, t_info["bbox"]) > 0.20:
                        is_duplicate = True
                        break
                if is_duplicate:
                    continue

                prefix = "P" if det.class_name == "person" else "V"
                new_id = f"{prefix}{self._next_id}"
                self._next_id += 1
                self.active_tracks[new_id] = {
                    "bbox": det.bbox,
                    "class_name": det.class_name,
                    "confidence": det.confidence,
                    "lost_frames": 0,
                    "hit_count": 1,
                    "last_timestamp": timestamp_str,
                    "vx": 0.0,
                    "vy": 0.0,
                }
                if self.min_hits <= 1:
                    updated_tracks.append(
                        TrackObject(
                            track_id=new_id,
                            object_type=det.class_name,
                            bbox=det.bbox,
                            confidence=det.confidence,
                            camera_id=camera_id,
                            timestamp=timestamp_str,
                        )
                    )

        return self._suppress_overlapping_tracks(updated_tracks)

    def _suppress_overlapping_tracks(self, tracks: List[TrackObject]) -> List[TrackObject]:
        """Eliminate duplicate boxes tracking the same physical target."""
        if len(tracks) <= 1:
            return tracks

        # Sort descending by confidence and area
        sorted_tracks = sorted(
            tracks,
            key=lambda t: (t.confidence, (t.bbox[2] - t.bbox[0]) * (t.bbox[3] - t.bbox[1])),
            reverse=True,
        )
        kept: List[TrackObject] = []
        for cand in sorted_tracks:
            cx1, cy1, cx2, cy2 = cand.bbox
            c_area = max(1, (cx2 - cx1) * (cy2 - cy1))
            is_redundant = False

            for k in kept:
                kx1, ky1, kx2, ky2 = k.bbox
                k_area = max(1, (kx2 - kx1) * (ky2 - ky1))

                ix1, iy1 = max(cx1, kx1), max(cy1, ky1)
                ix2, iy2 = min(cx2, kx2), min(cy2, ky2)
                iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
                i_area = iw * ih

                if i_area > 0:
                    iou = i_area / (c_area + k_area - i_area)
                    overlap_ratio = i_area / min(c_area, k_area)
                    if iou > 0.35 or overlap_ratio > 0.60:
                        is_redundant = True
                        break

            if not is_redundant:
                kept.append(cand)

        return kept

    def _center_distance(self, bbox1: Tuple[int, int, int, int], bbox2: Tuple[int, int, int, int]) -> float:
        c1_x = (bbox1[0] + bbox1[2]) / 2.0
        c1_y = (bbox1[1] + bbox1[3]) / 2.0
        c2_x = (bbox2[0] + bbox2[2]) / 2.0
        c2_y = (bbox2[1] + bbox2[3]) / 2.0
        return math.hypot(c2_x - c1_x, c2_y - c1_y)

    def _calculate_iou(
        self, bbox1: Tuple[int, int, int, int], bbox2: Tuple[int, int, int, int]
    ) -> float:
        x1 = max(bbox1[0], bbox2[0])
        y1 = max(bbox1[1], bbox2[1])
        x2 = min(bbox1[2], bbox2[2])
        y2 = min(bbox1[3], bbox2[3])

        intersection = max(0, x2 - x1) * max(0, y2 - y1)
        area1 = (bbox1[2] - bbox1[0]) * (bbox1[3] - bbox1[1])
        area2 = (bbox2[2] - bbox2[0]) * (bbox2[3] - bbox2[1])
        union = area1 + area2 - intersection

        return intersection / union if union > 0 else 0.0

    def get_active_tracks(self, camera_id: str = "CAM-01") -> List[TrackObject]:
        """Return currently visible track objects (immediately purged when out of frame)."""
        tracks = []
        now_str = datetime.now(timezone.utc).isoformat()
        for track_id, tdata in list(self.active_tracks.items()):
            # Only render tracks actively confirmed and within allowable lost frame threshold
            if tdata.get("lost_frames", 0) <= 8 and tdata.get("hit_count", 1) >= self.min_hits:
                tracks.append(
                    TrackObject(
                        track_id=track_id,
                        object_type=tdata["class_name"],
                        bbox=tdata["bbox"],
                        confidence=tdata["confidence"],
                        camera_id=camera_id,
                        timestamp=tdata.get("last_timestamp") or now_str,
                    )
                )
        return self._suppress_overlapping_tracks(tracks)

    def clear(self):
        self.active_tracks.clear()



