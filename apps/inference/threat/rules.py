"""Rule loader and signal definitions from YAML configuration."""
import os
import yaml
from typing import Dict, Any, Optional
from .schemas import ThreatSignal
from .reasoning import get_reason_label


DEFAULT_WEIGHTS = {
    "base_detection": {
        "person": 10,
        "vehicle": 10,
        "truck": 15,
        "car": 10,
        "bus": 15,
        "motorcycle": 10,
    },
    "context_signals": {
        "restricted_zone": 25,
        "night_movement": 15,
        "toward_fence": 20,
        "loitering": 15,
        "cross_camera_confirmation": 15,
        "near_virtual_fence": 15,
    },
}

DEFAULT_THRESHOLDS = {
    "low": 25,
    "medium": 50,
    "high": 70,
    "critical": 85,
}


class ThreatRulesConfig:
    """Manages threat weights, thresholds, and operational limits."""

    def __init__(self, config_path_or_dict: Optional[object] = None):
        self.weights = DEFAULT_WEIGHTS.copy()
        self.thresholds = DEFAULT_THRESHOLDS.copy()
        self.loitering_config = {"min_dwell_seconds": 20, "radius_pixels": 50}
        self.ttf_config = {"critical_seconds": 15, "warning_seconds": 30}

        if config_path_or_dict is not None:
            if isinstance(config_path_or_dict, str):
                self.load_from_file(config_path_or_dict)
            elif isinstance(config_path_or_dict, dict):
                self.load_from_dict(config_path_or_dict)

    def load_from_file(self, file_path: str):
        if not os.path.exists(file_path):
            return
        with open(file_path, "r") as f:
            data = yaml.safe_load(f) or {}
            self.load_from_dict(data)

    def load_from_dict(self, data: dict):
        if "weights" in data:
            self.weights = data["weights"]
        if "thresholds" in data:
            self.thresholds = data["thresholds"]
        if "loitering" in data:
            self.loitering_config = data["loitering"]
        if "time_to_fence" in data:
            self.ttf_config = data["time_to_fence"]

    def get_signal_weight(self, signal_name: str) -> int:
        """Get weight for a context signal across all category sections or flat dict."""
        if "context_signals" in self.weights and isinstance(self.weights["context_signals"], dict):
            if signal_name in self.weights["context_signals"]:
                return self.weights["context_signals"][signal_name]

        for cat in ("spatial", "kinematic", "temporal", "specialist_ai", "cross_camera"):
            if cat in self.weights and isinstance(self.weights[cat], dict):
                if signal_name in self.weights[cat]:
                    return self.weights[cat][signal_name]

        return DEFAULT_WEIGHTS.get("context_signals", {}).get(signal_name, 0)

    def get_base_weight(self, object_type: str) -> int:
        """Get base detection presence weight for an object type."""
        base_weights = self.weights.get("base_detection", {})
        return base_weights.get(object_type.lower(), 10)
