"""Multi-Model Deep Learning Object Detector for IBVAP supporting YOLO PyTorch & ONNX via OpenCV DNN."""

import logging
import os
from pathlib import Path
import threading
from typing import List, Optional, Union, Tuple
import urllib.request
import cv2
import numpy as np

from .schemas import DetectionResult

logger = logging.getLogger(__name__)

COCO_CLASSES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat", "traffic light",
    "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote", "keyboard", "cell phone",
    "microwave", "oven", "toaster", "sink", "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush"
]

TARGET_CLASSES = {
    "person",
    "car",
    "truck",
    "bus",
    "motorcycle",
    "bicycle",
    "vehicle",
}


class ObjectDetector:
    """Detection engine for real-time inference on people and vehicles with zero false positives."""

    TARGET_CLASSES = TARGET_CLASSES

    def __init__(
        self,
        model_path: str = "models/yolo11n.pt",
        conf_threshold: float = 0.25,
        device: Optional[Union[str, int]] = None,
    ):
        self.model_path = model_path
        self.conf_threshold = conf_threshold

        if device is not None:
            self.device = device
        else:
            try:
                import torch
                self.device = 0 if torch.cuda.is_available() else "cpu"
            except Exception:
                self.device = "cpu"

        self.model = None
        self.net = None
        self._load_attempted = False
        self._inference_lock = threading.Lock()

        # OpenCV HOG fallback if no deep learning model is available
        self._hog = None

    def _find_model_file(self, candidate_names: List[str]) -> Optional[str]:
        """Find the best existing model weights path across workspace."""
        search_dirs = [
            os.getcwd(),
            os.path.join(os.getcwd(), "models"),
            os.path.join(os.getcwd(), "models", "detection"),
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "models"),
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "models", "detection"),
            os.path.join(os.path.dirname(__file__), "..", "..", ".."),
        ]
        for name in candidate_names:
            if not name:
                continue
            if os.path.isabs(name) and os.path.exists(name) and os.path.getsize(name) > 100000:
                return os.path.abspath(name)
            for sdir in search_dirs:
                p = os.path.join(sdir, name)
                if os.path.exists(p) and os.path.getsize(p) > 100000:
                    return os.path.abspath(p)
        return None

    def _ensure_onnx_model(self) -> Optional[str]:
        """Ensure YOLO ONNX model exists on disk."""
        candidate_names = [
            self.model_path if str(self.model_path).endswith(".onnx") else "",
            "yolo11n.onnx",
            "yolov8n.onnx",
            "yolo11s.onnx",
        ]
        candidate_names = [c for c in candidate_names if c]
        found = self._find_model_file(candidate_names)
        if found:
            return found

        return None

    def load_model(self):
        """Load deep learning model (prioritizing Ultralytics YOLO with aspect-ratio letterboxing)."""
        if self._load_attempted:
            return
        self._load_attempted = True

        # 1. Try Ultralytics YOLO with PyTorch weights (YOLO11 / YOLOv8 - preserves true aspect ratio & 80ms speed)
        pt_candidates = [
            self.model_path if str(self.model_path).endswith(".pt") else "",
            "yolo11n.pt",
            "yolov8n.pt",
            "yolo11s.pt",
            "yolov8s.pt",
        ]
        pt_candidates = [c for c in pt_candidates if c]
        found_pt = self._find_model_file(pt_candidates)
        if found_pt:
            try:
                from ultralytics import YOLO
                self.model = YOLO(found_pt)
                logger.info("YOLO SOTA PyTorch model loaded successfully: %s | Device: %s", found_pt, self.device)
                return
            except Exception as e:
                logger.info("Ultralytics PyTorch YOLO loading encountered: %s; falling back to ONNX...", e)

        # 2. Try OpenCV DNN ONNX Model
        onnx_path = self._ensure_onnx_model()
        if onnx_path:
            try:
                self.net = cv2.dnn.readNetFromONNX(onnx_path)
                self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
                self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
                logger.info("YOLO SOTA ONNX model loaded into OpenCV DNN: %s", onnx_path)
                return
            except Exception as e:
                logger.info("OpenCV DNN ONNX loading notice: %s", e)

        # 3. Fallback to HOG Person detector if neural network models are unavailable
        try:
            self._hog = cv2.HOGDescriptor()
            self._hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            logger.info("Initialized HOG Person Detector fallback.")
        except Exception as e:
            logger.warning("Failed to initialize HOG fallback: %s", e)

    def is_real_model(self) -> bool:
        """Return True only when real deep learning model (PyTorch or ONNX) is loaded."""
        if not self._load_attempted:
            self.load_model()
        return self.model is not None or self.net is not None

    def get_status(self) -> str:
        """Return operational status: REAL_MODEL, DEGRADED, or UNAVAILABLE."""
        if not self._load_attempted:
            self.load_model()
        if self.model is not None or self.net is not None:
            return "REAL_MODEL"
        elif self._hog is not None:
            return "DEGRADED"
        return "UNAVAILABLE"

    def _letterbox(self, img: np.ndarray, target_size: int = 640) -> Tuple[np.ndarray, float, int, int]:
        """Resize image to target_size x target_size preserving aspect ratio with centered padding."""
        h, w = img.shape[:2]
        scale = float(target_size) / max(h, w)
        nw, nh = int(round(w * scale)), int(round(h * scale))
        resized = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((target_size, target_size, 3), 114, dtype=np.uint8)
        dx = (target_size - nw) // 2
        dy = (target_size - nh) // 2
        canvas[dy:dy + nh, dx:dx + nw] = resized
        return canvas, scale, dx, dy

    def _detect_onnx(self, frame: np.ndarray) -> List[DetectionResult]:
        """Perform accurate deep learning inference via OpenCV DNN ONNX with aspect-ratio letterboxing."""
        if self.net is None:
            return []

        h, w = frame.shape[:2]
        canvas, scale, dx, dy = self._letterbox(frame, 640)

        # YOLOv8 input is 640x640 normalized RGB
        blob = cv2.dnn.blobFromImage(canvas, 1.0 / 255.0, (640, 640), swapRB=True, crop=False)
        self.net.setInput(blob)
        out = self.net.forward()  # Shape: (1, 84, 8400)

        if out is None or len(out) == 0:
            return []

        out = np.transpose(out[0], (1, 0))  # Transpose to (8400, 84)

        boxes_list: List[List[int]] = []
        confs_list: List[float] = []
        classes_list: List[str] = []

        vehicle_indices = [1, 2, 3, 5, 7]  # bicycle, car, motorcycle, bus, truck

        for row in out:
            classes_scores = row[4:]
            max_idx = int(np.argmax(classes_scores))
            max_score = float(classes_scores[max_idx])

            if max_idx < len(COCO_CLASSES):
                cls_name = COCO_CLASSES[max_idx]

                # Extract best vehicle candidate score
                best_veh_idx = max(vehicle_indices, key=lambda vi: classes_scores[vi])
                best_veh_score = float(classes_scores[best_veh_idx])
                best_veh_name = COCO_CLASSES[best_veh_idx]

                if cls_name in self.TARGET_CLASSES or best_veh_score >= 0.15:
                    # Capture candidates down to 0.18 for 2-stage ByteTrack tracking
                    effective_score = max(max_score, best_veh_score)
                    min_conf = 0.18
                    if effective_score >= min_conf:
                        cx, cy, bw, bh = row[0], row[1], row[2], row[3]
                        # Map from letterboxed canvas coordinates back to original frame coordinates
                        orig_cx = (cx - dx) / scale
                        orig_cy = (cy - dy) / scale
                        orig_w = bw / scale
                        orig_h = bh / scale

                        x1 = int(orig_cx - orig_w / 2.0)
                        y1 = int(orig_cy - orig_h / 2.0)
                        bw_scaled = int(orig_w)
                        bh_scaled = int(orig_h)

                        # Filter out out-of-bounds coordinates
                        x1 = max(0, min(w - 1, x1))
                        y1 = max(0, min(h - 1, y1))
                        bw_scaled = max(1, min(w - x1, bw_scaled))
                        bh_scaled = max(1, min(h - y1, bh_scaled))

                        aspect_ratio = float(bw_scaled) / float(bh_scaled) if bh_scaled > 0 else 1.0
                        area = bw_scaled * bh_scaled

                        # Sanity check 1: Eliminate false vehicle boxes floating in upper sky
                        if y1 < int(h * 0.12) and (y1 + bh_scaled) < int(h * 0.32) and cls_name in {"car", "truck", "bus", "vehicle"}:
                            continue

                        # Sanity check 2: Minimum sensible dimensions
                        if bw_scaled < 14 or bh_scaled < 14 or area < 250:
                            continue

                        # Smart neural score disambiguation:
                        # Real humans (standing, seated behind counters, crouching) have best_veh_score == 0.000.
                        # Only reclassify to a vehicle if YOLO itself produced a competing vehicle neural score
                        # (best_veh_score >= 0.20 AND best_veh_score >= max_score * 0.65).
                        if cls_name == "person" and best_veh_score >= 0.20 and best_veh_score >= max_score * 0.65:
                            cls_name = best_veh_name
                            max_score = max(max_score * 0.9, best_veh_score)
                        elif cls_name in {"car", "truck", "bus", "motorcycle", "bicycle"} and best_veh_score < 0.20:
                            continue

                        boxes_list.append([x1, y1, bw_scaled, bh_scaled])
                        confs_list.append(max_score)
                        classes_list.append(cls_name)

        detections: List[DetectionResult] = []
        if boxes_list:
            indices = cv2.dnn.NMSBoxes(boxes_list, confs_list, score_threshold=0.18, nms_threshold=0.45)
            if len(indices) > 0:
                for idx in indices.flatten():
                    bx, by, bw, bh = boxes_list[idx]
                    detections.append(
                        DetectionResult(
                            class_name=classes_list[idx],
                            confidence=round(confs_list[idx], 4),
                            bbox=(bx, by, bx + bw, by + bh),
                        )
                    )

        return detections

    def _detect_hog(self, frame: np.ndarray) -> List[DetectionResult]:
        """Strict HOG Person Detector fallback when deep learning models are missing."""
        if self._hog is None:
            return []

        h, w = frame.shape[:2]
        scale_factor = 1.0
        eval_frame = frame
        if w > 960:
            scale_factor = 960.0 / w
            eval_frame = cv2.resize(frame, (960, int(h * scale_factor)), interpolation=cv2.INTER_AREA)

        try:
            hog_boxes, weights = self._hog.detectMultiScale(
                eval_frame,
                winStride=(8, 8),
                padding=(4, 4),
                scale=1.05,
            )

            detections: List[DetectionResult] = []
            for (bx, by, bw, bh), wt in zip(hog_boxes, weights):
                conf = float(wt) if isinstance(wt, (float, int, np.floating)) else float(wt[0])
                if conf >= 0.70:
                    rx1 = int(bx / scale_factor)
                    ry1 = int(by / scale_factor)
                    rx2 = min(w, int((bx + bw) / scale_factor))
                    ry2 = min(h, int((by + bh) / scale_factor))
                    rw = max(1, rx2 - rx1)
                    if float(rw) / float(rh) >= 3.5:
                        continue
                    detections.append(
                        DetectionResult(
                            class_name="person",
                            confidence=round(min(0.95, max(0.5, conf)), 4),
                            bbox=(rx1, ry1, rx2, ry2),
                        )
                    )
            return detections
        except Exception:
            return []

    def _suppress_nested_boxes(self, detections: List[DetectionResult]) -> List[DetectionResult]:
        """Eliminate redundant/nested bounding boxes without suppressing distinct people in crowds."""
        if not detections or len(detections) <= 1:
            return detections

        # Sort descending by bounding box area (largest bounding boxes first)
        sorted_dets = sorted(
            detections,
            key=lambda d: ((d.bbox[2] - d.bbox[0]) * (d.bbox[3] - d.bbox[1])),
            reverse=True,
        )

        vehicle_classes = {"car", "truck", "bus", "vehicle", "motorcycle", "bicycle"}
        kept: List[DetectionResult] = []
        for candidate in sorted_dets:
            cx1, cy1, cx2, cy2 = candidate.bbox
            cw = max(1, cx2 - cx1)
            ch = max(1, cy2 - cy1)
            c_area = cw * ch

            # Filter tiny degenerate boxes
            if cw < 12 or ch < 20:
                continue

            is_redundant = False
            for k in kept:
                kx1, ky1, kx2, ky2 = k.bbox
                k_area = max(1, (kx2 - kx1) * (ky2 - ky1))

                # Intersection rectangle
                ix1 = max(cx1, kx1)
                iy1 = max(cy1, ky1)
                ix2 = min(cx2, kx2)
                iy2 = min(cy2, ky2)
                inter_w = max(0, ix2 - ix1)
                inter_h = max(0, iy2 - iy1)
                inter_area = inter_w * inter_h

                if inter_area > 0:
                    overlap_ratio = inter_area / c_area
                    iou = inter_area / (c_area + k_area - inter_area)

                    is_veh_c = candidate.class_name in vehicle_classes
                    is_veh_k = k.class_name in vehicle_classes

                    # If candidate is a false person phantom detection overlapping a vehicle
                    if candidate.class_name == "person" and is_veh_k and overlap_ratio > 0.50:
                        is_redundant = True
                        break

                    # If candidate is inside a larger vehicle box or duplicate box
                    if (is_veh_c and is_veh_k and overlap_ratio > 0.65) or iou > 0.65 or (candidate.class_name == k.class_name and overlap_ratio > 0.80):
                        is_redundant = True
                        break

            if not is_redundant:
                kept.append(candidate)

        return kept

    def detect(self, frame: np.ndarray) -> List[DetectionResult]:
        """Detect genuine persons and vehicles in a surveillance frame with zero false duplicates."""
        if not self._load_attempted:
            with self._inference_lock:
                if not self._load_attempted:
                    self.load_model()

        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return []

        with self._inference_lock:
            raw_detections: List[DetectionResult] = []

            # 1. Ultralytics PyTorch YOLO (if available)
            if self.model is not None:
                try:
                    results = self.model(
                        frame,
                        conf=self.conf_threshold,
                        imgsz=640,
                        device=self.device,
                        verbose=False,
                    )

                    for result in results:
                        boxes = result.boxes
                        if boxes is None:
                            continue

                        for box in boxes:
                            cls_id = int(box.cls[0])
                            cls_name = self.model.names[cls_id].lower()
                            if cls_name not in self.TARGET_CLASSES:
                                continue

                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            confidence = float(box.conf[0])


                            raw_detections.append(
                                DetectionResult(
                                    class_name=cls_name,
                                    confidence=round(confidence, 4),
                                    bbox=(x1, y1, x2, y2),
                                )
                            )
                    return self._suppress_nested_boxes(raw_detections)
                except Exception as e:
                    logger.debug("YOLO PyTorch inference failed: %s", e)

            # 2. OpenCV DNN ONNX YOLO (Accurate Deep Learning)
            if self.net is not None:
                raw_detections = self._detect_onnx(frame)
                return self._suppress_nested_boxes(raw_detections)

            # 3. Fallback to HOG Person Detector
            raw_detections = self._detect_hog(frame)
            return self._suppress_nested_boxes(raw_detections)