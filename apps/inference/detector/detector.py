"""YOLO-based Object Detector for IBVAP."""
from typing import List, Optional
import numpy as np
from .schemas import DetectionResult


class ObjectDetector:
    """YOLO Detection Wrapper for real-time edge inference."""

    TARGET_CLASSES = {"person", "car", "truck", "bus", "motorcycle"}

    def __init__(self, model_path: str = "models/yolov8n.pt", conf_threshold: float = 0.5, device: str = "cpu"):
        self.model_path = model_path
        self.conf_threshold = conf_threshold
        self.device = device
        self.model = None

    def load_model(self):
        """Lazy load YOLO model."""
        try:
            from ultralytics import YOLO
            self.model = YOLO(self.model_path)
        except Exception as e:
            # Fallback or stub for environment initialization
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
