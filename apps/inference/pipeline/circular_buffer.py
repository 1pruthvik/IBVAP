"""Circular Frame Buffer & Evidence Clip Generator for IBVAP.

Maintains pre-event and post-event video buffers in RAM, exporting MP4/AVI clips
and JPEG snapshots when triggered by a high/critical threat event.
"""
import os
import time
import logging
import threading
from collections import deque
from typing import List, Tuple, Optional
import cv2
import numpy as np

logger = logging.getLogger(__name__)


class CircularFrameBuffer:
    """Thread-safe circular frame buffer for incident extraction."""

    def __init__(self, camera_id: str, max_seconds: int = 30, fps: int = 25, evidence_dir: str = "data/evidence"):
        self.camera_id = camera_id
        self.max_seconds = max_seconds
        self.fps = fps
        self.capacity = max_seconds * fps
        self.buffer: deque = deque(maxlen=self.capacity)
        self.evidence_dir = evidence_dir
        self._lock = threading.Lock()
        os.makedirs(self.evidence_dir, exist_ok=True)

    def add_frame(self, frame: np.ndarray, timestamp: Optional[float] = None):
        """Add timestamped frame to the ring buffer."""
        ts = timestamp if timestamp is not None else time.time()
        with self._lock:
            self.buffer.append((ts, frame.copy()))

    def get_window(self, start_time: float, end_time: float) -> List[Tuple[float, np.ndarray]]:
        """Extract frames recorded between start_time and end_time."""
        with self._lock:
            return [(ts, f) for ts, f in self.buffer if start_time <= ts <= end_time]

    def save_snapshot(self, event_id: str, frame: Optional[np.ndarray] = None) -> Optional[str]:
        """Save a high-resolution snapshot for the event."""
        if frame is None:
            with self._lock:
                if not self.buffer:
                    return None
                _, frame = self.buffer[-1]

        filename = f"{self.camera_id}_{event_id}_{int(time.time())}.jpg"
        filepath = os.path.join(self.evidence_dir, filename)
        try:
            cv2.imwrite(filepath, frame)
            logger.info(f"[{self.camera_id}] Saved evidence snapshot to {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"Failed to save snapshot: {e}")
            return None

    def save_evidence_clip(
        self,
        event_id: str,
        event_timestamp: float,
        pre_seconds: int = 10,
        post_seconds: int = 10,
        output_fps: int = 25
    ) -> Optional[str]:
        """Export an MP4/AVI clip spanning [event_time - pre_seconds] to [event_time + post_seconds]."""
        start_ts = event_timestamp - pre_seconds
        end_ts = event_timestamp + post_seconds

        frames = self.get_window(start_ts, end_ts)
        if not frames:
            logger.warning(f"No frames found for window [{start_ts}, {end_ts}]")
            return None

        filename = f"{self.camera_id}_{event_id}_evidence.mp4"
        filepath = os.path.join(self.evidence_dir, filename)

        h, w = frames[0][1].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(filepath, fourcc, output_fps, (w, h))

        for _, f in frames:
            if f.shape[:2] == (h, w):
                out.write(f)

        out.release()
        logger.info(f"[{self.camera_id}] Generated evidence clip: {filepath} ({len(frames)} frames)")
        return filepath
