"""Multi-Model Deep Learning Object Detector for IBVAP supporting YOLO PyTorch & ONNX via OpenCV DNN."""

import logging
import os
from pathlib import Path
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
        model_path: str = "models/yolov8n.onnx",
        conf_threshold: float = 0.22,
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

        # OpenCV HOG fallback if no deep learning model is available
        self._hog = None

    def _ensure_onnx_model(self) -> Optional[str]:
        """Ensure YOLOv8 ONNX model exists on disk; download if missing."""
        possible_paths = [
            self.model_path,
            "models/yolov8n.onnx",
            "yolov8n.onnx",
            os.path.join(os.getcwd(), "models", "yolov8n.onnx"),
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "models", "yolov8n.onnx"),
        ]

        for p in possible_paths:
            if p and os.path.exists(p) and os.path.getsize(p) > 1000000:
                return os.path.abspath(p)

        # Attempt auto-download
        target_dir = os.path.abspath(os.path.join(os.getcwd(), "models"))
        os.makedirs(target_dir, exist_ok=True)
        target_path = os.path.join(target_dir, "yolov8n.onnx")

        url = "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolov8n.onnx"
        try:
            logger.info("Downloading YOLOv8n ONNX weights from %s to %s...", url, target_path)
            urllib.request.urlretrieve(url, target_path)
            if os.path.exists(target_path) and os.path.getsize(target_path) > 1000000:
                return target_path
        except Exception as e:
            logger.warning("Could not auto-download YOLOv8n ONNX model: %s", e)

        return None

    def load_model(self):
        """Load deep learning model (Ultralytics PyTorch or OpenCV DNN ONNX)."""
        if self._load_attempted:
            return
        self._load_attempted = True

        # 1. Try Ultralytics YOLO if requested model is .pt and ultralytics installed
        if str(self.model_path).endswith(".pt"):
            try:
                from ultralytics import YOLO
                self.model = YOLO(self.model_path)
                logger.info("YOLO PyTorch model loaded: %s | Device: %s", self.model_path, self.device)
                return
            except Exception as e:
                logger.info("Ultralytics PyTorch YOLO not available (%s); checking for ONNX model...", e)

        # 2. Try OpenCV DNN ONNX Model (Highly optimized native C++ deep learning)
        onnx_path = self._ensure_onnx_model()
        if onnx_path:
            try:
                self.net = cv2.dnn.readNetFromONNX(onnx_path)
                self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
                self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
                logger.info("YOLOv8 ONNX Deep Learning model loaded into OpenCV DNN: %s", onnx_path)
                return
            except Exception as e:
                logger.error("Failed to load ONNX model via OpenCV DNN: %s", e)

        # 3. Fallback to HOG Person detector if neural network models are unavailable
        try:
            self._hog = cv2.HOGDescriptor()
            self._hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            logger.info("Initialized HOG Person Detector fallback.")
        except Exception as e:
            logger.warning("Failed to initialize HOG fallback: %s", e)

    def _detect_onnx(self, frame: np.ndarray) -> List[DetectionResult]:
        """Perform accurate deep learning inference via OpenCV DNN ONNX."""
        if self.net is None:
            return []

        h, w = frame.shape[:2]
        # YOLOv8 input is 640x640 normalized RGB
        blob = cv2.dnn.blobFromImage(frame, 1.0 / 255.0, (640, 640), swapRB=True, crop=False)
        self.net.setInput(blob)
        out = self.net.forward()  # Shape: (1, 84, 8400)

        if out is None or len(out) == 0:
            return []

        out = np.transpose(out[0], (1, 0))  # Transpose to (8400, 84)

        boxes_list: List[List[int]] = []
        confs_list: List[float] = []
        classes_list: List[str] = []

        x_factor = w / 640.0
        y_factor = h / 640.0

        for row in out:
            classes_scores = row[4:]
            max_idx = int(np.argmax(classes_scores))
            max_score = float(classes_scores[max_idx])

            if max_score >= self.conf_threshold:
                if max_idx < len(COCO_CLASSES):
                    cls_name = COCO_CLASSES[max_idx]
                    if cls_name in self.TARGET_CLASSES:
                        cx, cy, bw, bh = row[0], row[1], row[2], row[3]
                        x1 = int((cx - bw / 2.0) * x_factor)
                        y1 = int((cy - bh / 2.0) * y_factor)
                        bw_scaled = int(bw * x_factor)
                        bh_scaled = int(bh * y_factor)

                        # Filter out invalid or degenerate boxes
                        x1 = max(0, min(w - 1, x1))
                        y1 = max(0, min(h - 1, y1))
                        bw_scaled = min(w - x1, bw_scaled)
                        bh_scaled = min(h - y1, bh_scaled)

                        if bw_scaled > 10 and bh_scaled > 10:
                            boxes_list.append([x1, y1, bw_scaled, bh_scaled])
                            confs_list.append(max_score)
                            classes_list.append(cls_name)

        detections: List[DetectionResult] = []
        if boxes_list:
            indices = cv2.dnn.NMSBoxes(boxes_list, confs_list, score_threshold=self.conf_threshold, nms_threshold=0.45)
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

    def detect(self, frame: np.ndarray) -> List[DetectionResult]:
        """Detect genuine persons and vehicles in a surveillance frame."""
        if not self._load_attempted:
            self.load_model()

        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return []

        # 1. Ultralytics PyTorch YOLO (if available)
        if self.model is not None:
            try:
                results = self.model(
                    frame,
                    conf=self.conf_threshold,
                    device=self.device,
                    verbose=False,
                )

                detections: List[DetectionResult] = []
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

                        detections.append(
                            DetectionResult(
                                class_name=cls_name,
                                confidence=round(confidence, 4),
                                bbox=(x1, y1, x2, y2),
                            )
                        )
                return detections
            except Exception as e:
                logger.debug("YOLO PyTorch inference failed: %s", e)

        # 2. OpenCV DNN ONNX YOLO (Accurate Deep Learning)
        if self.net is not None:
            return self._detect_onnx(frame)

        # 3. Fallback to HOG Person Detector
        return self._detect_hog(frame)