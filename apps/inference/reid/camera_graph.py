"""Camera topology graph and transition-time window validator."""
import os
import yaml
from typing import Dict, List, Optional, Tuple


class CameraTopologyGraph:
    """Manages spatial adjacency between cameras and plausible transition time windows."""

    def __init__(self, config_path_or_dict: Optional[object] = None):
        self.adjacencies: Dict[str, List[str]] = {}
        # key format: "CAM-01_to_CAM-02" -> (min_seconds, max_seconds)
        self.transition_windows: Dict[str, Tuple[float, float]] = {}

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
        topo = data.get("topology", {})
        self.adjacencies = topo.get("adjacent_cameras", {})
        raw_tt = topo.get("expected_transition_time_seconds", {})
        self.transition_windows = {
            k: (float(v[0]), float(v[1])) for k, v in raw_tt.items() if len(v) == 2
        }

    def are_adjacent(self, cam_a: str, cam_b: str) -> bool:
        """Check if camera A has a plausible spatial transition path to camera B."""
        return cam_b in self.adjacencies.get(cam_a, []) or cam_a in self.adjacencies.get(cam_b, [])

    def validate_transition_time(
        self, cam_a: str, cam_b: str, delta_seconds: float
    ) -> Tuple[bool, float, str]:
        """Validate if transition elapsed time is within expected bounds.
        
        Evaluates elapsed transition time between two camera observations.
        Supports both past-to-present and present-to-correlated track correlations.
        
        Returns:
            (is_valid, temporal_score_0_to_1, status_reason)
        """
        elapsed = abs(delta_seconds)

        key_forward = f"{cam_a}_to_{cam_b}"
        key_backward = f"{cam_b}_to_{cam_a}"

        window = self.transition_windows.get(key_forward) or self.transition_windows.get(key_backward)
        if window is None:
            # Fallback reasonable default window [5s, 60s]
            window = (5.0, 60.0)

        min_sec, max_sec = window

        if elapsed < min_sec:
            # Transition happened too quickly (physically implausible)
            return False, 0.2, f"Transition too fast ({elapsed:.1f}s < min {min_sec}s)"
        elif elapsed > max_sec:
            # Transition elapsed past maximum association window
            decay = max(0.0, 1.0 - (elapsed - max_sec) / max_sec)
            return False, round(decay * 0.4, 2), f"Transition too slow ({elapsed:.1f}s > max {max_sec}s)"
        else:
            # Ideal transition window
            mid = (min_sec + max_sec) / 2.0
            score = 1.0 - abs(elapsed - mid) / (max_sec - min_sec + 1e-5)
            return True, round(max(0.6, score), 2), f"Valid transition window ({min_sec}s - {max_sec}s)"
