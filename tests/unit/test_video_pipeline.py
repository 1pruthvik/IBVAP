"""Unit tests for Video Ingestion and Stream Reader."""
import time
import numpy as np
from apps.inference.pipeline.video_ingestion import VideoStreamReader
from apps.inference.pipeline.frame_scheduler import FrameScheduler


def test_synthetic_stream_ingestion():
    reader = VideoStreamReader(
        camera_id="TEST-CAM",
        source="non_existent_file.mp4",
        use_synthetic_fallback=True,
        synthetic_fps=30
    )
    reader.start()
    try:
        # Give worker a moment to generate synthetic frames
        time.sleep(0.2)
        success, frame, ts = reader.get_latest_frame(timeout=1.0)
        assert success is True
        assert frame is not None
        assert isinstance(frame, np.ndarray)
        assert frame.shape == (480, 640, 3)
    finally:
        reader.stop()


def test_frame_scheduler_risk_throttling():
    scheduler = FrameScheduler()
    cam_id = "CAM-01"

    # LOW risk -> 5 FPS -> min interval 0.2s
    scheduler.set_risk_level(cam_id, "LOW")
    t0 = 100.0
    assert scheduler.should_process_frame(cam_id, timestamp=t0) is True
    assert scheduler.should_process_frame(cam_id, timestamp=t0 + 0.05) is False
    assert scheduler.should_process_frame(cam_id, timestamp=t0 + 0.21) is True

    # CRITICAL risk -> 25 FPS -> min interval 0.04s
    scheduler.set_risk_level(cam_id, "CRITICAL")
    t1 = 200.0
    assert scheduler.should_process_frame(cam_id, timestamp=t1) is True
    assert scheduler.should_process_frame(cam_id, timestamp=t1 + 0.05) is True
