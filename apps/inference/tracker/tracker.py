"""Multi-Object Tracker implementations (ByteTrack & SimpleTrackState) for IBVAP."""
from datetime import datetime, timezone
import math
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple
import cv2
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

            x1, y1, x2, y2 = track.xyxy
            x1_int = int(round(x1))
            y1_int = int(round(y1))
            x2_int = int(round(x2))
            y2_int = int(round(y2))

            track_id = self._format_track_id(track.track_id, object_type)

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


import threading


class SimpleTrackState:
    """Maintains active track states with 2-stage ByteTrack recovery and Lucas-Kanade pixel tracking."""

    def __init__(self, iou_threshold: float = 0.12, max_lost_frames: int = 15, min_hits: int = 1):
        self.iou_threshold = iou_threshold
        self.max_lost_frames = max_lost_frames
        self.min_hits = min_hits
        self._next_id = 100
        # track_id -> dict(bbox, class_name, confidence, lost_frames, last_timestamp, hit_count)
        self.active_tracks: Dict[str, dict] = {}
        self.lock = threading.RLock()

    def update(
        self,
        detections: List[DetectionResult],
        camera_id: str = "CAM-01",
        timestamp_str: Optional[str] = None,
    ) -> List[TrackObject]:
        """2-Stage ByteTrack Association: Matches high-conf first, then recovers low-light/blurred tracks with low-conf detections."""
        if timestamp_str is None:
            timestamp_str = datetime.now(timezone.utc).isoformat()

        with self.lock:
            updated_tracks: List[TrackObject] = []
            vehicle_set = {"car", "truck", "bus", "motorcycle", "vehicle", "bicycle"}

            def _classes_compatible(trk_class: str, trk_bbox: Tuple[int, int, int, int], det_class: str, iou: float = 0.0) -> bool:
                if trk_class == det_class:
                    return True
                is_c_veh = det_class in vehicle_set
                is_t_veh = trk_class in vehicle_set
                if is_c_veh and is_t_veh:
                    return True
                if iou >= 0.25:
                    return True
                return False

            # Partition detections into High-Confidence (spawn & match >= 0.18) and Low-Confidence (recovery only >= 0.10)
            high_dets: List[Tuple[int, DetectionResult]] = []
            low_dets: List[Tuple[int, DetectionResult]] = []
            for i, d in enumerate(detections):
                if d.confidence >= 0.18:
                    high_dets.append((i, d))
                elif d.confidence >= 0.10:
                    low_dets.append((i, d))

            matched_track_ids = set()
            matched_det_indices = set()

            # ----------------------------------------------------
            # STAGE 1: Associate Active Tracks with High-Confidence Detections
            # ----------------------------------------------------
            for track_id, tdata in list(self.active_tracks.items()):
                t_bbox = tdata["bbox"]
                best_iou = 0.0
                best_didx = -1
                best_det = None

                for orig_idx, det in high_dets:
                    if orig_idx in matched_det_indices:
                        continue
                    iou = self._calculate_iou(t_bbox, det.bbox)
                    if not _classes_compatible(tdata["class_name"], t_bbox, det.class_name, iou):
                        continue

                    if iou > best_iou:
                        best_iou = iou
                        best_didx = orig_idx
                        best_det = det

                if best_iou >= self.iou_threshold and best_det is not None:
                    matched_track_ids.add(track_id)
                    matched_det_indices.add(best_didx)

                    new_bbox = self._blend_det_with_flow(tdata.get("bbox"), best_det.bbox, tdata.get("hit_count", 1))
                    tdata["bbox"] = new_bbox
                    tdata["confidence"] = best_det.confidence
                    tdata["lost_frames"] = 0
                    tdata["hit_count"] = tdata.get("hit_count", 1) + 1
                    tdata["last_timestamp"] = timestamp_str

                    scores = tdata.setdefault("class_scores", {})
                    for k in list(scores.keys()):
                        scores[k] *= 0.88
                    scores[best_det.class_name] = scores.get(best_det.class_name, 0.0) + float(best_det.confidence)

                    winning_class = max(scores, key=scores.get)
                    tdata["class_name"] = winning_class

                    active_id = track_id
                    is_win_veh = winning_class in vehicle_set
                    if is_win_veh and track_id.startswith("P"):
                        new_tid = f"V{track_id[1:]}"
                        self.active_tracks[new_tid] = tdata
                        del self.active_tracks[track_id]
                        matched_track_ids.add(new_tid)
                        active_id = new_tid
                    elif not is_win_veh and track_id.startswith("V"):
                        new_tid = f"P{track_id[1:]}"
                        self.active_tracks[new_tid] = tdata
                        del self.active_tracks[track_id]
                        matched_track_ids.add(new_tid)
                        active_id = new_tid

                    if tdata["hit_count"] >= self.min_hits:
                        updated_tracks.append(
                            TrackObject(
                                track_id=active_id,
                                object_type=tdata["class_name"],
                                bbox=new_bbox,
                                confidence=best_det.confidence,
                                camera_id=camera_id,
                                timestamp=timestamp_str,
                            )
                        )

            # ----------------------------------------------------
            # STAGE 2: Associate Remaining Unmatched Tracks with Low-Confidence Detections
            # ----------------------------------------------------
            for track_id, tdata in list(self.active_tracks.items()):
                if track_id in matched_track_ids:
                    continue
                t_bbox = tdata["bbox"]
                best_iou = 0.0
                best_didx = -1
                best_det = None

                for orig_idx, det in low_dets:
                    if orig_idx in matched_det_indices:
                        continue
                    iou = self._calculate_iou(t_bbox, det.bbox)
                    if not _classes_compatible(tdata["class_name"], t_bbox, det.class_name, iou):
                        continue

                    if iou > best_iou:
                        best_iou = iou
                        best_didx = orig_idx
                        best_det = det

                if best_iou >= self.iou_threshold and best_det is not None:
                    matched_track_ids.add(track_id)
                    matched_det_indices.add(best_didx)
                    new_bbox = self._blend_det_with_flow(tdata.get("bbox"), best_det.bbox, tdata.get("hit_count", 1))
                    tdata["bbox"] = new_bbox
                    tdata["confidence"] = best_det.confidence
                    tdata["lost_frames"] = 0
                    tdata["hit_count"] = tdata.get("hit_count", 1) + 1
                    tdata["last_timestamp"] = timestamp_str

                    scores = tdata.setdefault("class_scores", {})
                    for k in list(scores.keys()):
                        scores[k] *= 0.88
                    scores[best_det.class_name] = scores.get(best_det.class_name, 0.0) + float(best_det.confidence)

                    winning_class = max(scores, key=scores.get)
                    tdata["class_name"] = winning_class

                    active_id = track_id
                    is_win_veh = winning_class in vehicle_set
                    if is_win_veh and track_id.startswith("P"):
                        new_tid = f"V{track_id[1:]}"
                        self.active_tracks[new_tid] = tdata
                        del self.active_tracks[track_id]
                        matched_track_ids.add(new_tid)
                        active_id = new_tid
                    elif not is_win_veh and track_id.startswith("V"):
                        new_tid = f"P{track_id[1:]}"
                        self.active_tracks[new_tid] = tdata
                        del self.active_tracks[track_id]
                        matched_track_ids.add(new_tid)
                        active_id = new_tid

                    if tdata["hit_count"] >= self.min_hits:
                        updated_tracks.append(
                            TrackObject(
                                track_id=active_id,
                                object_type=tdata["class_name"],
                                bbox=new_bbox,
                                confidence=best_det.confidence,
                                camera_id=camera_id,
                                timestamp=timestamp_str,
                            )
                        )
                else:
                    tdata["lost_frames"] += 1
                    if tdata["lost_frames"] > self.max_lost_frames:
                        self.active_tracks.pop(track_id, None)

            # ----------------------------------------------------
            # STAGE 3: Spawn New Tracks from Unmatched Detections (>= 0.18)
            # ----------------------------------------------------
            for orig_idx, det in high_dets:
                if orig_idx not in matched_det_indices and det.confidence >= 0.18:
                    if any(self._calculate_iou(det.bbox, t["bbox"]) > 0.25 for t in self.active_tracks.values()):
                        continue

                    spawn_class = det.class_name
                    prefix = "P" if spawn_class == "person" else ("V" if spawn_class in vehicle_set else spawn_class[0].upper())
                    new_id = f"{prefix}{self._next_id}"
                    self._next_id += 1
                    self.active_tracks[new_id] = {
                        "bbox": det.bbox,
                        "class_name": spawn_class,
                        "confidence": det.confidence,
                        "lost_frames": 0,
                        "hit_count": 1,
                        "last_timestamp": timestamp_str,
                        "class_scores": {spawn_class: float(det.confidence)},
                    }
                    if self.min_hits <= 1:
                        updated_tracks.append(
                            TrackObject(
                                track_id=new_id,
                                object_type=spawn_class,
                                bbox=det.bbox,
                                confidence=det.confidence,
                                camera_id=camera_id,
                                timestamp=timestamp_str,
                            )
                        )

            return self._suppress_overlapping_tracks(updated_tracks)

    def _blend_det_with_flow(
        self,
        curr_bbox: Optional[Tuple[int, int, int, int]],
        det_bbox: Tuple[int, int, int, int],
        hit_count: int,
    ) -> Tuple[int, int, int, int]:
        """Anchor directly to detection for stationary objects, or smoothly guide moving objects."""
        if curr_bbox is None or hit_count <= 1:
            return det_bbox
        c_x1, c_y1, c_x2, c_y2 = curr_bbox
        d_x1, d_y1, d_x2, d_y2 = det_bbox
        dw = max(10, d_x2 - d_x1)
        dh = max(10, d_y2 - d_y1)
        c_cx = (c_x1 + c_x2) / 2.0
        c_cy = (c_y1 + c_y2) / 2.0
        d_cx = (d_x1 + d_x2) / 2.0
        d_cy = (d_y1 + d_y2) / 2.0

        dist = math.hypot(c_cx - d_cx, c_cy - d_cy)

        # If displacement from detection is small (stationary / slow), snap 100% to detection to kill drift
        if dist <= 2.5:
            return det_bbox

        # For fast moving objects, smoothly interpolate center towards fresh detection while preserving motion
        if dist < max(dw, dh) * 1.5:
            blend_cx = d_cx + 0.5 * (c_cx - d_cx)
            blend_cy = d_cy + 0.5 * (c_cy - d_cy)
            nx1 = int(blend_cx - dw / 2.0)
            ny1 = int(blend_cy - dh / 2.0)
            return (nx1, ny1, nx1 + dw, ny1 + dh)

        return det_bbox

    def track_optical_flow(self, prev_gray: np.ndarray, curr_gray: np.ndarray) -> None:
        """Track physical pixels frame-to-frame with strict static deadzone and bidirectional LK check to prevent drift."""
        if prev_gray is None or curr_gray is None:
            return

        with self.lock:
            if len(self.active_tracks) == 0:
                return

            try:
                h_f, w_f = curr_gray.shape[:2]
                for track_id, tdata in list(self.active_tracks.items()):
                    x1, y1, x2, y2 = tdata["bbox"]
                    bw = x2 - x1
                    bh = y2 - y1
                    if bw < 8 or bh < 8:
                        continue

                    # Crop bounding box region in previous grayscale frame
                    crop_x1 = max(0, x1)
                    crop_y1 = max(0, y1)
                    crop_x2 = min(w_f, x2)
                    crop_y2 = min(h_f, y2)
                    crop_prev = prev_gray[crop_y1:crop_y2, crop_x1:crop_x2]
                    if crop_prev.size == 0:
                        continue

                    # Extract good features in target
                    pts = cv2.goodFeaturesToTrack(crop_prev, maxCorners=16, qualityLevel=0.03, minDistance=4)
                    if pts is not None and len(pts) >= 3:
                        pts[:, 0, 0] += crop_x1
                        pts[:, 0, 1] += crop_y1
                    else:
                        # Uniform sample grid inside the target
                        xs = np.linspace(x1 + bw * 0.3, x1 + bw * 0.7, 3)
                        ys = np.linspace(y1 + bh * 0.3, y1 + bh * 0.7, 3)
                        grid_x, grid_y = np.meshgrid(xs, ys)
                        pts = np.stack([grid_x.flatten(), grid_y.flatten()], axis=1).astype(np.float32).reshape(-1, 1, 2)

                    # Forward Lucas-Kanade optical flow
                    pts2, status, _ = cv2.calcOpticalFlowPyrLK(
                        prev_gray, curr_gray, pts, None, winSize=(15, 15), maxLevel=2
                    )
                    if status is None:
                        continue

                    # Backward verification to reject noise
                    pts_back, status_b, _ = cv2.calcOpticalFlowPyrLK(
                        curr_gray, prev_gray, pts2, None, winSize=(15, 15), maxLevel=2
                    )
                    if status_b is None:
                        continue

                    fb_err = np.abs(pts - pts_back).max(axis=2).flatten()
                    valid_mask = (status.flatten() == 1) & (status_b.flatten() == 1) & (fb_err < 1.5)

                    valid1 = pts[valid_mask]
                    valid2 = pts2[valid_mask]

                    if len(valid1) >= 3:
                        displacements_x = valid2[:, 0, 0] - valid1[:, 0, 0]
                        displacements_y = valid2[:, 0, 1] - valid1[:, 0, 1]
                        dx = float(np.median(displacements_x))
                        dy = float(np.median(displacements_y))
                        mag = math.hypot(dx, dy)

                        # Ignore noise and micro-movements on stationary objects
                        if mag < 1.0:
                            continue

                        # Reject wild velocity spikes
                        if mag < 50.0:
                            nx1 = int(max(0, min(w_f - 1, x1 + dx)))
                            ny1 = int(max(0, min(h_f - 1, y1 + dy)))
                            nx2 = int(max(nx1 + 8, min(w_f, x2 + dx)))
                            ny2 = int(max(ny1 + 8, min(h_f, y2 + dy)))
                            tdata["bbox"] = (nx1, ny1, nx2, ny2)
            except Exception:
                pass

    def _suppress_overlapping_tracks(self, tracks: List[TrackObject]) -> List[TrackObject]:
        """Eliminate duplicate boxes tracking the same physical target."""
        if len(tracks) <= 1:
            return tracks

        vehicle_classes = {"car", "truck", "bus", "motorcycle", "vehicle", "bicycle"}

        # Sort: prioritize vehicles first, then confidence and area
        sorted_tracks = sorted(
            tracks,
            key=lambda t: (
                1.0 if t.object_type in vehicle_classes else 0.0,
                t.confidence,
                (t.bbox[2] - t.bbox[0]) * (t.bbox[3] - t.bbox[1]),
            ),
            reverse=True,
        )
        kept: List[TrackObject] = []
        for cand in sorted_tracks:
            cx1, cy1, cx2, cy2 = cand.bbox
            cw = max(1, cx2 - cx1)
            ch = max(1, cy2 - cy1)
            c_area = cw * ch
            is_redundant = False

            for k in kept:
                kx1, ky1, kx2, ky2 = k.bbox
                kw = max(1, kx2 - kx1)
                kh = max(1, ky2 - ky1)
                k_area = kw * kh

                ix1 = max(cx1, kx1)
                iy1 = max(cy1, ky1)
                ix2 = min(cx2, kx2)
                iy2 = min(cy2, ky2)
                iw = max(0, ix2 - ix1)
                ih = max(0, iy2 - iy1)
                i_area = iw * ih

                if i_area > 0:
                    iou = i_area / (c_area + k_area - i_area)
                    overlap_ratio_c = i_area / c_area
                    overlap_ratio_min = i_area / min(c_area, k_area)

                    # Suppress phantom person overlapping an already kept vehicle
                    if cand.object_type == "person" and k.object_type in vehicle_classes and overlap_ratio_c > 0.40:
                        is_redundant = True
                        break

                    if iou > 0.35 or overlap_ratio_min > 0.60:
                        is_redundant = True
                        break

            if not is_redundant:
                kept.append(cand)

        return kept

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
        """Return currently visible track objects strictly anchored to detected positions."""
        tracks = []
        now_str = datetime.now(timezone.utc).isoformat()
        with self.lock:
            for track_id, tdata in list(self.active_tracks.items()):
                # Render tracks actively confirmed and within allowable lost threshold (up to 10 frames)
                if tdata.get("lost_frames", 0) <= min(10, self.max_lost_frames) and tdata.get("hit_count", 1) >= self.min_hits:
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
        with self.lock:
            self.active_tracks.clear()



