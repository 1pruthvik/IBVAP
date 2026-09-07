"""Re-ID Provider Abstraction and Similarity Calculation.

NOTE ON TECHNICAL HONESTY:
Re-ID matching is probabilistic. Development/mock providers are clearly labeled
as such and do not pretend to be trained deep learning models.
"""
import math
from abc import ABC, abstractmethod
from typing import List, Optional, Tuple
import numpy as np


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Compute cosine similarity between two 1D feature vectors in range [0, 1]."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0

    dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    sim = dot_product / (norm_a * norm_b)
    # Normalize from [-1, 1] to [0, 1]
    return max(0.0, min(1.0, (sim + 1.0) / 2.0))


class ReIDProvider(ABC):
    """Abstract interface for extracting Re-ID appearance embeddings."""

    @abstractmethod
    def extract_embedding(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> Optional[List[float]]:
        """Extract a normalized feature vector for the given bounding box."""
        pass

    @abstractmethod
    def is_real_model(self) -> bool:
        """Indicate whether this provider runs an actual trained deep learning Re-ID model."""
        pass


class MockReIDProvider(ReIDProvider):
    """Development / Testing mock provider that returns deterministic synthetic vectors.
    
    Clearly labeled: NOT a real Re-ID model.
    """

    def __init__(self, vector_dim: int = 128):
        self.vector_dim = vector_dim

    def extract_embedding(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> Optional[List[float]]:
        # Generate a deterministic mock embedding based on bbox dimensions
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        seed_val = (w * 17 + h * 31) % 1000 / 1000.0
        vec = [math.sin(seed_val * (i + 1)) for i in range(self.vector_dim)]
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec] if norm > 0 else vec

    def is_real_model(self) -> bool:
        return False


class ColorHistReIDProvider(ReIDProvider):
    """Lightweight offline appearance feature extractor using HSV color histograms.
    
    Works without GPU or deep learning weights for fast edge baseline matching.
    """

    def __init__(self, bins: int = 16):
        self.bins = bins

    def extract_embedding(self, frame: np.ndarray, bbox: Tuple[int, int, int, int]) -> Optional[List[float]]:
        if frame is None or frame.size == 0:
            return None

        try:
            import cv2
            x1, y1, x2, y2 = bbox
            h, w = frame.shape[:2]
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(w, x2), min(h, y2)

            if x2 <= x1 or y2 <= y1:
                return None

            crop = frame[y1:y2, x1:x2]
            hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv], [0, 1], None, [self.bins, self.bins], [0, 180, 0, 256])
            cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
            return hist.flatten().tolist()
        except Exception:
            return None

    def is_real_model(self) -> bool:
        return False
