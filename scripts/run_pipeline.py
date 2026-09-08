"""Pipeline Runner CLI for IBVAP Edge Stream Ingestion, Threat Detection, and Live Demos."""
import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime

# Add workspace root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from apps.inference.tracker import TrackObject
from apps.inference.pipeline.orchestrator import CoreAIOrchestrator
from apps.inference.reid.schemas import TrackObservation
from apps.inference.evidence.schemas import EvidenceCandidate
from apps.inference.pipeline.edge_pipeline import EdgePipelineOrchestrator

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("IBVAP-Runner")


def run_synthetic_demo(scenario: str = "critical", camera_id: str = "CAM-01"):
    """Run an explainable synthetic demonstration scenario."""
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
        # Inside Buffer Zone Alpha [100, 200] to [500, 600]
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
        # Step 1: Initial position at night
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
        # Step 2: Approaching fence
        orchestrator.process_track(
            TrackObject(
                track_id="P104",
                object_type="person",
                bbox=(200, 295, 300, 395),
                confidence=0.94,
                camera_id=camera_id,
                timestamp="2026-09-07T22:30:10",
            )
        )
        # Step 3: Loitering near fence with supporting cross-camera and multi-cam evidence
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
        multi_cam_evidence = [
            EvidenceCandidate(
                camera_id=camera_id,
                track_id="P104",
                timestamp="2026-09-07T22:30:25",
                bbox=(200, 315, 300, 415),
                detection_confidence=0.85,
                sharpness_variance=60.0,
            ),
            EvidenceCandidate(
                camera_id="CAM-04",
                track_id="P104",
                timestamp="2026-09-07T22:30:25",
                bbox=(320, 180, 510, 620),
                detection_confidence=0.96,
                sharpness_variance=320.0,
            ),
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
            multi_camera_evidence=multi_cam_evidence,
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
    print(f"  Night Operation:      {event.night}")
    print(f"  Zone:                 {event.zone or 'None'}")
    print(f"  Direction:            {event.direction}")
    print(f"  Dwell Time:           {event.dwell_seconds or 0.0:.1f}s")
    print(f"  Near Virtual Fence:   {event.near_fence} (Distance: {event.distance_to_fence or 'N/A'} px)")
    print(f"  Estimated TTF:        {f'{event.ttf_seconds:.1f}s' if event.ttf_seconds else 'N/A'} ({event.ttf_status})")
    print(f"  Best Evidence Feed:   {event.best_evidence_camera or event.camera_id}")
    print(f"  Processing Latency:   {latency_ms:.2f} ms")

    print(f"\n[EXPLAINABLE REASONS]")
    if event.human_reasons:
        for idx, reason in enumerate(event.human_reasons, 1):
            print(f"  {idx}. {reason}")
    else:
        print("  - Baseline activity (No threat triggers active)")

    print("\n" + "=" * 70)


def run_live_edge_pipeline(config_path: str = "configs/cameras.yaml"):
    """Run continuous multi-camera edge ingestion and circular buffer loop."""
    print("=" * 70)
    print("  IBVAP Intelligent Border Video Analytics Platform")
    print("  Live Multi-Camera Edge Ingestion & Pipeline Orchestrator")
    print("=" * 70)

    ai_orchestrator = CoreAIOrchestrator()

    def on_frame(cam_id: str, frame, ts: float):
        pass

    edge_orchestrator = EdgePipelineOrchestrator(
        config_path=config_path,
        use_synthetic_fallback=True,
        on_frame_callback=on_frame,
    )

    try:
        edge_orchestrator.start()
        print("[+] Multi-camera edge pipeline running. Press Ctrl+C to terminate.")
        while True:
            telemetry = edge_orchestrator.process_step()
            time.sleep(0.02)
    except KeyboardInterrupt:
        print("\n[*] Stopping pipeline...")
    finally:
        edge_orchestrator.stop()
        print("[+] Clean shutdown complete.")


def main():
    parser = argparse.ArgumentParser(description="IBVAP Pipeline CLI Runner")
    parser.add_argument("--edge", action="store_true", help="Run live continuous multi-camera edge ingestion loop")
    parser.add_argument("--camera", type=str, default="CAM-01", help="Camera ID (e.g. CAM-01)")
    parser.add_argument(
        "--demo-scenario",
        type=str,
        default="critical",
        choices=["critical", "restricted", "benign"],
        help="Synthetic demonstration scenario",
    )
    args = parser.parse_args()

    if args.edge:
        run_live_edge_pipeline()
    else:
        run_synthetic_demo(scenario=args.demo_scenario, camera_id=args.camera)


if __name__ == "__main__":
    main()
