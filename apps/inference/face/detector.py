"""Specialist AI Face Detector & Quality Assessor for IBVAP.

Invoked conditionally on person crops passing Re-ID quality threshold.
"""
import os
from typing import Optional, Tuple
import cv2
import numpy as np

from .schemas import FaceDetectionResult


class FaceQualityDetector:
    """Lightweight conditional face detector and evidence quality scorer."""

    def __init__(self, min_face_size_px: int = 24, min_quality_score: float = 0.50):
        self.min_face_size_px = min_face_size_px
        self.min_quality_score = min_quality_score
        
        # Load OpenCV face cascade
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        if os.path.exists(cascade_path):
            self.cascade = cv2.CascadeClassifier(cascade_path)
        else:
            self.cascade = None

    def detect_and_assess(
        self,
        person_crop: Optional[np.ndarray],
    ) -> FaceDetectionResult:
        """Detect face inside upper third of person crop and evaluate quality."""
        if person_crop is None or person_crop.size == 0:
            return FaceDetectionResult()

        h, w = person_crop.shape[:2]
        if h < 48 or w < 24:
            return FaceDetectionResult(explanation="Person crop too small for face analysis")

        if self.cascade is None:
            return FaceDetectionResult()

        # Focus search on upper 45% of person crop (head region)
        head_region = person_crop[: int(h * 0.45), :]
        if head_region.size == 0:
            return FaceDetectionResult()

        gray = cv2.cvtColor(head_region, cv2.COLOR_BGR2GRAY)
        faces = self.cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=4,
            minSize=(self.min_face_size_px, self.min_face_size_px),
        )

        if len(faces) == 0:
            return FaceDetectionResult(
                face_detected=False,
                confidence=0.0,
                quality_score=0.1,
                explanation="No frontal face detected in upper crop region",
            )

        # Take largest detected face
        fx, fy, fw, fh = max(faces, key=lambda f: f[2] * f[3])
        face_crop = gray[fy : fy + fh, fx : fx + fw]

        # Calculate sharpness via Laplacian variance
        sharpness = float(cv2.Laplacian(face_crop, cv2.CV_64F).var())
        sharp_norm = min(1.0, sharpness / 150.0)
        size_norm = min(1.0, (fw * fh) / (64.0 * 64.0))

        quality_score = round(0.5 * sharp_norm + 0.5 * size_norm, 3)
        is_usable = quality_score >= self.min_quality_score and fw >= self.min_face_size_px

        return FaceDetectionResult(
            face_detected=True,
            bbox=(int(fx), int(fy), int(fx + fw), int(fy + fh)),
            confidence=0.88,
            quality_score=quality_score,
            is_usable_evidence=is_usable,
            explanation=f"Face detected ({fw}x{fh}px, quality: {quality_score:.2f}, sharpness: {sharpness:.1f})",
        )
