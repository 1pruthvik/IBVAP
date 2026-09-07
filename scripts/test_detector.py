"""Script to test detector on a video or image stream."""
import argparse
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from apps.inference.detector.detector import ObjectDetector


def main():
    parser = argparse.ArgumentParser(description="Test IBVAP YOLO Object Detector")
    parser.add_argument("--source", type=str, default="data/videos/test.mp4", help="Path to video or RTSP stream")
    parser.add_argument("--model", type=str, default="models/yolov8n.pt", help="Path to YOLO model checkpoint")
    parser.add_argument("--conf", type=float, default=0.5, help="Confidence threshold")
    args = parser.parse_args()

    print(f"Testing detector on: {args.source}")
    detector = ObjectDetector(model_path=args.model, conf_threshold=args.conf)
    print("Detector created successfully.")


if __name__ == "__main__":
    main()
