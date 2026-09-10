"""Camera Manager for multi-camera stream coordination in IBVAP."""
import os
import yaml
import logging
from typing import Dict, List, Optional, Tuple
import numpy as np

from .video_ingestion import VideoStreamReader
from .quality_analyzer import VideoQualityAnalyzer, CameraHealthMetrics

logger = logging.getLogger(__name__)


class CameraConfig:
    def __init__(self, camera_id: str, name: str, source: str, enabled: bool = True, fps: int = 25, **kwargs):
        self.camera_id = camera_id
        self.name = name
        self.source = source
        self.enabled = enabled
        self.fps = fps
        self.extra = kwargs


class CameraManager:
    """Manages ingestion streams and quality telemetry across all border cameras."""

    def __init__(self, config_path: str = "configs/cameras.yaml", use_synthetic_fallback: bool = False):
        self.config_path = config_path
        self.use_synthetic_fallback = use_synthetic_fallback
        self.readers: Dict[str, VideoStreamReader] = {}
        self.analyzers: Dict[str, VideoQualityAnalyzer] = {}
        self.configs: Dict[str, CameraConfig] = {}

    def load_configs(self) -> List[CameraConfig]:
        """Load camera definitions from YAML configuration file."""
        if not os.path.exists(self.config_path):
            logger.info(f"Config path {self.config_path} not found.")
            return []

        with open(self.config_path, "r") as f:
            data = yaml.safe_load(f) or {}

        cams = []
        for item in data.get("cameras", []) or []:
            cfg = CameraConfig(**item)
            self.configs[cfg.camera_id] = cfg
            cams.append(cfg)
        return cams

    def add_camera(self, camera_id: str, name: str, source: str, fps: int = 25, enabled: bool = True):
        """Dynamically add or override a camera stream source."""
        cfg = CameraConfig(camera_id=camera_id, name=name, source=source, enabled=enabled, fps=fps)
        self.configs[camera_id] = cfg
        if camera_id in self.readers:
            self.readers[camera_id].stop()
        if enabled:
            reader = VideoStreamReader(
                camera_id=camera_id,
                source=source,
                use_synthetic_fallback=self.use_synthetic_fallback,
                synthetic_fps=fps
            )
            analyzer = VideoQualityAnalyzer(camera_id=camera_id)
            self.readers[camera_id] = reader
            self.analyzers[camera_id] = analyzer
            reader.start()
            logger.info(f"Dynamically registered camera {camera_id} -> {source}")

    def start_all(self):
        """Initialize and start ingestion threads for all enabled cameras."""
        if not self.configs:
            self.load_configs()

        for cam_id, cfg in self.configs.items():
            if cfg.enabled and cam_id not in self.readers:
                reader = VideoStreamReader(
                    camera_id=cam_id,
                    source=cfg.source,
                    use_synthetic_fallback=self.use_synthetic_fallback,
                    synthetic_fps=cfg.fps
                )
                analyzer = VideoQualityAnalyzer(camera_id=cam_id)
                self.readers[cam_id] = reader
                self.analyzers[cam_id] = analyzer
                reader.start()

        logger.info(f"Camera Manager running with {len(self.readers)} active streams.")

    def stop_all(self):
        """Stop all active camera ingestion threads."""
        for cam_id, reader in self.readers.items():
            reader.stop()
        self.readers.clear()
        self.analyzers.clear()
        logger.info("All camera ingestion streams stopped.")

    def get_frame(self, camera_id: str, timeout: float = 0.05) -> Tuple[bool, Optional[np.ndarray], float]:
        """Get latest frame from specific camera."""
        reader = self.readers.get(camera_id)
        if not reader:
            return False, None, 0.0
        return reader.get_latest_frame(timeout=timeout)

    def get_health_telemetry(self, camera_id: str, frame: Optional[np.ndarray] = None, latency_ms: float = 0.0) -> CameraHealthMetrics:
        """Analyze current frame or generate health status."""
        analyzer = self.analyzers.get(camera_id)
        if not analyzer:
            return CameraHealthMetrics(camera_id=camera_id, status="offline")
        
        if frame is None:
            return CameraHealthMetrics(
                camera_id=camera_id,
                status="online" if self.readers.get(camera_id, None) and self.readers[camera_id].is_connected else "offline",
                fps=analyzer.current_fps,
                dropped_frames=analyzer.dropped_frames
            )
        
        return analyzer.analyze_frame(frame=frame, latency_ms=latency_ms)

    def get_all_camera_ids(self) -> List[str]:
        """Return list of all registered camera IDs."""
        return list(self.readers.keys())
