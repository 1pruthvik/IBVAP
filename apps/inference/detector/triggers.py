"""Conditional Specialist-AI Trigger Engine for IBVAP.

Routes detected and tracked objects to specialized downstream models:
- Person -> Face & Re-ID Specialist
- Vehicle -> ANPR (Automatic Number Plate Recognition) Specialist
Includes strict crop quality gates and graceful error handling.
"""
import logging
from typing import Dict, List, Optional, Tuple, Union
import cv2
import numpy as np
from pydantic import BaseModel, Field

from apps.inference.face import FaceVerifier
from apps.inference.anpr import ANPRReader
from apps.inference.tracker import TrackObject

logger = logging.getLogger(__name__)


class QualityAssessment(BaseModel):
    """Result of crop quality evaluation."""
    is_usable: bool
    score: float = Field(..., ge=0.0, le=1.0)
    reason: str


class PersonSpecialistResult(BaseModel):
    """Output from conditional Person -> Face/Re-ID trigger."""
    track_id: str
    status: str = Field(..., description="TRIGGERED, FACE_NOT_USABLE, or ERROR")
    quality_score: float = Field(..., ge=0.0, le=1.0)
    embedding: Optional[List[float]] = None
    association_label: str = Field(
        default="Possible same-person association",
        description="Probabilistic association label, never claiming confirmed identity"
    )


class VehicleSpecialistResult(BaseModel):
    """Output from conditional Vehicle -> ANPR trigger."""
    track_id: str
    status: str = Field(..., description="ANPR_CONFIRMED, ANPR_UNCERTAIN, or ERROR")
    quality_score: float = Field(..., ge=0.0, le=1.0)
    plate_text: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class CropQualityGate:
    """Evaluates crop sharpness, size, and contrast before triggering heavy AI models."""

    def __init__(
        self,
        min_width: int = 30,
        min_height: int = 30,
        min_blur_variance: float = 25.0,
        min_contrast: float = 12.0,
    ):
        self.min_width = min_width
        self.min_height = min_height
        self.min_blur_variance = min_blur_variance
        self.min_contrast = min_contrast

    def evaluate(self, crop: Optional[np.ndarray]) -> QualityAssessment:
        """Evaluate if an image crop is sharp, large, and contrasty enough for specialist AI."""
        if crop is None or crop.size == 0:
            return QualityAssessment(is_usable=False, score=0.0, reason="EMPTY_CROP")

        h, w = crop.shape[:2]
        if w < self.min_width or h < self.min_height:
            return QualityAssessment(
                is_usable=False,
                score=round(min(w / float(self.min_width), h / float(self.min_height)) * 0.5, 4),
                reason="TOO_SMALL"
            )

        # Convert to grayscale for contrast and sharpness calculation
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if len(crop.shape) == 3 else crop

        # Contrast check (standard deviation of pixel intensity)
        contrast = float(np.std(gray))
        if contrast < self.min_contrast:
            return QualityAssessment(
                is_usable=False,
                score=round(min(1.0, contrast / 50.0) * 0.5, 4),
                reason="LOW_CONTRAST"
            )

        # Blur check via Laplacian variance
        blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if blur_var < self.min_blur_variance:
            return QualityAssessment(
                is_usable=False,
                score=round(min(1.0, blur_var / 100.0) * 0.6, 4),
                reason="BLURRY"
            )

        # Usable quality score normalized between 0.6 and 1.0
        quality_score = min(1.0, max(0.6, round(0.6 + (blur_var / 500.0) * 0.4, 4)))
        return QualityAssessment(is_usable=True, score=quality_score, reason="USABLE")


class SpecialistTriggerRouter:
    """Orchestrates conditional dispatch from detected/tracked targets to Specialist AI."""

    def __init__(
        self,
        face_verifier: Optional[FaceVerifier] = None,
        anpr_reader: Optional[ANPRReader] = None,
        quality_gate: Optional[CropQualityGate] = None,
    ):
        self.face_verifier = face_verifier or FaceVerifier()
        self.anpr_reader = anpr_reader or ANPRReader()
        self.quality_gate = quality_gate or CropQualityGate()

    @staticmethod
    def safe_crop(frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> Optional[np.ndarray]:
        """Safely extract bounding box crop clipped to frame boundaries."""
        if frame is None or frame.size == 0:
            return None

        h, w = frame.shape[:2]
        x1, y1, x2, y2 = bbox

        # If completely outside frame boundaries or invalid coordinates
        if x1 >= w or y1 >= h or x2 <= 0 or y2 <= 0 or x2 <= x1 or y2 <= y1:
            return None

        # Clip coordinates within image bounds
        x1_clipped = max(0, min(w, x1))
        y1_clipped = max(0, min(h, y1))
        x2_clipped = max(0, min(w, x2))
        y2_clipped = max(0, min(h, y2))

        if x2_clipped <= x1_clipped or y2_clipped <= y1_clipped:
            return None

        return frame[y1_clipped:y2_clipped, x1_clipped:x2_clipped].copy()

    def route_person(
        self,
        frame: np.ndarray,
        bbox: Tuple[int, int, int, int],
        track_id: str,
    ) -> PersonSpecialistResult:
        """Conditionally route person to Face / Re-ID specialist."""
        try:
            crop = self.safe_crop(frame, bbox)
            quality = self.quality_gate.evaluate(crop)

            if not quality.is_usable:
                return PersonSpecialistResult(
                    track_id=track_id,
                    status="FACE_NOT_USABLE",
                    quality_score=quality.score,
                    embedding=None,
                    association_label="FACE_NOT_USABLE"
                )

            # Quality passed: extract face/appearance embedding
            embedding = self.face_verifier.extract_face_embedding(crop)
            if embedding is None:
                return PersonSpecialistResult(
                    track_id=track_id,
                    status="FACE_NOT_USABLE",
                    quality_score=quality.score,
                    embedding=None,
                    association_label="FACE_NOT_USABLE"
                )

            return PersonSpecialistResult(
                track_id=track_id,
                status="TRIGGERED",
                quality_score=quality.score,
                embedding=embedding.tolist(),
                association_label="Possible same-person association"
            )

        except Exception as e:
            logger.error(f"Person trigger failed for track {track_id}: {e}")
            return PersonSpecialistResult(
                track_id=track_id,
                status="ERROR",
                quality_score=0.0,
                embedding=None,
                association_label="FACE_NOT_USABLE"
            )

    def route_vehicle(
        self,
        frame: np.ndarray,
        bbox: Tuple[int, int, int, int],
        track_id: str,
    ) -> VehicleSpecialistResult:
        """Conditionally route vehicle to ANPR specialist."""
        try:
            crop = self.safe_crop(frame, bbox)
            quality = self.quality_gate.evaluate(crop)

            if not quality.is_usable:
                return VehicleSpecialistResult(
                    track_id=track_id,
                    status="ANPR_UNCERTAIN",
                    quality_score=quality.score,
                    plate_text="",
                    confidence=0.0
                )

            # Quality passed: invoke ANPR reader
            plate_text, conf, status = self.anpr_reader.read_plate(crop, track_id=track_id)

            return VehicleSpecialistResult(
                track_id=track_id,
                status=status,
                quality_score=quality.score,
                plate_text=plate_text,
                confidence=conf
            )

        except Exception as e:
            logger.error(f"Vehicle ANPR trigger failed for track {track_id}: {e}")
            return VehicleSpecialistResult(
                track_id=track_id,
                status="ERROR",
                quality_score=0.0,
                plate_text="",
                confidence=0.0
            )

    def process_track(
        self, frame: np.ndarray, track: TrackObject
    ) -> Optional[Union[PersonSpecialistResult, VehicleSpecialistResult]]:
        """Dispatcher routing a TrackObject based on object_type."""
        obj_type = track.object_type.lower()
        if obj_type == "person":
            return self.route_person(frame, track.bbox, track.track_id)
        elif obj_type in {"car", "truck", "bus", "motorcycle", "vehicle"}:
            return self.route_vehicle(frame, track.bbox, track.track_id)
        return None
