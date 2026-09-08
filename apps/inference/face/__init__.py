"""Face detection and quality assessment specialist AI module for IBVAP."""
from .schemas import FaceDetectionResult
from .detector import FaceQualityDetector

__all__ = [
    "FaceDetectionResult",
    "FaceQualityDetector",
]
