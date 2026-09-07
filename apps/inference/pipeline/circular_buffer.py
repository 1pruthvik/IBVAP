"""Circular frame buffer for pre- and post-event evidence clip generation."""
import time
from collections import deque
from typing import List, Tuple, Optional
import numpy as np


class CircularFrameBuffer:
    """Ring buffer maintaining recent N seconds of frames for incident extraction."""

    def __init__(self, max_seconds: int = 30, fps: int = 25):
        self.max_seconds = max_seconds
        self.fps = fps
        self.capacity = max_seconds * fps
        self.buffer: deque = deque(maxlen=self.capacity)

    def add_frame(self, frame: np.ndarray, timestamp: Optional[float] = None):
        """Append a frame with its timestamp to the circular buffer."""
        ts = timestamp if timestamp is not None else time.time()
        self.buffer.append((ts, frame))

    def get_window(self, start_time: float, end_time: float) -> List[Tuple[float, np.ndarray]]:
        """Extract frames within the specified time window."""
        return [item for item in self.buffer if start_time <= item[0] <= end_time]

    def get_all_frames(self) -> List[Tuple[float, np.ndarray]]:
        """Return all currently buffered frames."""
        return list(self.buffer)
