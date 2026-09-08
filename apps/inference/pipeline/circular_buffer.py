"""Circular Frame Buffer & Automated Evidence Clip Generator for IBVAP.

Maintains a non-blocking in-memory circular ring buffer per camera stream.
Supports automated 15-second MP4 evidence clip generation:
  - 5 seconds PRE-ALERT (extracted from RAM buffer)
  - 10 seconds POST-ALERT (captured as incoming frames stream in)
"""
import os
import time
import logging
import threading
from collections import deque
from typing import List, Tuple, Optional, Callable, Dict
import cv2
import numpy as np

logger = logging.getLogger(__name__)


class PendingClipJob:
    """Tracks an in-flight evidence clip recording job spanning pre- and post-alert windows."""
    def __init__(
        self,
        event_id: str,
        event_timestamp: float,
        pre_seconds: int = 5,
        post_seconds: int = 10,
        output_fps: int = 25,
        callback: Optional[Callable[[str], None]] = None
    ):
        self.event_id = event_id
        self.event_timestamp = event_timestamp
        self.pre_seconds = pre_seconds
        self.post_seconds = post_seconds
        self.target_end_time = event_timestamp + post_seconds
        self.output_fps = output_fps
        self.callback = callback
        self.completed = False


class CircularFrameBuffer:
    """Thread-safe circular RAM frame buffer with scheduled 15-second evidence clip creation."""

    def __init__(
        self,
        camera_id: str,
        max_seconds: int = 30,
        fps: int = 25,
        evidence_dir: str = "data/evidence"
    ):
        self.camera_id = camera_id
        self.max_seconds = max_seconds
        self.fps = fps
        self.capacity = max_seconds * fps
        self.buffer: deque = deque(maxlen=self.capacity)
        self.evidence_dir = evidence_dir
        self.pending_jobs: List[PendingClipJob] = []
        self._lock = threading.Lock()
        os.makedirs(self.evidence_dir, exist_ok=True)

    def add_frame(self, frame: np.ndarray, timestamp: Optional[float] = None):
        """Add timestamped frame to the ring buffer and check pending clip jobs."""
        ts = timestamp if timestamp is not None else time.time()
        with self._lock:
            self.buffer.append((ts, frame.copy()))
            # Check if any scheduled clip job is ready to be written
            jobs_to_finalize = []
            for job in self.pending_jobs:
                if not job.completed and ts >= job.target_end_time:
                    job.completed = True
                    jobs_to_finalize.append(job)

            # Remove finished jobs from list
            self.pending_jobs = [j for j in self.pending_jobs if not j.completed]

        # Finalize clips asynchronously to avoid blocking video ingestion loop
        for job in jobs_to_finalize:
            threading.Thread(
                target=self._write_clip_job,
                args=(job,),
                daemon=True,
                name=f"ClipWriter-{job.event_id}"
            ).start()

    def get_window(self, start_time: float, end_time: float) -> List[Tuple[float, np.ndarray]]:
        """Extract all frames recorded between start_time and end_time."""
        with self._lock:
            return [(ts, f) for ts, f in self.buffer if start_time <= ts <= end_time]

    def save_snapshot(self, event_id: str, frame: Optional[np.ndarray] = None) -> Optional[str]:
        """Save a high-resolution forensic snapshot for the event."""
        if frame is None:
            with self._lock:
                if not self.buffer:
                    return None
                _, frame = self.buffer[-1]

        filename = f"{self.camera_id}_{event_id}_{int(time.time())}.jpg"
        filepath = os.path.join(self.evidence_dir, filename)
        try:
            cv2.imwrite(filepath, frame)
            logger.info(f"[{self.camera_id}] Saved forensic snapshot: {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"[{self.camera_id}] Failed to save snapshot: {e}")
            return None

    def schedule_evidence_clip(
        self,
        event_id: str,
        event_timestamp: float,
        pre_seconds: int = 5,
        post_seconds: int = 10,
        output_fps: int = 25,
        callback: Optional[Callable[[str], None]] = None
    ):
        """Schedule an automated 15-second evidence clip (5s pre-alert + 10s post-alert)."""
        job = PendingClipJob(
            event_id=event_id,
            event_timestamp=event_timestamp,
            pre_seconds=pre_seconds,
            post_seconds=post_seconds,
            output_fps=output_fps,
            callback=callback
        )
        with self._lock:
            self.pending_jobs.append(job)
        logger.info(f"[{self.camera_id}] Scheduled 15s evidence clip for {event_id} (Pre: {pre_seconds}s, Post: {post_seconds}s)")

    def save_evidence_clip(
        self,
        event_id: str,
        event_timestamp: float,
        pre_seconds: int = 5,
        post_seconds: int = 10,
        output_fps: int = 25
    ) -> Optional[str]:
        """Synchronously export an MP4 clip spanning [event_time - pre_seconds] to [event_time + post_seconds]."""
        start_ts = event_timestamp - pre_seconds
        end_ts = event_timestamp + post_seconds

        frames = self.get_window(start_ts, end_ts)
        if not frames:
            logger.warning(f"[{self.camera_id}] No frames found in window [{start_ts}, {end_ts}]")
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
        logger.info(f"[{self.camera_id}] Exported evidence clip: {filepath} ({len(frames)} frames)")
        return filepath

    def _write_clip_job(self, job: PendingClipJob):
        """Worker to render and write scheduled clip job."""
        filepath = self.save_evidence_clip(
            event_id=job.event_id,
            event_timestamp=job.event_timestamp,
            pre_seconds=job.pre_seconds,
            post_seconds=job.post_seconds,
            output_fps=job.output_fps
        )
        if filepath and job.callback:
            try:
                job.callback(filepath)
            except Exception as e:
                logger.error(f"Error in clip callback: {e}")

    def get_buffer_stats(self) -> Dict:
        """Return operational telemetry of the circular buffer."""
        with self._lock:
            frame_count = len(self.buffer)
            oldest_ts = self.buffer[0][0] if self.buffer else 0.0
            newest_ts = self.buffer[-1][0] if self.buffer else 0.0
            duration = max(0.0, newest_ts - oldest_ts)
            pending_count = len(self.pending_jobs)

        return {
            "camera_id": self.camera_id,
            "buffered_frames": frame_count,
            "capacity": self.capacity,
            "buffered_seconds": round(duration, 2),
            "pending_clip_jobs": pending_count
        }
