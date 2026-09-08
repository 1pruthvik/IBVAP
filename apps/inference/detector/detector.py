"""YOLO-based Object Detector for IBVAP."""
import logging
from typing import List, Optional, Union
import numpy as np
from .schemas import DetectionResult

logger = logging.getLogger(__name__)


class ObjectDetector:
    """YOLO Detection Wrapper for real-time edge inference."""

    TARGET_CLASSES = {"person", "car", "truck", "bus", "motorcycle"}

    def __init__(
        self,
        model_path: str = "yolo11n.pt",
        conf_threshold: float = 0.5,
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

    def load_model(self):
        """Lazy load YOLO model."""
        try:
            from ultralytics import YOLO
            self.model = YOLO(self.model_path)
        except Exception as e:
            logger.exception("Failed to load YOLO model from %s: %s", self.model_path, e)
            self.model = None

    def detect(self, frame: np.ndarray) -> List[DetectionResult]:
        """Accepts a frame and returns a list of DetectionResult objects."""
        if self.model is None:
            return []
        
        results = self.model(frame, conf=self.conf_threshold, device=self.device, verbose=False)
        detections: List[DetectionResult] = []
        
        for r in results:
            boxes = r.boxes
            for box in boxes:
                cls_id = int(box.cls[0])
                cls_name = self.model.names[cls_id].lower()
                
                if cls_name in self.TARGET_CLASSES:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    conf = float(box.conf[0])
                    detections.append(
                        DetectionResult(
                            class_name=cls_name,
                            confidence=round(conf, 4),
                            bbox=(x1, y1, x2, y2)
                        )
                    )
        return detections
