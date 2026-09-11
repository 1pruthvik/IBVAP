"""Specialist AI License Plate Detector & ANPR Module for IBVAP.

Invoked conditionally on vehicle tracks approaching restricted border sectors.
Zero fake outputs: Plate text is ONLY extracted from real OCR inference.
"""
import logging
import re
from typing import Optional, Tuple
import cv2
import numpy as np

from .schemas import PlateDetectionResult
from .anpr_reader import ANPRReader

logger = logging.getLogger(__name__)

INDIAN_STATE_CODES = {
    "AN", "AP", "AR", "AS", "BR", "CH", "CG", "DD", "DL", "DN", "GA", "GJ",
    "HP", "HR", "JH", "JK", "KA", "KL", "LA", "LD", "MH", "ML", "MN", "MP",
    "MZ", "NL", "OD", "PB", "PY", "RJ", "SK", "TN", "TR", "TS", "UK", "UP", "WB"
}


class AutomaticNumberPlateRecognizer:
    """Detects and extracts registration plates from vehicle crops using real OCR."""

    def __init__(
        self,
        min_plate_area: int = 400,
        max_plate_area: int = 50000,
        ocr_reader: Optional[ANPRReader] = None,
        auto_load: bool = True,
    ):
        self.min_plate_area = min_plate_area
        self.max_plate_area = max_plate_area
        # Standard Indian license plate pattern (e.g. PB08AB1234, DL01C4567, JK02A9999)
        self.plate_regex = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$")
        self.reader = ocr_reader or ANPRReader(auto_load=auto_load)

    def is_real_model(self) -> bool:
        """Return True only if underlying OCR engine has real weights loaded."""
        return self.reader.is_real_model() if self.reader else False

    def get_status(self) -> str:
        """Return operational status: REAL_MODEL, DEGRADED, or UNAVAILABLE."""
        return self.reader.get_status() if self.reader else "UNAVAILABLE"

    def detect_and_read(
        self,
        vehicle_crop: Optional[np.ndarray],
        track_id: Optional[str] = None,
    ) -> PlateDetectionResult:
        """Localize plate rectangle and read alphanumeric registration text via OCR."""
        if vehicle_crop is None or vehicle_crop.size == 0:
            return PlateDetectionResult()

        vh, vw = vehicle_crop.shape[:2]
        if vh < 60 or vw < 80:
            return PlateDetectionResult(explanation="Vehicle crop too small for plate recognition")

        # Focus search on lower 60% of vehicle crop (bumper/trunk/grille area)
        roi_y_start = int(vh * 0.4)
        roi = vehicle_crop[roi_y_start:, :]
        roi_h, roi_w = roi.shape[:2]

        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        blur = cv2.bilateralFilter(gray, 11, 17, 17)
        edges = cv2.Canny(blur, 30, 200)

        contours, _ = cv2.findContours(edges.copy(), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:10]

        plate_bbox = None

        for c in contours:
            area = cv2.contourArea(c)
            if area < self.min_plate_area or area > self.max_plate_area:
                continue

            peri = cv2.arcLength(c, True)
            approx = cv2.approxPolyDP(c, 0.02 * peri, True)

            x, y, w, h = cv2.boundingRect(c)
            aspect_ratio = w / float(max(1, h))

            # License plate aspect ratio typically between 1.8 and 6.0
            if 1.8 <= aspect_ratio <= 6.0 and len(approx) in [4, 5, 6, 7, 8]:
                plate_bbox = (int(x), int(y + roi_y_start), int(x + w), int(y + h + roi_y_start))
                break

        # If contour plate localization didn't isolate candidate, use lower-central vehicle ROI
        if plate_bbox is None:
            # Fallback ROI: lower 45% central 70% width
            x1, x2 = int(vw * 0.15), int(vw * 0.85)
            y1, y2 = int(vh * 0.50), int(vh * 0.95)
            candidate_crop = vehicle_crop[y1:y2, x1:x2]
            plate_bbox = (x1, y1, x2, y2)
        else:
            px1, py1, px2, py2 = plate_bbox
            candidate_crop = vehicle_crop[py1:py2, px1:px2]

        if candidate_crop is None or candidate_crop.size == 0:
            return PlateDetectionResult(
                plate_detected=False,
                explanation="No plate candidate localized on vehicle",
            )

        # Real OCR inference
        plate_text, confidence, status = self.reader.read_plate(vehicle_crop, track_id=track_id)

        if not plate_text or confidence < 0.30:
            return PlateDetectionResult(
                plate_detected=False,
                bbox=plate_bbox,
                confidence=0.0,
                explanation="Plate candidate localized but no legible OCR text recognized",
            )

        # Indian state code parsing & validation
        state_code = plate_text[:2] if len(plate_text) >= 2 else None
        is_valid_state = state_code in INDIAN_STATE_CODES if state_code else False
        is_valid_format = bool(self.plate_regex.match(plate_text)) or is_valid_state

        return PlateDetectionResult(
            plate_detected=True,
            plate_text=plate_text,
            confidence=round(confidence, 4),
            bbox=plate_bbox,
            state_code=state_code if is_valid_state else None,
            is_valid_format=is_valid_format,
            explanation=f"Plate recognized [{status}]: {plate_text} (conf: {confidence:.2f})",
        )

