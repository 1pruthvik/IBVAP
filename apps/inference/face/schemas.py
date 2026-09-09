"""Face detection and quality assessment schemas for IBVAP specialist AI."""
from typing import Optional, Tuple
from pydantic import BaseModel, Field


class FaceDetectionResult(BaseModel):
    """Result of conditional face detection on a person crop."""
    face_detected: bool = False
    bbox: Optional[Tuple[int, int, int, int]] = Field(
        default=None, description="[fx1, fy1, fx2, fy2] relative to crop"
    )
    confidence: float = 0.0
    quality_score: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Sharpness, size, and frontal pose score"
    )
    is_usable_evidence: bool = False
    explanation: str = "No face detected"
