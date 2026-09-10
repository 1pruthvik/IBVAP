"""YOLO & OpenCV Multi-Modal Object Detector for IBVAP."""

import logging
import cv2
from typing import List, Optional, Union

import numpy as np

from .schemas import DetectionResult

logger = logging.getLogger(__name__)


class ObjectDetector:
    """Multi-Modal Object Detector with YOLOv11/v8 + OpenCV HOG/MOG2 fallbacks."""

    TARGET_CLASSES = {
        "person",
        "car",
        "truck",
        "bus",
        "motorcycle",
        "vehicle",
    }

    def __init__(
        self,
        model_path: str = "yolo11n.pt",
        conf_threshold: float = 0.35,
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
        self._yolo_failed = False

        # OpenCV HOG Pedestrian Detector
        try:
            self.hog = cv2.HOGDescriptor()
            self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        except Exception:
            self.hog = None

        # OpenCV MOG2 Motion/Vehicle Contour Detector
        try:
            self.subtractor = cv2.createBackgroundSubtractorMOG2(
                history=120, varThreshold=25, detectShadows=True
            )
        except Exception:
            self.subtractor = None

        self._frame_count = 0

    def load_model(self):
        """Lazy load the YOLO model if ultralytics is available."""
        if self._yolo_failed:
            return
        try:
            from ultralytics import YOLO

            self.model = YOLO(self.model_path)
            logger.info("YOLO model loaded: %s | Device: %s", self.model_path, self.device)
        except Exception as e:
            logger.info("YOLO not available (%s), operating in high-speed OpenCV vision mode.", e)
            self.model = None
            self._yolo_failed = True

    def detect(self, frame: np.ndarray) -> List[DetectionResult]:
        """
        Detect people and vehicles in a frame using YOLO or multi-modal OpenCV vision.
        """
        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return []

        self._frame_count += 1
        detections: List[DetectionResult] = []

        # 1. Try YOLO first if available
        if self.model is None and not self._yolo_failed:
            self.load_model()

        if self.model is not None:
            try:
                results = self.model(
                    frame,
                    conf=self.conf_threshold,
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
                        conf = float(box.conf[0])
                        detections.append(
                            DetectionResult(
                                class_name=cls_name,
                                confidence=round(conf, 4),
                                bbox=(x1, y1, x2, y2),
                            )
                        )
                if detections:
                    return detections
            except Exception as e:
                logger.warning("YOLO detection error: %s", e)

        # 2. High-Speed Multi-Scale OpenCV Vision Fallback (People & Vehicles)
        h, w = frame.shape[:2]
        boxes_raw = []
        confs_raw = []
        classes_raw = []

        # A. HOG Full-Body Pedestrian Detector
        if self.hog is not None:
            try:
                # Downscale for rapid processing if 1080p+
                scale_factor = 1.0
                proc_frame = frame
                if w > 960:
                    scale_factor = 960.0 / w
                    proc_frame = cv2.resize(frame, (960, int(h * scale_factor)))

                rects, weights = self.hog.detectMultiScale(
                    proc_frame, winStride=(8, 8), padding=(8, 8), scale=1.05
                )
                for (rx, ry, rw, rh), wt in zip(rects, weights):
                    score = float(wt[0]) if hasattr(wt, "__iter__") else float(wt)
                    conf = min(0.98, max(0.55, 0.65 + score * 0.15))
                    if scale_factor != 1.0:
                        x1 = int(rx / scale_factor)
                        y1 = int(ry / scale_factor)
                        x2 = int((rx + rw) / scale_factor)
                        y2 = int((ry + rh) / scale_factor)
                    else:
                        x1, y1, x2, y2 = int(rx), int(ry), int(rx + rw), int(ry + rh)
                    boxes_raw.append([x1, y1, x2 - x1, y2 - y1])
                    confs_raw.append(conf)
                    classes_raw.append("person")
            except Exception:
                pass

        # B. MOG2 Motion & Contour Segmenter (Vehicles & Pedestrians)
        if self.subtractor is not None:
            try:
                fg = self.subtractor.apply(frame)
                if self._frame_count > 3:
                    _, thresh = cv2.threshold(fg, 200, 255, cv2.THRESH_BINARY)
                    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
                    thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
                    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                    min_area = max(250, int((w * h) * 0.001))
                    max_area = int((w * h) * 0.75)

                    for c in contours:
                        area = cv2.contourArea(c)
                        if min_area < area < max_area:
                            bx, by, bw, bh = cv2.boundingRect(c)
                            aspect = float(bh) / max(1.0, float(bw))
                            if aspect > 1.2:
                                cls_name = "person"
                                conf = min(0.92, 0.68 + (area / 15000.0))
                            elif bw > 1.25 * bh:
                                cls_name = "truck" if area > 8000 else "car"
                                conf = min(0.94, 0.72 + (area / 15000.0))
                            else:
                                cls_name = "person"
                                conf = 0.72
                            boxes_raw.append([bx, by, bw, bh])
                            confs_raw.append(conf)
                            classes_raw.append(cls_name)
            except Exception:
                pass

        # C. Non-Maximum Suppression (NMS)
        if boxes_raw:
            try:
                indices = cv2.dnn.NMSBoxes(boxes_raw, confs_raw, 0.35, 0.45)
                if len(indices) > 0:
                    for i in indices.flatten():
                        bx, by, bw, bh = boxes_raw[i]
                        x1 = max(0, bx)
                        y1 = max(0, by)
                        x2 = min(w, bx + bw)
                        y2 = min(h, by + bh)
                        detections.append(
                            DetectionResult(
                                class_name=classes_raw[i],
                                confidence=round(confs_raw[i], 3),
                                bbox=(x1, y1, x2, y2),
                            )
                        )
            except Exception:
                for b, conf, cls_n in zip(boxes_raw[:8], confs_raw[:8], classes_raw[:8]):
                    bx, by, bw, bh = b
                    detections.append(
                        DetectionResult(
                            class_name=cls_n,
                            confidence=round(conf, 3),
                            bbox=(max(0, bx), max(0, by), min(w, bx + bw), min(h, by + bh)),
                        )
                    )

        return detections