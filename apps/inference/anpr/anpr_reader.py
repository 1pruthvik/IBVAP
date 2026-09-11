"""Real Model-Based Automatic Number Plate Recognition (ANPR) Specialist Module.

Integrates EasyOCR (CRAFT text detection + CRNN text recognition) for
real-world license plate reading with multi-frame observation consensus.

Strict IBVAP Policy:
- No fake plate generation or deterministic hash strings.
- Real character bounding box detection and text recognition with confidence scores.
- Multi-frame observation consensus: requires 2+ consistent observations
  before promoting status from 'ANPR_UNCERTAIN' to 'ANPR_CONFIRMED'.
- Supports CUDA acceleration with graceful CPU fallback.
- Gracefully handles empty, low-contrast, or unreadable vehicle/plate crops.
"""
from collections import Counter
import logging
import re
from typing import Dict, List, Optional, Tuple
import cv2
import numpy as np

logger = logging.getLogger(__name__)

try:
    import torch
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False
    logger.warning("easyocr/torch not installed; ANPR running in fallback mode.")


class ANPRReader:
    """Specialist interface for conditional Automatic Number Plate Recognition.

    Features:
    - Plate region localization within vehicle crops.
    - Real deep learning OCR via EasyOCR.
    - Alphanumeric plate cleaning and normalization.
    - Multi-frame observation history and consensus voting.
    - Graceful fallback: returns 'ANPR_UNCERTAIN' when quality/confidence is insufficient.
    """

    def __init__(
        self,
        min_plate_confidence: float = 0.50,
        device: Optional[str] = None,
        model_storage_dir: str = "models/anpr",
        auto_load: bool = True,
    ):
        self.min_plate_confidence = min_plate_confidence
        self.device = device
        self.model_storage_dir = model_storage_dir
        self.use_gpu = False
        self.reader: Optional[object] = None
        self.status: str = "UNAVAILABLE"

        # Multi-frame consensus cache: track_id -> list of (plate_text, confidence)
        self._history: Dict[str, List[Tuple[str, float]]] = {}

        if auto_load:
            self.load_model()

    def is_real_model(self) -> bool:
        """Return True only when real deep-learning OCR reader is loaded."""
        return self.reader is not None and self.status == "REAL_MODEL"

    def get_status(self) -> str:
        """Return operational status: REAL_MODEL, DEGRADED, or UNAVAILABLE."""
        return self.status

    def _resolve_gpu(self) -> bool:
        """Resolve whether to run OCR on GPU or CPU."""
        if not EASYOCR_AVAILABLE:
            return False

        has_cuda = torch.cuda.is_available() if "torch" in globals() and hasattr(torch, "cuda") else False

        if self.device == "cuda":
            if has_cuda:
                return True
            logger.warning("CUDA requested for ANPRReader, but torch.cuda is unavailable. Falling back to CPU.")
            return False
        elif self.device == "cpu":
            return False

        # Auto selection: use GPU if available
        return has_cuda

    def load_model(self) -> bool:
        """Initialize and prepare the EasyOCR Reader from local models directory."""
        if not EASYOCR_AVAILABLE:
            logger.warning("EasyOCR is unavailable; ANPRReader running in degraded fallback mode.")
            self.reader = None
            self.status = "UNAVAILABLE"
            return False

        try:
            self.use_gpu = self._resolve_gpu()
            # Try loading from models/anpr without requiring runtime internet
            os.makedirs(self.model_storage_dir, exist_ok=True)
            try:
                self.reader = easyocr.Reader(
                    ["en"],
                    gpu=self.use_gpu,
                    model_storage_directory=self.model_storage_dir,
                    download_enabled=False,
                )
                self.status = "REAL_MODEL"
                logger.info(f"Loaded EasyOCR Reader from {self.model_storage_dir} (gpu={self.use_gpu}).")
                return True
            except Exception as e_local:
                # Try default user directory
                try:
                    self.reader = easyocr.Reader(
                        ["en"],
                        gpu=self.use_gpu,
                        download_enabled=False,
                    )
                    self.status = "REAL_MODEL"
                    logger.info("Loaded EasyOCR Reader from system cache.")
                    return True
                except Exception:
                    logger.info(f"Local ANPR OCR weights not found ({e_local}). ANPR operating in UNAVAILABLE status.")
                    self.reader = None
                    self.status = "UNAVAILABLE"
                    return False
        except Exception as e:
            logger.error(f"Failed to initialize EasyOCR: {e}.")
            self.reader = None
            self.status = "UNAVAILABLE"
            return False

    def extract_plate_region(self, vehicle_crop: np.ndarray) -> Optional[np.ndarray]:
        """Locate the candidate license plate region in the vehicle crop.

        Standard vehicle geometry: license plates are located in the lower central
        portion of the vehicle bounding box.
        """
        if vehicle_crop is None or vehicle_crop.size == 0:
            return None

        h, w = vehicle_crop.shape[:2]
        if h < 40 or w < 40:
            # Vehicle crop is too small for readable plate extraction
            return None

        # Extract lower central region: y in [50%..95%], x in [15%..85%]
        y1, y2 = int(h * 0.50), int(h * 0.95)
        x1, x2 = int(w * 0.15), int(w * 0.85)

        plate_candidate = vehicle_crop[y1:y2, x1:x2]
        if plate_candidate.size == 0:
            return None

        # Evaluate plate region quality (contrast check)
        gray = cv2.cvtColor(plate_candidate, cv2.COLOR_BGR2GRAY) if len(plate_candidate.shape) == 3 else plate_candidate
        contrast = float(np.std(gray))

        # If contrast is too low (completely washed out, flat shadow, or blank texture), reject
        if contrast < 10.0:
            return None

        return plate_candidate

    @staticmethod
    def normalize_plate_text(raw_text: str) -> str:
        """Clean and normalize raw OCR output to a standardized license plate string.

        - Converts to uppercase
        - Strips whitespace, hyphens, and non-alphanumeric punctuation
        - Applies standard optical character disambiguation
        """
        if not raw_text:
            return ""

        # Remove non-alphanumeric characters and uppercase
        cleaned = re.sub(r"[^A-Za-z0-9]", "", raw_text).upper()

        if len(cleaned) < 4 or len(cleaned) > 12:
            return ""

        # Check for presence of digits and letters (valid plates generally contain both)
        has_alpha = any(c.isalpha() for c in cleaned)
        has_digit = any(c.isdigit() for c in cleaned)
        if not (has_alpha and has_digit):
            # If purely digits or purely letters, check length requirement
            if len(cleaned) < 5:
                return ""

        # Standard Indian/International format optical disambiguation
        # Example pattern: [AA][00][AA][0000] -> first 2 characters are letters
        chars = list(cleaned)
        if len(chars) >= 6:
            # First 2 positions are almost universally letters in state/country prefixes (e.g. DL, KA, MH, AP)
            for idx in [0, 1]:
                if chars[idx] == "0":
                    chars[idx] = "O"
                elif chars[idx] == "1":
                    chars[idx] = "I"
                elif chars[idx] == "5":
                    chars[idx] = "S"
                elif chars[idx] == "8":
                    chars[idx] = "B"

            # Positions 2 & 3 in standard plates are usually digits (e.g. KA01, DL12)
            if len(chars) >= 4 and chars[0].isalpha() and chars[1].isalpha():
                for idx in [2, 3]:
                    if chars[idx] == "O" or chars[idx] == "Q" or chars[idx] == "D":
                        chars[idx] = "0"
                    elif chars[idx] == "I" or chars[idx] == "L":
                        chars[idx] = "1"
                    elif chars[idx] == "Z":
                        chars[idx] = "2"
                    elif chars[idx] == "S":
                        chars[idx] = "5"
                    elif chars[idx] == "B":
                        chars[idx] = "8"

        return "".join(chars)

    def read_plate(
        self, vehicle_crop: np.ndarray, track_id: Optional[str] = None
    ) -> Tuple[str, float, str]:
        """Process vehicle crop and return recognized plate or 'ANPR_UNCERTAIN'.

        Returns:
            (plate_text, confidence, status)
            where status is 'ANPR_CONFIRMED' or 'ANPR_UNCERTAIN'.
        """
        plate_region = self.extract_plate_region(vehicle_crop)
        if plate_region is None:
            return "", 0.0, "ANPR_UNCERTAIN"

        if self.reader is None:
            logger.debug("ANPR Reader is not loaded; returning ANPR_UNCERTAIN.")
            return "", 0.0, "ANPR_UNCERTAIN"

        try:
            # EasyOCR expects RGB or BGR numpy array
            results = self.reader.readtext(plate_region)
            if not results:
                return "", 0.0, "ANPR_UNCERTAIN"

            # Parse OCR candidates: results is list of (bbox, text, conf)
            candidates: List[Tuple[str, float]] = []
            for item in results:
                if len(item) >= 3:
                    _, raw_text, conf = item[:3]
                elif len(item) == 2:
                    raw_text, conf = item
                else:
                    continue

                norm_text = self.normalize_plate_text(raw_text)
                if norm_text and float(conf) >= self.min_plate_confidence:
                    candidates.append((norm_text, float(conf)))

            # If multi-word or multi-line plate, combine sorted by x-coordinate if needed
            if not candidates:
                # Try combining all detected text fragments
                combined_raw = "".join(item[1] for item in results if len(item) >= 2)
                norm_combined = self.normalize_plate_text(combined_raw)
                avg_conf = (
                    sum(float(item[2]) for item in results if len(item) >= 3) / max(1, len(results))
                )
                if norm_combined and avg_conf >= self.min_plate_confidence:
                    candidates.append((norm_combined, avg_conf))

            if not candidates:
                # No candidate met the confidence and normalization criteria
                return "", 0.0, "ANPR_UNCERTAIN"

            # Select candidate with highest confidence
            candidates.sort(key=lambda x: x[1], reverse=True)
            detected_text, conf = candidates[0]
            conf = round(conf, 4)

            # Multi-frame consensus tracking
            if track_id:
                if track_id not in self._history:
                    self._history[track_id] = []
                self._history[track_id].append((detected_text, conf))

                # If observed only once, mark as provisional / uncertain
                if len(self._history[track_id]) < 2:
                    return detected_text, conf, "ANPR_UNCERTAIN"

                # Multi-frame consensus evaluation
                history = self._history[track_id]
                plate_counts = Counter(item[0] for item in history)
                most_common_plate, count = plate_counts.most_common(1)[0]

                # Calculate average confidence for the most common plate
                matching_confs = [c for text, c in history if text == most_common_plate]
                avg_conf = round(sum(matching_confs) / len(matching_confs), 4)

                # Require at least 2 consistent observations to confirm
                if count >= 2 and avg_conf >= self.min_plate_confidence:
                    return most_common_plate, avg_conf, "ANPR_CONFIRMED"

                return most_common_plate, avg_conf, "ANPR_UNCERTAIN"

            # Single-frame without track context
            status = "ANPR_CONFIRMED" if conf >= 0.75 else "ANPR_UNCERTAIN"
            return detected_text, conf, status

        except Exception as e:
            logger.warning(f"ANPR OCR recognition error: {e}")
            return "", 0.0, "ANPR_UNCERTAIN"

    def clear_history(self, track_id: Optional[str] = None):
        """Clear consensus history for a track or all tracks."""
        if track_id:
            self._history.pop(track_id, None)
        else:
            self._history.clear()
