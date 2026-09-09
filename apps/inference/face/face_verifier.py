"""Real Model-Based Face Detection & Re-ID Specialist Module.

Integrates InsightFace (RetinaFace face detection + ArcFace feature extraction)
for conditional person-crop verification and appearance matching.

Strict IBVAP Policy:
- Cross-camera Re-ID is probabilistic: 'Possible same-person association'.
- NEVER claims 'Confirmed identity' from similarity alone.
- Supports CUDA acceleration with graceful CPU fallback.
- Rejects unresolvable, empty, or poor-quality faces safely.
"""
import logging
from typing import Dict, List, Optional, Tuple
import numpy as np

logger = logging.getLogger(__name__)

# Try importing insightface and onnxruntime
try:
    import insightface
    from insightface.app import FaceAnalysis
    import onnxruntime as ort
    INSIGHTFACE_AVAILABLE = True
except ImportError:
    INSIGHTFACE_AVAILABLE = False
    logger.warning("insightface/onnxruntime not installed; running in fallback mode.")


class FaceVerifier:
    """Specialist interface for conditional face detection, embedding extraction, and Re-ID.

    Adheres strictly to IBVAP policy:
    - Probabilistic cross-camera matching: 'Possible same-person association'
    - NEVER claims 'Confirmed identity'
    """

    def __init__(
        self,
        model_name: str = "buffalo_sc",
        device: Optional[str] = None,
        similarity_threshold: float = 0.60,
        min_det_confidence: float = 0.50,
        embedding_dim: int = 512,
        auto_load: bool = True,
        **kwargs,
    ):
        self.model_name = model_name
        self.device = device
        self.similarity_threshold = similarity_threshold
        self.min_det_confidence = min_det_confidence
        self.app: Optional[object] = None
        self.providers: List[str] = []
        self.embedding_dim: int = embedding_dim

        # Historical gallery for cross-camera / track-to-track Re-ID association
        # track_id -> normalized embedding
        self._gallery: Dict[str, np.ndarray] = {}

        if auto_load:
            self.load_model()

    def _resolve_providers(self) -> List[str]:
        """Determine ONNX Runtime execution providers based on device request & availability."""
        if not INSIGHTFACE_AVAILABLE:
            return ["CPUExecutionProvider"]

        available = ort.get_available_providers() if hasattr(ort, "get_available_providers") else []

        if self.device == "cuda":
            if "CUDAExecutionProvider" in available:
                return ["CUDAExecutionProvider", "CPUExecutionProvider"]
            logger.warning("CUDA requested for FaceVerifier, but CUDAExecutionProvider not available. Falling back to CPU.")
            return ["CPUExecutionProvider"]
        elif self.device == "cpu":
            return ["CPUExecutionProvider"]

        # Automatic device selection
        if "CUDAExecutionProvider" in available:
            return ["CUDAExecutionProvider", "CPUExecutionProvider"]
        return ["CPUExecutionProvider"]

    def load_model(self) -> bool:
        """Initialize and prepare the InsightFace FaceAnalysis pipeline."""
        if not INSIGHTFACE_AVAILABLE:
            logger.warning("InsightFace is unavailable; FaceVerifier running in degraded fallback mode.")
            self.app = None
            return False

        try:
            self.providers = self._resolve_providers()
            logger.info(f"Loading InsightFace model '{self.model_name}' with providers {self.providers}...")
            app = FaceAnalysis(name=self.model_name, providers=self.providers)
            ctx_id = 0 if "CUDAExecutionProvider" in self.providers else -1
            app.prepare(ctx_id=ctx_id, det_size=(320, 320))
            self.app = app
            logger.info("InsightFace model loaded and prepared successfully.")
            return True
        except Exception as e:
            logger.error(f"Failed to load InsightFace model '{self.model_name}': {e}. Falling back to degraded mode.")
            self.app = None
            return False

    def detect_face(self, person_crop: np.ndarray) -> List[object]:
        """Detect faces within a person crop.

        Returns:
            List of detected face objects with bounding boxes and landmarks.
        """
        if self.app is None or person_crop is None or person_crop.size == 0:
            return []

        h, w = person_crop.shape[:2]
        if h < 20 or w < 20:
            return []

        try:
            faces = self.app.get(person_crop)
            # Filter by detection confidence
            valid_faces = [f for f in faces if getattr(f, "det_score", 0.0) >= self.min_det_confidence]
            return valid_faces
        except Exception as e:
            logger.warning(f"Face detection error: {e}")
            return []

    def extract_face_embedding(self, person_crop: np.ndarray) -> Optional[np.ndarray]:
        """Extract a 512-dim unit-normalized ArcFace embedding vector from a person crop.

        Returns:
            1D numpy array of shape (512,) normalized to unit length,
            or None if the crop is degraded, empty, or no face is detected.
        """
        if person_crop is None or person_crop.size == 0:
            return None

        h, w = person_crop.shape[:2]
        if h < 20 or w < 20:
            return None

        # If InsightFace is not loaded, gracefully return None
        if self.app is None:
            logger.debug("FaceVerifier model is not active; returning None for face embedding.")
            return None

        try:
            faces = self.detect_face(person_crop)
            if not faces:
                # No face detected in this person crop (e.g. person seen from behind or face occluded)
                return None

            # Select face with highest detection score or largest area
            best_face = max(
                faces,
                key=lambda f: (
                    getattr(f, "det_score", 0.0) * (
                        (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]) if hasattr(f, "bbox") else 1.0
                    )
                )
            )

            # Get normalized ArcFace embedding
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
            logger.warning(f"Face/Re-ID embedding extraction error: {e}")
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
            # Clip between -1.0 and 1.0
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
        if embedding is None or embedding.size == 0:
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
        self._gallery[track_id] = embedding.copy()

        if best_match_id is not None:
            return best_match_id, best_score, "Possible same-person association"

        return None, 0.0, "Unassociated"

    def clear_gallery(self, track_id: Optional[str] = None):
        """Clear stored gallery embeddings for a specific track or all tracks."""
        if track_id:
            self._gallery.pop(track_id, None)
        else:
            self._gallery.clear()
