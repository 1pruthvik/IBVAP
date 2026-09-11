"""Real Model-Based Face Detection & Re-ID Specialist Module.

Integrates OpenCV SFace (ONNX) + YuNet (ONNX) as primary verified face recognition
engine, with InsightFace as secondary provider if available.

Strict IBVAP Policy:
- Cross-camera Re-ID is probabilistic: 'Possible same-person association'.
- NEVER claims 'Confirmed identity' from similarity alone.
- Real deep-learning models with unit L2-normalized embeddings.
- Zero fake outputs, hard-coded embeddings, or simulated features.
- Clear status reporting: REAL_MODEL, DEGRADED, UNAVAILABLE.
"""
import logging
import os
from typing import Dict, List, Optional, Tuple
import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Default model weight locations
YUNET_DEFAULT_PATHS = [
    os.path.join("models", "face", "face_detection_yunet_2023mar.onnx"),
    os.path.join("models", "face_detection_yunet_2023mar.onnx"),
]

SFACE_DEFAULT_PATHS = [
    os.path.join("models", "face", "face_recognition_sface_2021dec.onnx"),
    os.path.join("models", "face_recognition_sface_2021dec.onnx"),
]

FaceAnalysis = None
try:
    import importlib
    _insightface = importlib.import_module("insightface")
    _insightface_app = importlib.import_module("insightface.app")
    FaceAnalysis = getattr(_insightface_app, "FaceAnalysis", None)
    import onnxruntime as ort
    INSIGHTFACE_AVAILABLE = True if FaceAnalysis is not None else False
except (ImportError, Exception):
    INSIGHTFACE_AVAILABLE = False


class FaceVerifier:
    """Specialist interface for conditional face detection, embedding extraction, and Re-ID.

    Adheres strictly to IBVAP policy:
    - Probabilistic cross-camera matching: 'Possible same-person association'
    - NEVER claims 'Confirmed identity'
    - Real deep learning embeddings only
    """

    def __init__(
        self,
        model_name: str = "sface",
        device: Optional[str] = None,
        similarity_threshold: float = 0.60,
        min_det_confidence: float = 0.50,
        embedding_dim: int = 128,
        yunet_path: Optional[str] = None,
        sface_path: Optional[str] = None,
        auto_load: bool = True,
        **kwargs,
    ):
        self.model_name = model_name
        self.device = device
        self.similarity_threshold = similarity_threshold
        self.min_det_confidence = min_det_confidence
        self.embedding_dim = embedding_dim
        self.yunet_path = yunet_path or self._find_model_file(YUNET_DEFAULT_PATHS)
        self.sface_path = sface_path or self._find_model_file(SFACE_DEFAULT_PATHS)

        self.yunet_detector: Optional[cv2.FaceDetectorYN] = None
        self.sface_recognizer: Optional[cv2.FaceRecognizerSF] = None
        self.insightface_app: Optional[object] = None
        self.app: Optional[object] = None
        self.status: str = "UNAVAILABLE"

        # Historical gallery for cross-camera / track-to-track Re-ID association
        # track_id -> normalized embedding
        self._gallery: Dict[str, np.ndarray] = {}

        if auto_load:
            self.load_model()

    def _resolve_providers(self) -> List[str]:
        """Determine execution providers based on device request."""
        if self.device == "cuda":
            return ["CUDAExecutionProvider", "CPUExecutionProvider"]
        return ["CPUExecutionProvider"]

    @staticmethod
    def _find_model_file(candidate_paths: List[str]) -> Optional[str]:
        """Check for existence of model file across candidate paths."""
        for p in candidate_paths:
            if os.path.exists(p):
                return p
        return None

    def is_real_model(self) -> bool:
        """Return True only when real deep-learning face weights are loaded."""
        return (self.sface_recognizer is not None or self.insightface_app is not None) and self.status == "REAL_MODEL"

    def get_status(self) -> str:
        """Return operational status: REAL_MODEL, DEGRADED, or UNAVAILABLE."""
        return self.status

    def load_model(self) -> bool:
        """Initialize and prepare face detector and recognizer."""
        # Primary: SFace + YuNet
        if self.sface_path and os.path.exists(self.sface_path):
            try:
                self.sface_recognizer = cv2.FaceRecognizerSF.create(self.sface_path, "")
                if self.yunet_path and os.path.exists(self.yunet_path):
                    self.yunet_detector = cv2.FaceDetectorYN.create(
                        self.yunet_path,
                        "",
                        (320, 320),
                        self.min_det_confidence,
                        0.3,
                        5000,
                    )
                self.embedding_dim = 128
                self.status = "REAL_MODEL"
                logger.info(f"Loaded SFace ({self.sface_path}) and YuNet ({self.yunet_path}) face recognizer successfully.")
                return True
            except Exception as e:
                logger.warning(f"Failed to load SFace/YuNet: {e}")

        # Secondary: InsightFace
        if INSIGHTFACE_AVAILABLE:
            try:
                logger.info(f"Loading InsightFace model '{self.model_name}'...")
                app = FaceAnalysis(name=self.model_name, providers=self._resolve_providers())
                app.prepare(ctx_id=-1, det_size=(320, 320))
                self.insightface_app = app
                self.app = app
                self.embedding_dim = 512
                self.status = "REAL_MODEL"
                logger.info("InsightFace model loaded successfully.")
                return True
            except Exception as e:
                logger.warning(f"Failed to load InsightFace: {e}")

        self.status = "UNAVAILABLE"
        logger.info("FaceVerifier operating in UNAVAILABLE status (no weights loaded).")
        return False

    def detect_face(self, person_crop: np.ndarray) -> List[object]:
        """Detect faces within a person crop."""
        if person_crop is None or person_crop.size == 0:
            return []

        h, w = person_crop.shape[:2]
        if h < 20 or w < 20:
            return []

        active_app = self.insightface_app or self.app
        if active_app is not None:
            try:
                faces = active_app.get(person_crop)
                return [f for f in faces if getattr(f, "det_score", 0.0) >= self.min_det_confidence]
            except Exception as e:
                logger.warning(f"FaceAnalysis detect error: {e}")

        if self.yunet_detector is not None:
            try:
                self.yunet_detector.setInputSize((w, h))
                retval, faces = self.yunet_detector.detect(person_crop)
                if faces is not None and len(faces) > 0:
                    return [f for f in faces if float(f[-1]) >= self.min_det_confidence]
            except Exception as e:
                logger.warning(f"YuNet detect error: {e}")

        return []

    def extract_face_embedding(self, person_crop: np.ndarray) -> Optional[np.ndarray]:
        """Extract a unit-normalized face embedding vector from a person crop.

        Returns:
            1D numpy array normalized to unit length (L2 norm == 1.0),
            or None if the crop is degraded, empty, or no face is detected.
        """
        if person_crop is None or person_crop.size == 0:
            return None

        h, w = person_crop.shape[:2]
        if h < 20 or w < 20:
            return None

        active_app = self.insightface_app or self.app
        if active_app is not None:
            try:
                faces = self.detect_face(person_crop)
                if not faces:
                    return None

                best_face = max(
                    faces,
                    key=lambda f: getattr(f, "det_score", 0.0)
                )
                emb = getattr(best_face, "normed_embedding", None)
                if emb is None:
                    emb = getattr(best_face, "embedding", None)

                if emb is None or not isinstance(emb, np.ndarray) or emb.size == 0:
                    return None

                flat = emb.astype(np.float32).flatten()
                norm = float(np.linalg.norm(flat))
                if norm < 1e-6:
                    return None

                normalized_vec = (flat / norm).astype(np.float32)
                self.embedding_dim = normalized_vec.shape[0]
                return normalized_vec
            except Exception as e:
                logger.warning(f"Embedding extraction error: {e}")
                return None

        # SFace + YuNet
        if self.sface_recognizer is not None and self.yunet_detector is not None:
            try:
                faces = self.detect_face(person_crop)
                if not faces:
                    return None

                best_face = max(faces, key=lambda f: float(f[-1]))
                aligned = self.sface_recognizer.alignCrop(person_crop, best_face)
                feature = self.sface_recognizer.feature(aligned)

                flat = feature.astype(np.float32).flatten()
                norm = float(np.linalg.norm(flat))
                if norm < 1e-6:
                    return None

                normalized_vec = (flat / norm).astype(np.float32)
                self.embedding_dim = normalized_vec.shape[0]
                return normalized_vec
            except Exception as e:
                logger.warning(f"SFace embedding extraction error: {e}")
                return None

        return None

    def compare_embeddings(
        self,
        emb1: Optional[np.ndarray],
        emb2: Optional[np.ndarray],
        similarity_threshold: Optional[float] = None,
    ) -> Tuple[bool, float, str]:
        """Compare two embeddings using cosine similarity.

        Returns:
            (is_associated, similarity_score, explainable_label)
        """
        if emb1 is None or emb2 is None:
            return False, 0.0, "FACE_NOT_USABLE"

        threshold = similarity_threshold if similarity_threshold is not None else self.similarity_threshold

        try:
            flat1 = np.asarray(emb1, dtype=np.float32).flatten()
            flat2 = np.asarray(emb2, dtype=np.float32).flatten()

            norm1 = float(np.linalg.norm(flat1))
            norm2 = float(np.linalg.norm(flat2))
            if norm1 < 1e-6 or norm2 < 1e-6:
                return False, 0.0, "FACE_NOT_USABLE"

            # Compute cosine similarity: unit vector dot product
            cosine_sim = float(np.dot(flat1 / norm1, flat2 / norm2))
            cosine_sim = max(-1.0, min(1.0, cosine_sim))

            if cosine_sim >= threshold:
                # IBVAP strict requirement: never claim confirmed identity
                label = "Possible same-person association"
                return True, round(cosine_sim, 4), label
            else:
                return False, round(cosine_sim, 4), "Unassociated"

        except Exception as e:
            logger.warning(f"Embedding comparison error: {e}")
            return False, 0.0, "ERROR"

    def associate_track(
        self,
        track_id: str,
        embedding: np.ndarray,
        similarity_threshold: Optional[float] = None,
    ) -> Tuple[Optional[str], float, str]:
        """Compare newly extracted embedding with previously stored track gallery.

        Returns:
            (matched_track_id, best_score, association_label)
        """
        if embedding is None or (isinstance(embedding, np.ndarray) and embedding.size == 0):
            return None, 0.0, "FACE_NOT_USABLE"

        threshold = similarity_threshold if similarity_threshold is not None else self.similarity_threshold
        best_match_id: Optional[str] = None
        best_score: float = -1.0

        for stored_id, stored_emb in self._gallery.items():
            if stored_id == track_id:
                continue
            is_assoc, score, _ = self.compare_embeddings(embedding, stored_emb, similarity_threshold=threshold)
            if is_assoc and score > best_score:
                best_score = score
                best_match_id = stored_id

        # Update gallery with current track ID's embedding
        self._gallery[track_id] = np.asarray(embedding).copy()

        if best_match_id is not None:
            return best_match_id, best_score, "Possible same-person association"

        return None, 0.0, "Unassociated"

    def clear_gallery(self, track_id: Optional[str] = None):
        """Clear stored gallery embeddings for a specific track or all tracks."""
        if track_id:
            self._gallery.pop(track_id, None)
        else:
            self._gallery.clear()

