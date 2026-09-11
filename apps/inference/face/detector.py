"""Specialist AI Face Detector & Quality Assessor for IBVAP.

Upgraded to use real deep-learning YuNet ONNX model for face localization
and evidence quality assessment with graceful fallback.
"""
import logging
import os
from typing import Optional, Tuple
import cv2
import numpy as np

from .schemas import FaceDetectionResult

logger = logging.getLogger(__name__)

YUNET_DEFAULT_PATHS = [
    os.path.join("models", "face", "face_detection_yunet_2023mar.onnx"),
    os.path.join("models", "face_detection_yunet_2023mar.onnx"),
]


class FaceQualityDetector:
    """Real deep-learning conditional face detector and evidence quality scorer."""

    def __init__(
        self,
        model_path: Optional[str] = None,
        min_face_size_px: int = 24,
        min_quality_score: float = 0.50,
        score_threshold: float = 0.50,
        nms_threshold: float = 0.30,
    ):
        self.min_face_size_px = min_face_size_px
        self.min_quality_score = min_quality_score
        self.score_threshold = score_threshold
        self.nms_threshold = nms_threshold
        self.model_path = model_path or self._find_model_path()
        self.detector: Optional[cv2.FaceDetectorYN] = None
        self.cascade: Optional[cv2.CascadeClassifier] = None
        self.status: str = "UNAVAILABLE"

        self._load_detector()

    def _find_model_path(self) -> Optional[str]:
        """Locate YuNet ONNX model file."""
        for p in YUNET_DEFAULT_PATHS:
            if os.path.exists(p):
                return p
        return None

    def _load_detector(self):
        """Initialize YuNet ONNX detector or fallback to Haar Cascade."""
        if self.model_path and os.path.exists(self.model_path):
            try:
                self.detector = cv2.FaceDetectorYN.create(
                    modelFileName=self.model_path,
                    config="",
                    input_size=(320, 320),
                    score_threshold=self.score_threshold,
                    nms_threshold=self.nms_threshold,
                    top_k=5000,
                )
                self.status = "REAL_MODEL"
                logger.info(f"Loaded YuNet face detector from {self.model_path}")
                return
            except Exception as e:
                logger.warning(f"Failed to load YuNet ONNX model: {e}")

        # Fallback to Haar cascade if YuNet not available
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        if os.path.exists(cascade_path):
            try:
                self.cascade = cv2.CascadeClassifier(cascade_path)
                self.status = "DEGRADED"
                logger.info("Face detector operating in DEGRADED mode using Haar Cascade.")
                return
            except Exception as e:
                logger.warning(f"Failed to load Haar cascade: {e}")

        self.status = "UNAVAILABLE"

    def is_real_model(self) -> bool:
        """Return True only when real deep-learning YuNet detector is active."""
        return self.detector is not None and self.status == "REAL_MODEL"

    def get_status(self) -> str:
        """Return operational status: REAL_MODEL, DEGRADED, or UNAVAILABLE."""
        return self.status

    def detect_and_assess(
        self,
        person_crop: Optional[np.ndarray],
    ) -> FaceDetectionResult:
        """Detect face inside person crop and evaluate evidence quality."""
        if person_crop is None or person_crop.size == 0:
            return FaceDetectionResult()

        h, w = person_crop.shape[:2]
        if h < 48 or w < 24:
            return FaceDetectionResult(explanation="Person crop too small for face analysis")

        if self.detector is not None:
            return self._detect_yunet(person_crop)
        elif self.cascade is not None:
            return self._detect_cascade(person_crop)
        else:
            return FaceDetectionResult(explanation="Face detector UNAVAILABLE")

    def _detect_yunet(self, person_crop: np.ndarray) -> FaceDetectionResult:
        """Perform face detection via YuNet ONNX model."""
        h, w = person_crop.shape[:2]
        try:
            self.detector.setInputSize((w, h))
            retval, faces = self.detector.detect(person_crop)

            if faces is None or len(faces) == 0:
                return FaceDetectionResult(
                    face_detected=False,
                    confidence=0.0,
                    quality_score=0.1,
                    explanation="No face detected by YuNet in person crop",
                )

            # Sort by detection score (15th element in YuNet output)
            best_face = max(faces, key=lambda f: float(f[-1]))
            fx, fy, fw, fh = int(best_face[0]), int(best_face[1]), int(best_face[2]), int(best_face[3])
            conf = round(float(best_face[-1]), 4)

            # Quality metrics
            fx1, fy1 = max(0, fx), max(0, fy)
            fx2, fy2 = min(w, fx + fw), min(h, fy + fh)
            face_crop = person_crop[fy1:fy2, fx1:fx2]

            sharpness = 0.0
            if face_crop.size > 0:
                gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY) if len(face_crop.shape) == 3 else face_crop
                sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())

            sharp_norm = min(1.0, sharpness / 150.0)
            size_norm = min(1.0, (fw * fh) / (64.0 * 64.0))
            quality_score = round(0.4 * conf + 0.3 * sharp_norm + 0.3 * size_norm, 3)
            is_usable = quality_score >= self.min_quality_score and fw >= self.min_face_size_px

            return FaceDetectionResult(
                face_detected=True,
                bbox=(fx1, fy1, fx2, fy2),
                confidence=conf,
                quality_score=quality_score,
                is_usable_evidence=is_usable,
                explanation=f"YuNet face detected ({fw}x{fh}px, quality: {quality_score:.2f}, conf: {conf:.2f})",
            )
        except Exception as e:
            logger.warning(f"YuNet inference error: {e}")
            return FaceDetectionResult(explanation=f"YuNet inference error: {e}")

    def _detect_cascade(self, person_crop: np.ndarray) -> FaceDetectionResult:
        """Degraded detection via OpenCV Haar Cascade."""
        h, w = person_crop.shape[:2]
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
                explanation="No frontal face detected in upper crop region (degraded mode)",
            )

        fx, fy, fw, fh = max(faces, key=lambda f: f[2] * f[3])
        face_crop = gray[fy : fy + fh, fx : fx + fw]

        sharpness = float(cv2.Laplacian(face_crop, cv2.CV_64F).var())
        sharp_norm = min(1.0, sharpness / 150.0)
        size_norm = min(1.0, (fw * fh) / (64.0 * 64.0))

        quality_score = round(0.5 * sharp_norm + 0.5 * size_norm, 3)
        is_usable = quality_score >= self.min_quality_score and fw >= self.min_face_size_px

        return FaceDetectionResult(
            face_detected=True,
            bbox=(int(fx), int(fy), int(fx + fw), int(fy + fh)),
            confidence=0.75,
            quality_score=quality_score,
            is_usable_evidence=is_usable,
            explanation=f"Face detected via Cascade [DEGRADED] ({fw}x{fh}px, quality: {quality_score:.2f})",
        )

