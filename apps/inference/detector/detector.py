"""YOLO-based Object Detector for IBVAP."""

import logging
from typing import List, Optional, Union

import numpy as np

from .schemas import DetectionResult

logger = logging.getLogger(__name__)


class ObjectDetector:
    """YOLO Detection Wrapper for real-time edge inference."""

    TARGET_CLASSES = {
        "person",
        "car",
        "truck",
        "bus",
        "motorcycle",
    }

    def __init__(
        self,
        model_path: str = "yolo11n.pt",
        conf_threshold: float = 0.5,
        device: Optional[Union[str, int]] = None,
    ):
        self.model_path = model_path
        self.conf_threshold = conf_threshold

        # Automatically use CUDA when available,
        # otherwise fall back to CPU.
        if device is not None:
            self.device = device
        else:
            try:
                import torch

                self.device = 0 if torch.cuda.is_available() else "cpu"
            except Exception:
                self.device = "cpu"

        self.model = None

    def load_model(self):
        """Lazy load the YOLO model."""
        try:
            from ultralytics import YOLO

            self.model = YOLO(self.model_path)

            logger.info(
                "YOLO model loaded successfully: %s | Device: %s",
                self.model_path,
                self.device,
            )

        except Exception as e:
            logger.exception(
                "Failed to load YOLO model from %s: %s",
                self.model_path,
                e,
            )
            self.model = None

    def detect(self, frame: np.ndarray) -> List[DetectionResult]:
        """
        Detect supported objects in a frame.

        Returns:
            List of DetectionResult objects containing:
            - class_name
            - confidence
            - bbox
        """

        # Load the model automatically if it has not been loaded yet.
        if self.model is None:
            self.load_model()

        # If model loading failed, return no detections.
        if self.model is None:
            return []

        # Validate the input frame.
        if frame is None or not isinstance(frame, np.ndarray):
            logger.warning("Invalid frame supplied to detector.")
            return []

        if frame.size == 0:
            logger.warning("Empty frame supplied to detector.")
            return []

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

                    # Get class name from YOLO model.
                    cls_name = self.model.names[cls_id].lower()

                    # Keep only the classes required by IBVAP.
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

            logger.info(
                "Detection completed: %d supported objects found.",
                len(detections),
            )

            return detections

        except Exception as e:
            logger.exception("YOLO detection failed: %s", e)
            return []