"""Automatic Number Plate Recognition (ANPR) specialist AI module for IBVAP."""
from .schemas import PlateDetectionResult
from .detector import AutomaticNumberPlateRecognizer
from .anpr_reader import ANPRReader

__all__ = [
    "PlateDetectionResult",
    "AutomaticNumberPlateRecognizer",
    "ANPRReader",
]
