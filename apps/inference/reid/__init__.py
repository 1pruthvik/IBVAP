"""Cross-Camera Re-Identification and Multi-Camera Association Module."""
from .schemas import TrackObservation, CrossCameraAssociationResult
from .similarity import (
    cosine_similarity,
    ReIDProvider,
    MockReIDProvider,
    ColorHistReIDProvider,
)
from .camera_graph import CameraTopologyGraph
from .association import CrossCameraAssociator

__all__ = [
    "TrackObservation",
    "CrossCameraAssociationResult",
    "cosine_similarity",
    "ReIDProvider",
    "MockReIDProvider",
    "ColorHistReIDProvider",
    "CameraTopologyGraph",
    "CrossCameraAssociator",
]
