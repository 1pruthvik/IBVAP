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
