"""Pipeline Runner Script for IBVAP Edge Stream Ingestion and Threat Detection."""
import sys
import os
import time
import yaml

# Add workspace root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from apps.inference.pipeline.video_ingestion import VideoStreamReader
from apps.inference.threat.threat_engine import ThreatFusionEngine


def main():
    print("=" * 60)
    print("  IBVAP Intelligent Border Video Analytics Platform")
    print("  Edge Ingestion & Threat Engine Initializer")
    print("=" * 60)

    config_path = "configs/cameras.yaml"
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            cam_config = yaml.safe_load(f)
            print(f"Loaded {len(cam_config.get('cameras', []))} camera configurations.")
    
    threat_engine = ThreatFusionEngine()
    print("Threat Fusion Engine initialized successfully.")
    print("Pipeline ready.")


if __name__ == "__main__":
    main()
