"""Unit tests for Video Quality Analyzer and Health Telemetry."""
import numpy as np
from apps.inference.pipeline.quality_analyzer import VideoQualityAnalyzer


def test_quality_analysis_normal_frame():
    analyzer = VideoQualityAnalyzer(camera_id="CAM-01")
    # Generate textured frame
    frame = np.random.randint(50, 200, (480, 640, 3), dtype=np.uint8)
    metrics = analyzer.analyze_frame(frame)

    assert metrics.camera_id == "CAM-01"
    assert metrics.status in ["online", "degraded"]
    assert metrics.brightness_score > 0
    assert metrics.contrast_score > 0
    assert metrics.is_frozen is False


def test_quality_analysis_frozen_frame():
    analyzer = VideoQualityAnalyzer(camera_id="CAM-01")
    # Same frame twice
    static_frame = np.full((480, 640, 3), 128, dtype=np.uint8)
    analyzer.analyze_frame(static_frame)
    metrics = analyzer.analyze_frame(static_frame)

    assert metrics.is_frozen is True
    assert metrics.status == "frozen"


def test_quality_analysis_offline_frame():
    analyzer = VideoQualityAnalyzer(camera_id="CAM-01")
    metrics = analyzer.analyze_frame(None)
    assert metrics.status == "offline"
    assert metrics.fps == 0.0
