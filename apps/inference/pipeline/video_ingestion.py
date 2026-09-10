"""Resilient Video Ingestion Layer for IBVAP.

Features:
- Multi-threaded non-blocking ingestion for RTSP & MP4 files.
- Thread-safe frame queue with bounded memory (drop-oldest policy to prevent latency build-up).
- Exponential backoff auto-reconnection for lost streams.
- Synthetic stream fallback for offline edge testing and verification.
"""
import os
import time
import logging
import threading
from queue import Queue, Empty, Full
from typing import Optional, Tuple
import cv2
import numpy as np

logger = logging.getLogger(__name__)


class VideoStreamReader:
    """Threaded, resilient video ingestion worker for a single camera stream."""

    def __init__(
        self,
        camera_id: str,
        source: str,
        queue_size: int = 30,
        reconnect_delay_sec: float = 2.0,
        max_reconnect_delay_sec: float = 30.0,
        use_synthetic_fallback: bool = False,
        synthetic_fps: int = 25
    ):
        self.camera_id = camera_id
        self.source = source
        self.queue_size = queue_size
        self.reconnect_delay_sec = reconnect_delay_sec
        self.max_reconnect_delay_sec = max_reconnect_delay_sec
        self.use_synthetic_fallback = use_synthetic_fallback
        self.synthetic_fps = synthetic_fps

        self.frame_queue: Queue = Queue(maxsize=queue_size)
        self.is_running = False
        self._thread: Optional[threading.Thread] = None
        self.cap: Optional[cv2.VideoCapture] = None
        self.is_connected = False
        self.total_frames_read = 0
        self.dropped_frames = 0
        self.last_frame_timestamp = 0.0

    def start(self):
        """Start the background ingestion thread."""
        if self.is_running:
            return
        self.is_running = True
        self._thread = threading.Thread(target=self._ingestion_loop, name=f"Ingest-{self.camera_id}", daemon=True)
        self._thread.start()
        logger.info(f"[{self.camera_id}] Video ingestion worker started for {self.source}")

    def stop(self):
        """Stop ingestion worker and release resources."""
        self.is_running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._release_capture()
        logger.info(f"[{self.camera_id}] Video ingestion worker stopped.")

    def _connect(self) -> bool:
        """Attempt to open video stream (RTSP, HTTP, webcam device, or video file)."""
        self._release_capture()
        if not self.source or self.source == "synthetic":
            self.is_connected = False
            return False

        # Check if source is a numeric camera index (e.g. webcam 0, 1)
        is_device_index = isinstance(self.source, int) or (isinstance(self.source, str) and self.source.isdigit())

        # Fast fail if local file path does not exist
        if not is_device_index and not self.source.startswith(("rtsp://", "http://", "https://", "rtsps://")):
            if not os.path.exists(self.source):
                self.is_connected = False
                logger.warning(f"[{self.camera_id}] Video source path not found: {self.source}")
                return False

        try:
            if is_device_index:
                self.cap = cv2.VideoCapture(int(self.source))
            else:
                self.cap = cv2.VideoCapture(self.source)

            if self.cap and self.cap.isOpened():
                self.is_connected = True
                logger.info(f"[{self.camera_id}] Successfully opened stream: {self.source}")
                return True
        except Exception as e:
            logger.error(f"[{self.camera_id}] Connection error on {self.source}: {e}")

        self.is_connected = False
        return False

    def _release_capture(self):
        """Safely release VideoCapture."""
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None
        self.is_connected = False

    def _generate_synthetic_frame(self, frame_idx: int) -> np.ndarray:
        """Generate a clean synthetic test frame with motion and timestamp."""
        img = np.zeros((480, 640, 3), dtype=np.uint8)
        # Background gradient (dusk / night / day border simulation)
        img[:] = (35, 45, 30)
        # Simulated fence line
        cv2.line(img, (0, 350), (640, 350), (0, 165, 255), 2)
        cv2.putText(img, "VIRTUAL FENCE", (20, 340), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 1)

        # Simulated moving target
        x = int((frame_idx * 4) % 600) + 20
        y = 280 + int(np.sin(frame_idx * 0.05) * 40)
        cv2.rectangle(img, (x, y), (x + 30, y + 60), (0, 255, 0), 2)
        cv2.putText(img, "TEST-TARGET", (x - 10, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)

        # Header info
        ts_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        cv2.putText(img, f"CAMERA: {self.camera_id} | {ts_str}", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        return img

    def _ingestion_loop(self):
        """Continuous ingestion loop with reconnection handling."""
        current_delay = self.reconnect_delay_sec
        synthetic_idx = 0

        while self.is_running:
            if not self.is_connected:
                if not self._connect():
                    if self.use_synthetic_fallback:
                        # Fall back to synthetic frames
                        frame = self._generate_synthetic_frame(synthetic_idx)
                        synthetic_idx += 1
                        self._enqueue_frame(frame, time.time())
                        time.sleep(1.0 / self.synthetic_fps)
                        continue

                    time.sleep(current_delay)
                    current_delay = min(current_delay * 1.5, self.max_reconnect_delay_sec)
                    continue
                else:
                    current_delay = self.reconnect_delay_sec

            ret, frame = self.cap.read()
            if not ret or frame is None:
                # If local file, loop back to start for continuous demonstration
                if not isinstance(self.source, int) and not (isinstance(self.source, str) and self.source.isdigit()) and not self.source.startswith(("rtsp://", "http://", "https://", "rtsps://")) and os.path.exists(self.source):
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret, frame = self.cap.read()
                
                if not ret or frame is None:
                    logger.warning(f"[{self.camera_id}] Stream disconnected or reached EOF.")
                    self._release_capture()
                    continue

            now = time.time()
            self._enqueue_frame(frame, now)

    def _enqueue_frame(self, frame: np.ndarray, timestamp: float):
        """Enqueue frame with drop-oldest strategy to prevent pipeline backlog."""
        self.total_frames_read += 1
        self.last_frame_timestamp = timestamp

        try:
            self.frame_queue.put_nowait((timestamp, frame))
        except Full:
            # Drop the oldest frame to preserve real-time low latency
            try:
                self.frame_queue.get_nowait()
                self.dropped_frames += 1
                self.frame_queue.put_nowait((timestamp, frame))
            except (Empty, Full):
                pass

    def get_latest_frame(self, timeout: float = 0.1) -> Tuple[bool, Optional[np.ndarray], float]:
        """Fetch the latest frame from the queue."""
        try:
            ts, frame = self.frame_queue.get(timeout=timeout)
            return True, frame, ts
        except Empty:
            return False, None, time.time()
