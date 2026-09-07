"""Adaptive Frame Scheduler for Edge Compute Optimization.

Adjusts inference sampling rates dynamically based on the current risk/threat profile:
- LOW RISK     -> 5 FPS  (Save CPU/GPU computation during calm periods)
- MEDIUM/HIGH  -> 15 FPS (Enhanced tracking and continuous monitoring)
- CRITICAL     -> 25 FPS (Full frame-rate analysis and evidence lock)
"""
import time
from typing import Dict


class FrameScheduler:
    """Controls frame pass-through to AI models according to threat urgency."""

    DEFAULT_FPS_MAP = {
        "LOW": 5.0,
        "MEDIUM": 15.0,
        "HIGH": 15.0,
        "CRITICAL": 25.0
    }

    def __init__(self, fps_map: Dict[str, float] = None):
        self.fps_map = fps_map or self.DEFAULT_FPS_MAP
        self.last_processed_time: Dict[str, float] = {}
        self.current_risk_level: Dict[str, str] = {}

    def set_risk_level(self, camera_id: str, severity: str):
        """Update threat/risk level for a camera ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')."""
        self.current_risk_level[camera_id] = severity.upper()

    def should_process_frame(self, camera_id: str, timestamp: float = None) -> bool:
        """Determines if the current frame should be sent to the AI detection model."""
        now = timestamp if timestamp is not None else time.time()
        risk = self.current_risk_level.get(camera_id, "LOW")
        target_fps = self.fps_map.get(risk, 5.0)

        min_interval = 1.0 / max(target_fps, 1.0)
        last_time = self.last_processed_time.get(camera_id, 0.0)

        if (now - last_time) >= min_interval:
            self.last_processed_time[camera_id] = now
            return True

        return False
