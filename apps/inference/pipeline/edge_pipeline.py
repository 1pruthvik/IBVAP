"""Edge Pipeline Orchestrator for IBVAP.

Coordinates:
- Multi-camera video ingestion
- Quality and health telemetry
- Adaptive risk-based frame scheduling
- Frame delivery to AI detector (Sravani's module)
- Threat scoring & Circular buffer evidence extraction (Ujwal + Pruthvik integration)
"""
import time
import logging
from typing import Dict, Optional, Callable, List
import numpy as np

from .camera_manager import CameraManager
from .quality_analyzer import CameraHealthMetrics
from .frame_scheduler import FrameScheduler
from .circular_buffer import CircularFrameBuffer

logger = logging.getLogger(__name__)


class EdgePipelineOrchestrator:
    """Central edge coordinator managing ingestion, quality analysis, and evidence buffers."""

    def __init__(
        self,
        config_path: str = "configs/cameras.yaml",
        use_synthetic_fallback: bool = False,
        on_frame_callback: Optional[Callable[[str, np.ndarray, float], None]] = None,
        on_evidence_saved_callback: Optional[Callable[[str, str, str], None]] = None
    ):
        self.camera_manager = CameraManager(config_path=config_path, use_synthetic_fallback=use_synthetic_fallback)
        self.scheduler = FrameScheduler()
        self.buffers: Dict[str, CircularFrameBuffer] = {}
        self.on_frame_callback = on_frame_callback
        self.on_evidence_saved_callback = on_evidence_saved_callback
        self.is_running = False

    def start(self):
        """Start all camera ingestion streams and initialize circular buffers."""
        self.camera_manager.start_all()
        for cam_id in self.camera_manager.get_all_camera_ids():
            self.buffers[cam_id] = CircularFrameBuffer(camera_id=cam_id, max_seconds=30)
        self.is_running = True
        logger.info("Edge Pipeline Orchestrator started successfully.")

    def stop(self):
        """Stop edge pipeline and release camera streams."""
        self.is_running = False
        self.camera_manager.stop_all()
        logger.info("Edge Pipeline Orchestrator stopped.")

    def process_step(self) -> Dict[str, Optional[CameraHealthMetrics]]:
        """Perform one non-blocking tick across all managed camera streams."""
        telemetry: Dict[str, Optional[CameraHealthMetrics]] = {}

        for cam_id in self.camera_manager.get_all_camera_ids():
            start_t = time.time()
            ok, frame, ts = self.camera_manager.get_frame(cam_id, timeout=0.01)

            if ok and frame is not None:
                # 1. Add to circular buffer for evidence recording
                if cam_id in self.buffers:
                    self.buffers[cam_id].add_frame(frame, ts)

                # 2. Analyze quality & compute latency
                latency_ms = (time.time() - start_t) * 1000.0
                metrics = self.camera_manager.get_health_telemetry(cam_id, frame, latency_ms)
                telemetry[cam_id] = metrics

                # 3. Check adaptive frame scheduler for AI processing
                if self.scheduler.should_process_frame(cam_id, ts):
                    if self.on_frame_callback:
                        try:
                            self.on_frame_callback(cam_id, frame, ts)
                        except Exception as e:
                            logger.error(f"Error in on_frame_callback for {cam_id}: {e}")
            else:
                telemetry[cam_id] = self.camera_manager.get_health_telemetry(cam_id)

        return telemetry

    def trigger_evidence_capture(
        self,
        camera_id: str,
        event_id: str,
        event_time: float,
        pre_seconds: int = 5,
        post_seconds: int = 10
    ) -> Optional[str]:
        """Trigger automated 15-second evidence clip (5s pre + 10s post) and snapshot."""
        buf = self.buffers.get(camera_id)
        if not buf:
            return None

        # 1. Save instantaneous high-res forensic snapshot
        snapshot_path = buf.save_snapshot(event_id)

        # 2. Schedule automated 15-second evidence clip
        def on_clip_complete(clip_path: str):
            if self.on_evidence_saved_callback:
                self.on_evidence_saved_callback(event_id, snapshot_path or "", clip_path)

        buf.schedule_evidence_clip(
            event_id=event_id,
            event_timestamp=event_time,
            pre_seconds=pre_seconds,
            post_seconds=post_seconds,
            callback=on_clip_complete
        )

        return snapshot_path

    def update_camera_risk(self, camera_id: str, severity: str):
        """Update threat severity level to adapt frame rate (LOW -> 5 FPS, CRITICAL -> 25 FPS)."""
        self.scheduler.set_risk_level(camera_id, severity)
