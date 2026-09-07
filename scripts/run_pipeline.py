"""Pipeline Runner Script for IBVAP Edge Stream Ingestion and Threat Detection."""
import sys
import os
import time

# Add workspace root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from apps.inference.pipeline.edge_pipeline import EdgePipelineOrchestrator
from apps.inference.threat.threat_engine import ThreatFusionEngine


def main():
    print("=" * 65)
    print("  IBVAP Intelligent Border Video Analytics Platform")
    print("  Edge Ingestion & Pipeline Orchestrator (Ujwal Module)")
    print("=" * 65)

    threat_engine = ThreatFusionEngine()

    def on_frame(cam_id: str, frame, ts: float):
        # AI Detection & Threat Handshake
        # When detector produces boxes, threat engine evaluates fusion score
        pass

    orchestrator = EdgePipelineOrchestrator(
        config_path="configs/cameras.yaml",
        use_synthetic_fallback=True,
        on_frame_callback=on_frame
    )

    try:
        orchestrator.start()
        print("[+] Edge pipeline running. Press Ctrl+C to terminate.")
        while True:
            telemetry = orchestrator.process_step()
            time.sleep(0.01)
    except KeyboardInterrupt:
        print("\n[*] Stopping pipeline...")
    finally:
        orchestrator.stop()
        print("[+] Clean shutdown complete.")


if __name__ == "__main__":
    main()
