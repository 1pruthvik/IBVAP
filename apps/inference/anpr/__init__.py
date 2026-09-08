"""Automatic Number Plate Recognition (ANPR) specialist AI module for IBVAP."""
from .schemas import PlateDetectionResult
from .detector import AutomaticNumberPlateRecognizer

__all__ = [
    "PlateDetectionResult",
    "AutomaticNumberPlateRecognizer",
]
