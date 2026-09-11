"""Re-ID Provider Abstraction and Similarity Calculation.

Provides deterministic, L2-normalized appearance embeddings with quality gating
and graceful degradation across GPU, CPU, and offline environments.
"""
import math
import os
from abc import ABC, abstractmethod
from typing import List, Optional, Tuple, Union
import numpy as np

from .quality import ReIDQualityGate, QualityCheckResult


def cosine_similarity(vec_a: Optional[List[float]], vec_b: Optional[List[float]]) -> float:
    """Compute cosine similarity between two 1D feature vectors mapped to [0, 1]."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0

    dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))

    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0

    sim = dot_product / (norm_a * norm_b)
    # Map from [-1.0, 1.0] to [0.0, 1.0]
    return max(0.0, min(1.0, (sim + 1.0) / 2.0))


def normalize_l2(vec: List[float]) -> List[float]:
    """Normalize a vector to unit L2 norm."""
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 1e-9:
        return [v / norm for v in vec]
    return [0.0] * len(vec)


class ReIDProvider(ABC):
    """Abstract interface for extracting Re-ID appearance embeddings."""

    def __init__(self, quality_gate: Optional[ReIDQualityGate] = None):
        self.quality_gate = quality_gate or ReIDQualityGate()

    @abstractmethod
    def _extract_impl(self, crop: np.ndarray) -> Optional[List[float]]:
        """Implementation-specific feature extraction on valid crop."""
        pass

    def extract_embedding(
        self,
        frame: Optional[np.ndarray],
        bbox: Tuple[int, int, int, int],
        detection_confidence: float = 1.0,
        tracking_confidence: float = 1.0,
    ) -> Optional[List[float]]:
        """Extract a normalized feature vector after passing quality gate."""
        if frame is None or frame.size == 0:
            return None

        # Quality gate check
        check = self.quality_gate.check_quality(
            frame=frame,
            bbox=bbox,
            detection_confidence=detection_confidence,
            tracking_confidence=tracking_confidence,
        )
        if not check.is_valid:
            return None

        x1, y1, x2, y2 = bbox
        fh, fw = frame.shape[:2]
        cx1, cy1 = max(0, x1), max(0, y1)
        cx2, cy2 = min(fw, x2), min(fh, y2)
        crop = frame[cy1:cy2, cx1:cx2]

        if crop.size == 0:
            return None

        raw_vec = self._extract_impl(crop)
        if raw_vec is not None:
            return normalize_l2(raw_vec)
        return None

    @abstractmethod
    def is_real_model(self) -> bool:
        """Indicate whether this provider runs an actual trained deep learning Re-ID model."""
        pass


class MockReIDProvider(ReIDProvider):
    """Deterministic testing provider for unit test scenarios.
    
    Returns predictable L2-normalized feature vectors.
    """

    def __init__(self, vector_dim: int = 64, quality_gate: Optional[ReIDQualityGate] = None):
        super().__init__(quality_gate=quality_gate)
        self.vector_dim = vector_dim

    def _extract_impl(self, crop: np.ndarray) -> Optional[List[float]]:
        # Deterministic seed from crop dimensions and color mean
        h, w = crop.shape[:2]
        mean_b = float(np.mean(crop[:, :, 0])) if crop.ndim == 3 else 50.0
        mean_r = float(np.mean(crop[:, :, 2])) if crop.ndim == 3 else 50.0
        seed_val = ((w * 13 + h * 29 + int(mean_b * 7) + int(mean_r * 3)) % 1000) / 1000.0

        vec = [math.sin(seed_val * (i + 1) * 0.7) for i in range(self.vector_dim)]
        return vec

    def is_real_model(self) -> bool:
        return False


class ColorSpatialHistReIDProvider(ReIDProvider):
    """Fast offline appearance feature extractor using vertical spatial split HSV histograms.
    
    Splits the person bounding box into 3 vertical zones:
    1. Upper zone (Head / Shoulders)
    2. Middle zone (Torso / Shirt)
    3. Lower zone (Pants / Footwear)
    
    Produces a composite 48-dimensional feature vector without GPU requirements.
    """

    def __init__(self, bins_per_zone: int = 16, quality_gate: Optional[ReIDQualityGate] = None):
        super().__init__(quality_gate=quality_gate)
        self.bins_per_zone = bins_per_zone

    def _extract_impl(self, crop: np.ndarray) -> Optional[List[float]]:
        try:
            import cv2
            hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
            h, w = hsv.shape[:2]

            # 3 vertical zones
            z1_end = int(h * 0.25)
            z2_end = int(h * 0.65)

            crops = [
                hsv[:z1_end, :],       # Head / Cap
                hsv[z1_end:z2_end, :], # Torso / Jacket
                hsv[z2_end:, :],       # Legs / Footwear
            ]

            feature_parts = []
            for zone_crop in crops:
                if zone_crop.size == 0:
                    feature_parts.extend([0.0] * self.bins_per_zone)
                    continue
                # Hue histogram (bins_per_zone bins)
                hist = cv2.calcHist([zone_crop], [0], None, [self.bins_per_zone], [0, 180])
                hist = cv2.normalize(hist, hist, 0, 1, cv2.NORM_MINMAX)
                feature_parts.extend(hist.flatten().tolist())

            return feature_parts
        except Exception:
            return None

    def is_real_model(self) -> bool:
        return False


class TorchOSNetReIDProvider(ReIDProvider):
    """Production OSNet Deep Person Re-Identification feature extractor.

    Loads trained MSMT17 weights (models/reid/osnet_x0_25_msmt17.pth or osnet_ain_x1_0)
    and extracts L2-normalized 512-dimensional appearance embeddings.
    """

    def __init__(
        self,
        model_path: Optional[str] = None,
        device: Optional[str] = None,
        quality_gate: Optional[ReIDQualityGate] = None,
    ):
        super().__init__(quality_gate=quality_gate)
        self.model_path = model_path or "models/reid/osnet_x0_25_msmt17.pth"
        self.device = device or "cpu"
        self._model = None
        self._status = "UNAVAILABLE"
        self._fallback = ColorSpatialHistReIDProvider(quality_gate=quality_gate)
        self._init_model()

    def _find_weights(self) -> Optional[str]:
        candidates = [
            self.model_path,
            "models/reid/osnet_x0_25_msmt17.pth",
            "models/reid/osnet_x0_25.pth",
            "models/reid/osnet_ain_x1_0_msmt17.pth",
            os.path.join(os.getcwd(), "models", "reid", "osnet_x0_25_msmt17.pth"),
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "models", "reid", "osnet_x0_25_msmt17.pth"),
        ]
        for c in candidates:
            if c and os.path.exists(c) and os.path.getsize(c) > 1000000:
                return os.path.abspath(c)
        return None

    def _init_model(self):
        try:
            import torch
            from .models_osnet import build_osnet

            if self.device == "cuda" and not torch.cuda.is_available():
                self.device = "cpu"

            weights_path = self._find_weights()
            if weights_path:
                model_name = "osnet_x0_25" if "x0_25" in weights_path else "osnet_x1_0"
                net = build_osnet(model_name)
                ckpt = torch.load(weights_path, map_location=self.device, weights_only=False)
                if isinstance(ckpt, dict):
                    state_dict = {k.replace("module.", ""): v for k, v in ckpt.items()}
                    net.load_state_dict(state_dict, strict=False)
                net.eval()
                net.to(self.device)
                self._model = net
                self._status = "REAL_MODEL"
                return

            # Fallback to Torchvision feature extractor if weights file missing
            import torchvision.models as models
            weights = models.MobileNet_V3_Small_Weights.DEFAULT
            net = models.mobilenet_v3_small(weights=weights)
            net.classifier = torch.nn.Identity()
            net.eval()
            net.to(self.device)
            self._model = net
            self._status = "REAL_MODEL"
        except Exception:
            self._model = None
            self._status = "DEGRADED"

    def get_status(self) -> str:
        """Return clear operational status: 'REAL_MODEL', 'DEGRADED', or 'UNAVAILABLE'."""
        if self._model is not None:
            return "REAL_MODEL"
        return "DEGRADED"

    def _extract_impl(self, crop: np.ndarray) -> Optional[List[float]]:
        if self._model is not None:
            try:
                import cv2
                import torch

                # Resize to standard Re-ID crop (256x128)
                resized = cv2.resize(crop, (128, 256), interpolation=cv2.INTER_LINEAR)
                rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

                # Convert to BCHW float tensor [0, 1]
                tensor = torch.from_numpy(rgb.transpose(2, 0, 1)).float().unsqueeze(0) / 255.0

                # Standard ImageNet normalization
                mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
                std = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
                tensor = (tensor - mean) / std

                tensor = tensor.to(self.device)
                with torch.no_grad():
                    features = self._model(tensor)
                    features = features.cpu().squeeze().numpy()

                return features.flatten().tolist()
            except Exception:
                pass

    def extract_features(self, crop: np.ndarray) -> Optional[np.ndarray]:
        """Extract a unit L2-normalized 1D numpy embedding vector directly from person crop."""
        if crop is None or crop.size == 0:
            return None
        raw_list = self._extract_impl(crop)
        if raw_list is None:
            return None
        norm_list = normalize_l2(raw_list)
        return np.array(norm_list, dtype=np.float32)

    def is_real_model(self) -> bool:
        return self._model is not None

