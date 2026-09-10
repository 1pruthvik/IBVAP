"""Quality metrics evaluator for evidence snapshots and bounding boxes."""
import math
from typing import Optional, Tuple
import numpy as np
from .schemas import EvidenceCandidate, EvidenceQualityMetrics


def compute_sharpness_variance(crop: Optional[np.ndarray]) -> float:
    """Compute Laplacian variance on an image crop to quantify sharpness."""
    if crop is None or crop.size == 0:
        return 50.0  # Default baseline sharpness

    try:
        import cv2
        if len(crop.shape) == 3:
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        else:
            gray = crop
        val = cv2.Laplacian(gray, cv2.CV_64F).var()
        return float(val)
    except Exception:
        return 50.0


def evaluate_candidate_quality(
    candidate: EvidenceCandidate,
    crop: Optional[np.ndarray] = None,
) -> EvidenceQualityMetrics:
    """Evaluate multidimensional quality metrics for a single camera evidence candidate."""
    x1, y1, x2, y2 = candidate.bbox
    w = max(1, x2 - x1)
    h = max(1, y2 - y1)
    area = w * h

    # 1. Bounding Box Area Score (Higher resolution object = higher score)
    # Ideal area for detail is >= 40,000 px^2 (e.g., 200x200), minimum acceptable is 2,500 px^2 (50x50)
    area_score = min(1.0, math.sqrt(area) / 250.0)

    # 2. Sharpness Score
    sharpness_var = candidate.sharpness_variance
    if sharpness_var is None and crop is not None:
        sharpness_var = compute_sharpness_variance(crop)
    elif sharpness_var is None:
        sharpness_var = 50.0

    # Map variance [0, 500+] to [0, 1] with sigmoid or log curve
    sharpness_score = min(1.0, max(0.1, math.log1p(sharpness_var) / 6.0))

    # 3. Detection Confidence Score
    conf_score = candidate.detection_confidence

    # 4. Aspect Ratio Plausibility for standing person (~1:2 to 1:3 ratio)
    aspect_ratio = float(w) / float(h)
    if 0.25 <= aspect_ratio <= 0.8:
        aspect_score = 1.0
    else:
        aspect_score = max(0.3, 1.0 - abs(aspect_ratio - 0.45))

    # 5. Edge Margin Score (Detect if object is clipped at screen borders)
    margin = 5
    is_clipped = (
        x1 <= margin or y1 <= margin or
        x2 >= (candidate.frame_width - margin) or
        y2 >= (candidate.frame_height - margin)
    )
    edge_score = 0.5 if is_clipped else 1.0

    # Weighted Overall Quality Score
    # Area (30%), Sharpness (25%), Detection Confidence (25%), Edge (10%), Aspect (10%)
    overall = (
        area_score * 0.30 +
        sharpness_score * 0.25 +
        conf_score * 0.25 +
        edge_score * 0.10 +
        aspect_score * 0.10
    )
    overall = round(min(1.0, max(0.0, overall)), 3)

    return EvidenceQualityMetrics(
        bbox_area_score=round(area_score, 3),
        sharpness_score=round(sharpness_score, 3),
        detection_conf_score=round(conf_score, 3),
        aspect_ratio_score=round(aspect_score, 3),
        edge_margin_score=round(edge_score, 3),
        overall_quality=overall,
    )
