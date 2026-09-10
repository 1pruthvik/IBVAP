"""Unit tests for Circular Frame Buffer and Evidence Export."""
import os
import time
import numpy as np
from apps.inference.pipeline.circular_buffer import CircularFrameBuffer


def test_circular_buffer_capacity():
    buf = CircularFrameBuffer(camera_id="CAM-01", max_seconds=2, fps=10, evidence_dir="data/test_evidence")
    frame = np.zeros((100, 100, 3), dtype=np.uint8)

    # Add 30 frames (capacity is 20)
    for i in range(30):
        buf.add_frame(frame, timestamp=float(i))

    assert len(buf.buffer) == 20
    # First frame in buffer should be timestamp 10.0
    assert buf.buffer[0][0] == 10.0


def test_circular_buffer_window_and_snapshot():
    buf = CircularFrameBuffer(camera_id="CAM-01", max_seconds=5, fps=10, evidence_dir="data/test_evidence")
    frame = np.ones((100, 100, 3), dtype=np.uint8) * 100

    now = time.time()
    buf.add_frame(frame, timestamp=now - 2.0)
    buf.add_frame(frame, timestamp=now - 1.0)
    buf.add_frame(frame, timestamp=now)

    window = buf.get_window(now - 1.5, now + 0.5)
    assert len(window) == 2

    # Test snapshot export
    snapshot_path = buf.save_snapshot("EVT-TEST")
    assert snapshot_path is not None
    assert os.path.exists(snapshot_path)
    # Cleanup test artifact
    if os.path.exists(snapshot_path):
        os.remove(snapshot_path)


def test_scheduled_15s_evidence_clip():
    evidence_dir = "data/test_evidence"
    buf = CircularFrameBuffer(camera_id="CAM-TEST", max_seconds=30, fps=10, evidence_dir=evidence_dir)
    frame = np.zeros((120, 160, 3), dtype=np.uint8)

    t0 = 1000.0
    # Add 5 seconds pre-event frames: [995.0, 1000.0]
    for i in range(50):
        buf.add_frame(frame, timestamp=t0 - 5.0 + (i * 0.1))

    # Schedule 15s clip at t0 (5s pre, 10s post -> completes at t0 + 10s = 1010.0)
    clip_saved = []

    def clip_callback(path: str):
        clip_saved.append(path)

    buf.schedule_evidence_clip(
        event_id="EVT-15S",
        event_timestamp=t0,
        pre_seconds=5,
        post_seconds=10,
        callback=clip_callback
    )

    # Stream in frames up to t0 + 10.1s
    for i in range(101):
        buf.add_frame(frame, timestamp=t0 + (i * 0.1))

    # Wait for async worker thread to complete video rendering
    for _ in range(30):
        if len(clip_saved) > 0:
            break
        time.sleep(0.1)

    assert len(clip_saved) == 1
    assert os.path.exists(clip_saved[0])

    # Cleanup
    if os.path.exists(clip_saved[0]):
        os.remove(clip_saved[0])
