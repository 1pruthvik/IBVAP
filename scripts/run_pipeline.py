"""Pipeline Runner CLI for IBVAP Edge Stream Ingestion, Threat Detection, and Real-Time Live Feeds."""
import argparse
import json
import logging
import os
import sys
import time
import urllib.request
import threading
from datetime import datetime, timezone
from typing import Optional, Dict, List

# Add workspace root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from apps.inference.tracker import TrackObject, ByteTrackTracker
from apps.inference.detector.detector import ObjectDetector
from apps.inference.pipeline.orchestrator import CoreAIOrchestrator
from apps.inference.reid.schemas import TrackObservation
from apps.inference.evidence.schemas import EvidenceCandidate
from apps.inference.pipeline.edge_pipeline import EdgePipelineOrchestrator

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("IBVAP-Realtime")


def post_event_to_backend(event_dict: dict, backend_url: str = "http://localhost:8000/api/v1/events"):
    """Non-blocking HTTP post of threat event to backend ingestion endpoint."""
    def _send():
        try:
            req = urllib.request.Request(
                backend_url,
                data=json.dumps(event_dict).encode("utf-8"),
                headers={"Content-Type": "application/json", "X-IBVAP-Key": "dev-insecure-secret-key-change-in-prod"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                pass
        except Exception:
            pass  # Fail gracefully if backend is offline

    threading.Thread(target=_send, daemon=True).start()


def run_live_edge_pipeline(
    config_path: str = "configs/cameras.yaml",
    backend_url: str = "http://localhost:8000/api/v1/events",
    rtsp_url: Optional[str] = None,
    camera_id: str = "CAM-01",
    use_synthetic: bool = False
):
    """Run continuous multi-camera real-time edge ingestion, YOLO detection, and threat loop on live footage."""
    print("=" * 75)
    print("  IBVAP - Intelligent Border Video Analytics Platform (Real-Time Live Mode)")
    print("  Live Multi-Camera Edge AI Ingestion & Threat Intelligence Engine")
    print("=" * 75)

    detector = ObjectDetector(model_path="yolo11n.pt", conf_threshold=0.35)
    detector.load_model()
    ai_orchestrator = CoreAIOrchestrator()

    trackers: dict[str, ByteTrackTracker] = {}
    last_print_time: dict[str, float] = {}

    def on_frame(cam_id: str, frame, ts: float):
        # 1. Run YOLO object detection on the real video frame
        detections = []
        if detector.model is not None and frame is not None:
            try:
                detections = detector.detect(frame)
            except Exception as e:
                logger.debug(f"Detector error on {cam_id}: {e}")
                detections = []

        # 2. Get or create ByteTrack tracker for this camera stream
        if cam_id not in trackers:
            trackers[cam_id] = ByteTrackTracker(track_high_thresh=0.25, track_low_thresh=0.1)

        # 3. Update tracker with real detections
        ts_iso = datetime.fromtimestamp(ts).isoformat()
        tracks = trackers[cam_id].update(detections, camera_id=cam_id, timestamp=ts_iso)

        # 4. If no objects are currently present in live feed, maintain scene clear state
        if not tracks:
            edge_orchestrator.scheduler.set_risk_level(cam_id, "LOW")
            now = time.time()
            if now - last_print_time.get(cam_id, 0.0) > 4.0:
                last_print_time[cam_id] = now
                print(f"[{cam_id}] Live Stream Active | Scene Clear (0 targets detected)")
            return

        # 5. Process each active detected track through the Core AI Orchestrator
        for track in tracks:
            event = ai_orchestrator.process_track(track)

            # Adapt FPS scheduling priority based on risk
            edge_orchestrator.scheduler.set_risk_level(cam_id, event.severity)

            # Trigger automated evidence clip if High/Critical threat
            if event.severity in ["HIGH", "CRITICAL"]:
                edge_orchestrator.trigger_evidence_capture(
                    camera_id=cam_id,
                    event_id=event.event_id,
                    event_time=ts,
                )

            # Post event to backend API / WebSocket stream
            post_event_to_backend(event.model_dump(), backend_url=backend_url)

            # Real-time console telemetry
            now = time.time()
            if now - last_print_time.get(cam_id, 0.0) > 1.0:
                last_print_time[cam_id] = now
                reasons_str = ", ".join(event.human_reasons) if event.human_reasons else "Monitored Movement"
                print(
                    f"[{cam_id}] "
                    f"Target: {event.track_id} ({event.object_type.upper()}) | "
                    f"THREAT: {event.threat_score:02d}/100 [{event.severity}] | "
                    f"Zone: {event.zone or 'Outer'} | "
                    f"TTF: {f'{event.ttf_seconds:.1f}s' if event.ttf_seconds else 'N/A'} | "
                    f"Reasons: {reasons_str}"
                )

    edge_orchestrator = EdgePipelineOrchestrator(
        config_path=config_path,
        use_synthetic_fallback=use_synthetic,
        on_frame_callback=on_frame,
    )

    # If direct RTSP URL / video source is provided on CLI, register it directly
    if rtsp_url:
        edge_orchestrator.camera_manager.add_camera(
            camera_id=camera_id,
            name=f"Live Stream {camera_id}",
            source=rtsp_url,
            fps=25,
            enabled=True
        )

    try:
        edge_orchestrator.start()
        print(f"[+] Real-time AI pipeline actively analyzing live footage...")
        if rtsp_url:
            print(f"[+] Direct stream source: {rtsp_url} ({camera_id})")
        else:
            print(f"[+] Cameras loaded from {config_path}")
        print("[+] Broadcasting live telemetry to Dashboard at ws://localhost:8000/ws/events")
        print("[+] Press Ctrl+C to stop.\n")
        while True:
            edge_orchestrator.process_step()
            time.sleep(0.005)
    except KeyboardInterrupt:
        print("\n[*] Stopping real-time pipeline...")
    finally:
        edge_orchestrator.stop()
        print("[+] Clean shutdown complete.")


def run_synthetic_demo(scenario: str = "critical", camera_id: str = "CAM-01"):
    """Run an instant explainable synthetic demonstration scenario."""
    print("=" * 70)
    print("  IBVAP - Intelligent Border Video Analytics Platform")
    print(f"  SCENARIO RUNNER: [{scenario.upper()}] on [{camera_id}]")
    print("=" * 70)

    orchestrator = CoreAIOrchestrator()
    t_start = time.time()

    if scenario == "benign":
        track = TrackObject(
            track_id="P101",
            object_type="person",
            bbox=(20, 20, 60, 100),
            confidence=0.92,
            camera_id=camera_id,
            timestamp=datetime.now().isoformat(),
        )
        event = orchestrator.process_track(track)
    elif scenario == "restricted":
        track = TrackObject(
            track_id="P102",
            object_type="person",
            bbox=(200, 250, 300, 450),
            confidence=0.95,
            camera_id=camera_id,
            timestamp=datetime.now().isoformat(),
        )
        event = orchestrator.process_track(track)
    else:  # critical
        orchestrator.process_track(
            TrackObject(
                track_id="P104",
                object_type="person",
                bbox=(200, 270, 300, 370),
                confidence=0.92,
                camera_id=camera_id,
                timestamp="2026-09-07T22:30:00",
            )
        )
        cand_obs = [
            TrackObservation(
                camera_id="CAM-02",
                track_id="P203",
                timestamp_epoch=datetime.fromisoformat("2026-09-07T22:30:15").timestamp(),
                bbox=(200, 200, 300, 400),
                feature_vector=[0.1] * 64,
                confidence=0.88,
            )
        ]
        track = TrackObject(
            track_id="P104",
            object_type="person",
            bbox=(200, 315, 300, 415),
            confidence=0.94,
            camera_id=camera_id,
            timestamp="2026-09-07T22:30:25",
        )
        event = orchestrator.process_track(
            track=track,
            candidate_observations=cand_obs,
        )

    latency_ms = (time.time() - t_start) * 1000.0

    print(f"\n[EVENT OUTPUT]")
    print(f"  Event ID:             {event.event_id}")
    print(f"  Status:               {event.status}")
    print(f"  Primary Camera:       {event.camera_id}")
    print(f"  Track ID:             {event.track_id} ({event.object_type.upper()})")
    print(f"  Detection Confidence: {event.confidence * 100:.1f}%")
    print(f"  THREAT SCORE:         {event.threat_score} / 100")
    print(f"  SEVERITY:             {event.severity}")
    print(f"  Zone:                 {event.zone or 'None'}")
    print(f"  Direction:            {event.direction}")
    print(f"  Processing Latency:   {latency_ms:.2f} ms")
    print(f"\n[EXPLAINABLE REASONS]")
    if event.human_reasons:
        for idx, reason in enumerate(event.human_reasons, 1):
            print(f"  {idx}. {reason}")
    print("\n" + "=" * 70)


def main():
    parser = argparse.ArgumentParser(description="IBVAP Real-Time Pipeline CLI Runner")
    parser.add_argument("--demo", action="store_true", help="Run instant single-step scenario demo instead of live continuous loop")
    parser.add_argument("--camera", type=str, default="CAM-01", help="Camera ID (e.g. CAM-01)")
    parser.add_argument(
        "--demo-scenario",
        type=str,
        default="critical",
        choices=["critical", "restricted", "benign"],
        help="Synthetic demonstration scenario",
    )
    parser.add_argument("--config", type=str, default="configs/cameras.yaml", help="Path to cameras configuration YAML")
    parser.add_argument("--rtsp", "--source", dest="rtsp_url", type=str, default=None, help="Direct RTSP URL, webcam index (0), or video file path for live analysis")
    parser.add_argument("--backend-url", type=str, default="http://localhost:8000/api/v1/events", help="Backend threat event API endpoint")
    parser.add_argument("--synthetic", action="store_true", default=False, help="Enable synthetic fallback frames if camera is offline")
    args = parser.parse_args()

    if args.demo:
        run_synthetic_demo(scenario=args.demo_scenario, camera_id=args.camera)
    else:
        run_live_edge_pipeline(
            config_path=args.config,
            backend_url=args.backend_url,
            rtsp_url=args.rtsp_url,
            camera_id=args.camera,
            use_synthetic=args.synthetic,
        )


if __name__ == "__main__":
    main()
