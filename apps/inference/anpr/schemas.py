"""Schemas for Automatic Number Plate Recognition (ANPR) specialist AI."""
from typing import Optional, Tuple
from pydantic import BaseModel, Field


class PlateDetectionResult(BaseModel):
    """Result of vehicle number plate detection and OCR extraction."""
    plate_detected: bool = False
    plate_text: Optional[str] = Field(default=None, description="Alphanumeric vehicle registration number")
    confidence: float = 0.0
    bbox: Optional[Tuple[int, int, int, int]] = Field(default=None, description="[px1, py1, px2, py2] in vehicle crop")
    state_code: Optional[str] = None
    is_valid_format: bool = False
    explanation: str = "No vehicle plate detected"
