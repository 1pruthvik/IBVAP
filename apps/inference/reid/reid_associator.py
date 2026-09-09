"""Cross-camera Re-ID and multi-camera association specialist module.

Adheres to IBVAP Policy:
- Cross-camera identity claims are strictly probabilistic ('Possible same-person association').
- Manages cross-camera appearance matching galleries.
"""
import logging
from typing import Dict, List, Optional, Tuple
import numpy as np

logger = logging.getLogger(__name__)


class ReIDGallery:
    """Manages cross-camera track gallery and probabilistic appearance association."""

    def __init__(self, similarity_threshold: float = 0.60):
        self.similarity_threshold = similarity_threshold
        # camera_id -> track_id -> normalized embedding
        self._camera_galleries: Dict[str, Dict[str, np.ndarray]] = {}

    def register_track(self, camera_id: str, track_id: str, embedding: np.ndarray):
        """Register a normalized appearance embedding for a track on a given camera."""
        if embedding is None or embedding.size == 0:
            return
        if camera_id not in self._camera_galleries:
            self._camera_galleries[camera_id] = {}
        self._camera_galleries[camera_id][track_id] = embedding.copy()

    def find_cross_camera_matches(
        self,
        current_camera_id: str,
        current_track_id: str,
        embedding: np.ndarray,
        threshold: Optional[float] = None,
    ) -> List[Tuple[str, str, float, str]]:
        """Find matching tracks from other cameras.

        Returns:
            List of (other_camera_id, other_track_id, similarity_score, association_label)
        """
        if embedding is None or embedding.size == 0:
            return []

        match_threshold = threshold if threshold is not None else self.similarity_threshold
        matches = []

        norm_target = float(np.linalg.norm(embedding))
        if norm_target < 1e-6:
            return []
        target_unit = embedding / norm_target

        for cam_id, tracks in self._camera_galleries.items():
            if cam_id == current_camera_id:
                continue
            for trk_id, stored_emb in tracks.items():
                norm_stored = float(np.linalg.norm(stored_emb))
                if norm_stored < 1e-6:
                    continue
                score = float(np.dot(target_unit, stored_emb / norm_stored))
                if score >= match_threshold:
                    matches.append((
                        cam_id,
                        trk_id,
                        round(score, 4),
                        "Possible same-person association"
                    ))

        matches.sort(key=lambda x: x[2], reverse=True)
        return matches

    def clear(self, camera_id: Optional[str] = None):
        """Clear all or camera-specific gallery."""
        if camera_id:
            self._camera_galleries.pop(camera_id, None)
        else:
            self._camera_galleries.clear()
