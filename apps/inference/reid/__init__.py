"""Cross-Camera Re-Identification and Association Subsystem for IBVAP."""
from .schemas import TrackObservation, CrossCameraAssociationResult
from .camera_graph import CameraTopologyGraph
from .similarity import (
    cosine_similarity,
    normalize_l2,
    ReIDProvider,
    MockReIDProvider,
    ColorSpatialHistReIDProvider,
    TorchOSNetReIDProvider,
)
from .quality import ReIDQualityGate, QualityCheckResult
from .association import CrossCameraAssociator
from .reid_associator import ReIDGallery

__all__ = [
    "TrackObservation",
    "CrossCameraAssociationResult",
    "CameraTopologyGraph",
    "cosine_similarity",
    "normalize_l2",
    "ReIDProvider",
    "MockReIDProvider",
    "ColorSpatialHistReIDProvider",
    "TorchOSNetReIDProvider",
    "ReIDQualityGate",
    "QualityCheckResult",
    "CrossCameraAssociator",
    "ReIDGallery",
]
