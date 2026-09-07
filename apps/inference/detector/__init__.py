"""Object Detection module for IBVAP."""
from .detector import ObjectDetector
from .schemas import DetectionResult

__all__ = ["ObjectDetector", "DetectionResult"]
