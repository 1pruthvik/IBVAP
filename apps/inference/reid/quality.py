"""Re-ID Quality Gate for evaluating crop validity prior to feature extraction.

Ensures that low-resolution, blurred, or occluded crops do not produce
misleading high-confidence cross-camera associations.
"""
from dataclasses import dataclass
from typing import Optional, Tuple
import numpy as np


@dataclass
class QualityCheckResult:
    """Result of evaluating a crop's visual and spatial quality."""
    is_valid: bool
    quality_score: float  # 0.0 to 1.0
    sharpness_variance: float
    crop_width: int
    crop_height: int
    reason: str


class ReIDQualityGate:
    """Quality gate validating bounding box crops before Re-ID feature extraction."""

    def __init__(
        self,
        min_width: int = 32,
        min_height: int = 64,
        min_sharpness_variance: float = 15.0,
        min_detection_confidence: float = 0.45,
        min_aspect_ratio: float = 0.15,
        max_aspect_ratio: float = 1.2,
    ):
        self.min_width = min_width
        self.min_height = min_height
        self.min_sharpness_variance = min_sharpness_variance
        self.min_detection_confidence = min_detection_confidence
        self.min_aspect_ratio = min_aspect_ratio
        self.max_aspect_ratio = max_aspect_ratio

    def check_quality(
        self,
        frame: Optional[np.ndarray],
        bbox: Tuple[int, int, int, int],
        detection_confidence: float = 1.0,
        tracking_confidence: float = 1.0,
    ) -> QualityCheckResult:
        """Evaluate crop quality against size, blur, aspect ratio, and confidence thresholds."""
        if detection_confidence < self.min_detection_confidence:
            return QualityCheckResult(
                is_valid=False,
                quality_score=0.0,
                sharpness_variance=0.0,
                crop_width=0,
                crop_height=0,
                reason=f"Detection confidence too low ({detection_confidence:.2f} < {self.min_detection_confidence})",
            )

        x1, y1, x2, y2 = bbox
        width = x2 - x1
        height = y2 - y1

        if width < self.min_width or height < self.min_height:
            return QualityCheckResult(
                is_valid=False,
                quality_score=0.1,
                sharpness_variance=0.0,
                crop_width=width,
                crop_height=height,
                reason=f"Crop dimensions too small ({width}x{height} < {self.min_width}x{self.min_height})",
            )

        aspect_ratio = width / max(1, height)
        if aspect_ratio < self.min_aspect_ratio or aspect_ratio > self.max_aspect_ratio:
            return QualityCheckResult(
                is_valid=False,
                quality_score=0.2,
                sharpness_variance=0.0,
                crop_width=width,
                crop_height=height,
                reason=f"Plausible person aspect ratio violated ({aspect_ratio:.2f})",
            )

        if frame is None or frame.size == 0:
            return QualityCheckResult(
                is_valid=False,
                quality_score=0.0,
                sharpness_variance=0.0,
                crop_width=width,
                crop_height=height,
                reason="No video frame data provided",
            )

        # Bounds clipping
        fh, fw = frame.shape[:2]
        cx1, cy1 = max(0, x1), max(0, y1)
        cx2, cy2 = min(fw, x2), min(fh, y2)

        if cx2 <= cx1 or cy2 <= cy1:
            return QualityCheckResult(
                is_valid=False,
                quality_score=0.0,
                sharpness_variance=0.0,
                crop_width=0,
                crop_height=0,
                reason="Bounding box outside frame bounds",
            )

        crop = frame[cy1:cy2, cx1:cx2]

        # Sharpness calculation using Laplacian variance
        sharpness = 0.0
        try:
            import cv2
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        except Exception:
            sharpness = 50.0  # Fallback neutral if cv2 unavailable

        if sharpness < self.min_sharpness_variance:
            return QualityCheckResult(
                is_valid=False,
                quality_score=0.25,
                sharpness_variance=sharpness,
                crop_width=width,
                crop_height=height,
                reason=f"Excessive motion blur or low contrast (sharpness {sharpness:.1f} < {self.min_sharpness_variance})",
            )

        # Composite quality score calculation
        size_norm = min(1.0, (width * height) / (128 * 256))
        sharp_norm = min(1.0, sharpness / 200.0)
        conf_norm = (detection_confidence + tracking_confidence) / 2.0

        quality_score = round(0.4 * size_norm + 0.3 * sharp_norm + 0.3 * conf_norm, 3)

        return QualityCheckResult(
            is_valid=True,
            quality_score=quality_score,
            sharpness_variance=round(sharpness, 2),
            crop_width=width,
            crop_height=height,
            reason="Quality gate passed",
        )
