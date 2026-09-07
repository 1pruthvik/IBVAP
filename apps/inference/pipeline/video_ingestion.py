"""Video ingestion and auto-reconnecting stream reader for RTSP and MP4."""
import time
import logging
from typing import Optional, Generator, Tuple
import cv2
import numpy as np

logger = logging.getLogger(__name__)


class VideoStreamReader:
    """Manages resilient video ingestion from RTSP or local MP4 files."""

    def __init__(self, camera_id: str, source: str, reconnect_interval_sec: float = 3.0):
        self.camera_id = camera_id
        self.source = source
        self.reconnect_interval_sec = reconnect_interval_sec
        self.cap: Optional[cv2.VideoCapture] = None
        self.is_running = False

    def connect(self) -> bool:
        """Attempt connection to video stream."""
        try:
            self.cap = cv2.VideoCapture(self.source)
            return self.cap.isOpened()
        except Exception as e:
            logger.error(f"Failed to open video source {self.source} for {self.camera_id}: {e}")
            return False

    def read_frames(self) -> Generator[Tuple[bool, Optional[np.ndarray], float], None, None]:
        """Yields (success, frame, timestamp) continually with reconnect handling."""
        self.is_running = True
        while self.is_running:
            if self.cap is None or not self.cap.isOpened():
                logger.warning(f"Reconnecting stream for {self.camera_id}...")
                if not self.connect():
                    time.sleep(self.reconnect_interval_sec)
                    yield False, None, time.time()
                    continue

            ret, frame = self.cap.read()
            if not ret or frame is None:
                # End of file or stream disconnect
                logger.warning(f"Stream read failed for {self.camera_id}")
                self.release()
                time.sleep(self.reconnect_interval_sec)
                yield False, None, time.time()
                continue

            yield True, frame, time.time()

    def release(self):
        """Release underlying OpenCV VideoCapture."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None

    def stop(self):
        """Stop video ingestion loop."""
        self.is_running = False
        self.release()
