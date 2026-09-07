"""Detection output schemas conforming to IBVAP Data Contract."""
from typing import List, Tuple
from pydantic import BaseModel, Field


class DetectionResult(BaseModel):
    """Standard detection object as defined in Section 7 of IBVAP specification."""
    class_name: str = Field(..., description="Normalized class name: person, car, truck, bus, motorcycle")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence score")
    bbox: Tuple[int, int, int, int] = Field(..., description="Bounding box [x1, y1, x2, y2]")
