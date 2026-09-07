"""Camera Health and Video Quality Analyzer for IBVAP.

Monitors real-time telemetry:
- Blur & Sharpness using Laplacian variance
- Brightness, Contrast & Histogram distribution
- Frozen-frame detection via temporal frame differencing
- FPS, latency & dropped frames telemetry
"""
import time
from typing import Dict, Optional, Tuple
import cv2
import numpy as np
from pydantic import BaseModel, Field


class CameraHealthMetrics(BaseModel):
    """Camera health & quality telemetry packet conforming to IBVAP standard."""
    camera_id: str
    status: str = Field(..., description="online, degraded, offline, frozen")
    fps: float = Field(default=0.0, description="Measured real-time frames per second")
    latency_ms: float = Field(default=0.0, description="Frame processing latency in milliseconds")
    blur_score: float = Field(default=0.0, description="Laplacian variance sharpness metric")
    brightness_score: float = Field(default=0.0, description="Mean pixel intensity (0-255)")
    contrast_score: float = Field(default=0.0, description="Standard deviation of pixel intensity")
    is_frozen: bool = Field(default=False, description="True if stream appears frozen")
    is_poor_quality: bool = Field(default=False, description="True if degraded quality flagged")
    dropped_frames: int = Field(default=0, description="Cumulative dropped frames count")
    timestamp: float = Field(default_factory=time.time)


class VideoQualityAnalyzer:
    """Computes quality metrics and tracks camera health."""

    def __init__(
        self,
        camera_id: str,
        blur_threshold: float = 100.0,
        frozen_diff_threshold: float = 0.5,
        min_brightness: float = 30.0,
        max_brightness: float = 235.0,
    ):
        self.camera_id = camera_id
        self.blur_threshold = blur_threshold
        self.frozen_diff_threshold = frozen_diff_threshold
        self.min_brightness = min_brightness
        self.max_brightness = max_brightness

        self.last_gray_frame: Optional[np.ndarray] = None
        self.last_frame_time: Optional[float] = None
        self.frame_count: int = 0
        self.fps_window_start: float = time.time()
        self.fps_window_frames: int = 0
        self.current_fps: float = 0.0
        self.dropped_frames: int = 0

    def analyze_frame(
        self,
        frame: np.ndarray,
        frame_timestamp: Optional[float] = None,
        latency_ms: float = 0.0
    ) -> CameraHealthMetrics:
        """Analyze a frame and return its health & quality metrics."""
        now = frame_timestamp if frame_timestamp is not None else time.time()
        self.frame_count += 1
        self.fps_window_frames += 1

        # Calculate FPS over a 1.0-second sliding window
        elapsed = now - self.fps_window_start
        if elapsed >= 1.0:
            self.current_fps = round(self.fps_window_frames / elapsed, 1)
            self.fps_window_frames = 0
            self.fps_window_start = now

        if frame is None or frame.size == 0:
            return CameraHealthMetrics(
                camera_id=self.camera_id,
                status="offline",
                fps=0.0,
                latency_ms=latency_ms,
                dropped_frames=self.dropped_frames,
                timestamp=now
            )

        # Convert to grayscale for mathematical analysis
        if len(frame.shape) == 3 and frame.shape[2] == 3:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        else:
            gray = frame

        # 1. Blur / Sharpness calculation (Laplacian variance)
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        blur_score = round(float(laplacian_var), 2)

        # 2. Brightness and Contrast
        mean_val, std_val = cv2.meanStdDev(gray)
        brightness_score = round(float(mean_val[0][0]), 2)
        contrast_score = round(float(std_val[0][0]), 2)

        # 3. Frozen Frame Detection
        is_frozen = False
        if self.last_gray_frame is not None and self.last_gray_frame.shape == gray.shape:
            frame_diff = cv2.absdiff(self.last_gray_frame, gray)
            mean_diff = float(np.mean(frame_diff))
            if mean_diff < self.frozen_diff_threshold:
                is_frozen = True

        self.last_gray_frame = gray.copy()
        self.last_frame_time = now

        # 4. Quality & Degradation status evaluation
        is_blurry = blur_score < self.blur_threshold
        is_extreme_light = brightness_score < self.min_brightness or brightness_score > self.max_brightness
        is_low_contrast = contrast_score < 15.0

        is_poor_quality = is_blurry or is_extreme_light or is_low_contrast

        if is_frozen:
            status = "frozen"
        elif is_poor_quality:
            status = "degraded"
        else:
            status = "online"

        return CameraHealthMetrics(
            camera_id=self.camera_id,
            status=status,
            fps=self.current_fps,
            latency_ms=round(latency_ms, 2),
            blur_score=blur_score,
            brightness_score=brightness_score,
            contrast_score=contrast_score,
            is_frozen=is_frozen,
            is_poor_quality=is_poor_quality,
            dropped_frames=self.dropped_frames,
            timestamp=now
        )

    def record_dropped_frame(self):
        """Increment dropped frame counter."""
        self.dropped_frames += 1
