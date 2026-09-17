"""Operational hours and night-time contextual analysis."""
from datetime import datetime, time
from typing import Optional, Union
import numpy as np


def parse_time_str(time_str: str) -> time:
    """Parse HH:MM string to time object."""
    parts = time_str.strip().split(":")
    hour = int(parts[0])
    minute = int(parts[1]) if len(parts) > 1 else 0
    return time(hour, minute)


def compute_frame_luminance(frame: Optional[np.ndarray]) -> float:
    """Compute mean perceptual luminance (0-255) from an image frame.
    
    Standard RGB to Luminance formula: Y = 0.299*R + 0.587*G + 0.114*B.
    """
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
        return 128.0
    try:
        if len(frame.shape) == 2:
            return float(np.mean(frame))
        elif len(frame.shape) == 3:
            # OpenCV frames are BGR
            b = frame[:, :, 0].astype(np.float32)
            g = frame[:, :, 1].astype(np.float32)
            r = frame[:, :, 2].astype(np.float32)
            lum = 0.114 * b + 0.587 * g + 0.299 * r
            return float(np.mean(lum))
    except Exception:
        pass
    return 128.0


def is_night(
    timestamp_input: Optional[Union[str, float, datetime]] = None,
    frame: Optional[np.ndarray] = None,
    night_start_str: str = "19:00",
    night_end_str: str = "06:00",
    luminance_night_threshold: float = 48.0,
) -> bool:
    """Determine whether a given timestamp or video frame represents night-time/low-light context.
    
    Handles midnight crossover (e.g., 19:00 to 06:00) and optical low-light sensor conditions.
    """
    # 1. Optical / Visual Frame Luminance Check
    if frame is not None:
        mean_lum = compute_frame_luminance(frame)
        if mean_lum < luminance_night_threshold:
            return True

    # 2. Clock-based Operational Hours Check
    if timestamp_input is None:
        dt = datetime.now()
    elif isinstance(timestamp_input, datetime):
        dt = timestamp_input
    elif isinstance(timestamp_input, (int, float)):
        dt = datetime.fromtimestamp(timestamp_input)
    elif isinstance(timestamp_input, str):
        # Try parsing ISO 8601 or standard string
        try:
            dt = datetime.fromisoformat(timestamp_input.replace("Z", "+00:00"))
        except ValueError:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%H:%M:%S"):
                try:
                    dt = datetime.strptime(timestamp_input, fmt)
                    break
                except ValueError:
                    pass
            else:
                dt = datetime.now()
    else:
        dt = datetime.now()

    check_time = dt.time()
    start_t = parse_time_str(night_start_str)
    end_t = parse_time_str(night_end_str)

    if start_t <= end_t:
        return start_t <= check_time <= end_t
    else:
        return check_time >= start_t or check_time <= end_t
