"""Lightweight ByteTrack / Simple Tracker wrapper and track state manager."""
import math
from typing import Dict, List, Optional, Tuple
from .schemas import TrackObject
from apps.inference.detector.schemas import DetectionResult


class SimpleTrackState:
    """Maintains active track states and smooth IDs across consecutive frames."""

    def __init__(self, iou_threshold: float = 0.3, max_lost_frames: int = 30):
        self.iou_threshold = iou_threshold
        self.max_lost_frames = max_lost_frames
        self._next_id = 100
        # track_id -> dict(bbox, class_name, confidence, lost_frames, last_timestamp)
        self.active_tracks: Dict[str, dict] = {}

    def update(
        self,
        detections: List[DetectionResult],
        camera_id: str,
        timestamp_str: str,
    ) -> List[TrackObject]:
        """Match detections to existing tracks or spawn new track IDs."""
        updated_tracks: List[TrackObject] = []
        matched_det_indices = set()
        matched_track_ids = set()

        # Match existing tracks using IoU
        for track_id, tdata in list(self.active_tracks.items()):
            best_iou = 0.0
            best_idx = -1
            for i, det in enumerate(detections):
                if i in matched_det_indices:
                    continue
                if det.class_name != tdata["class_name"]:
                    continue
                iou = self._calculate_iou(tdata["bbox"], det.bbox)
                if iou > best_iou:
                    best_iou = iou
                    best_idx = i
            
            if best_iou >= self.iou_threshold and best_idx != -1:
                matched_det_indices.add(best_idx)
                matched_track_ids.add(track_id)
                det = detections[best_idx]
                tdata["bbox"] = det.bbox
                tdata["confidence"] = det.confidence
                tdata["lost_frames"] = 0
                tdata["last_timestamp"] = timestamp_str

                prefix = "P" if det.class_name == "person" else "V"
                updated_tracks.append(
                    TrackObject(
                        track_id=track_id,
                        object_type=det.class_name,
                        bbox=det.bbox,
                        confidence=det.confidence,
                        camera_id=camera_id,
                        timestamp=timestamp_str,
                    )
                )
            else:
                tdata["lost_frames"] += 1
                if tdata["lost_frames"] > self.max_lost_frames:
                    self.active_tracks.pop(track_id, None)

        # Spawn new tracks for unmatched detections
        for i, det in enumerate(detections):
            if i not in matched_det_indices:
                prefix = "P" if det.class_name == "person" else "V"
                new_id = f"{prefix}{self._next_id}"
                self._next_id += 1
                self.active_tracks[new_id] = {
                    "bbox": det.bbox,
                    "class_name": det.class_name,
                    "confidence": det.confidence,
                    "lost_frames": 0,
                    "last_timestamp": timestamp_str,
                }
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

        return updated_tracks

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

    def clear(self):
        self.active_tracks.clear()
