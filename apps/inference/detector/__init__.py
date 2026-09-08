"""Object Detection and Specialist Trigger module for IBVAP."""
from .detector import ObjectDetector
from .schemas import DetectionResult
from .triggers import (
    CropQualityGate,
    SpecialistTriggerRouter,
    PersonSpecialistResult,
    VehicleSpecialistResult,
    QualityAssessment,
)

__all__ = [
    "ObjectDetector",
    "DetectionResult",
    "CropQualityGate",
    "SpecialistTriggerRouter",
    "PersonSpecialistResult",
    "VehicleSpecialistResult",
    "QualityAssessment",
]
