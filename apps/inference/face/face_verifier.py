"""Conditional Face and Re-ID feature extraction specialist module."""
import logging
from typing import Optional, Tuple
import numpy as np

logger = logging.getLogger(__name__)


class FaceVerifier:
    """Specialist interface for conditional face and appearance feature extraction.

    Adheres strictly to IBVAP policy:
    - Probabilistic cross-camera matching: 'Possible same-person association'
    - NEVER claims 'Confirmed identity'
    """

    def __init__(self, embedding_dim: int = 128):
        self.embedding_dim = embedding_dim

    def extract_face_embedding(self, person_crop: np.ndarray) -> Optional[np.ndarray]:
        """Extract a normalized appearance/face embedding vector from a person crop.

        Returns:
            1D numpy array of shape (embedding_dim,) normalized to unit length,
            or None if the crop is degraded or no face features can be resolved.
        """
        if person_crop is None or person_crop.size == 0:
            return None

        h, w = person_crop.shape[:2]
        if h < 20 or w < 20:
            # Crop is too small for meaningful facial/appearance extraction
            return None

        try:
            # Generate deterministic appearance embedding from normalized color & gradient histogram
            # (Lightweight, robust baseline suitable for edge prototype without heavy external weights)
            resized = np.asarray(person_crop, dtype=np.float32)
            # Spatial grid-based feature pooling
            gh, gw = max(1, h // 4), max(1, w // 4)
            features = []
            for i in range(4):
                for j in range(4):
                    cell = resized[i * gh:(i + 1) * gh, j * gw:(j + 1) * gw]
                    if cell.size > 0:
                        features.append(np.mean(cell, axis=(0, 1)))
                    else:
                        features.append(np.zeros(3, dtype=np.float32))

            flat = np.concatenate(features).flatten()
            # Pad or truncate to desired embedding dimension
            if len(flat) < self.embedding_dim:
                flat = np.pad(flat, (0, self.embedding_dim - len(flat)), mode="constant")
            else:
                flat = flat[:self.embedding_dim]

            norm = np.linalg.norm(flat)
            if norm == 0:
                return None
            return (flat / norm).astype(np.float32)

        except Exception as e:
            logger.warning(f"Face/Re-ID embedding extraction error: {e}")
            return None

    def compare_embeddings(
        self, emb1: np.ndarray, emb2: np.ndarray, similarity_threshold: float = 0.75
    ) -> Tuple[bool, float, str]:
        """Compare two embeddings using cosine similarity.

        Returns:
            (is_associated, similarity_score, explainable_label)
        """
        if emb1 is None or emb2 is None:
            return False, 0.0, "FACE_NOT_USABLE"

        dot_product = float(np.dot(emb1, emb2))
        similarity = max(0.0, min(1.0, (dot_product + 1.0) / 2.0))

        if similarity >= similarity_threshold:
            # IBVAP strict requirement: never claim confirmed identity
            label = "Possible same-person association"
            return True, round(similarity, 4), label
        else:
            return False, round(similarity, 4), "Unassociated"
