"""Camera Stream Probing and Diagnostics Utility.

Usage:
  python scripts/probe_camera.py --source rtsp://your_camera_ip:554/live
  python scripts/probe_camera.py --source 0 # for local webcam
  python scripts/probe_camera.py --source data/videos/test_perimeter_01.mp4
"""
import sys
import os
import time
import argparse
import cv2

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from apps.inference.pipeline.quality_analyzer import VideoQualityAnalyzer


def probe(source: str, sample_frames: int = 50):
    print("=" * 65)
    print("           IBVAP CAMERA STREAM DIAGNOSTIC PROBER")
    print("=" * 65)
    print(f"[*] Connecting to source: {source}")

    # Check if source is integer (webcam index)
    if source.isdigit():
        source = int(source)

    start_t = time.time()
    cap = cv2.VideoCapture(source)

    if not cap.isOpened():
        print(f"[-] ERROR: Failed to open video source: {source}")
        return

    connect_time_ms = (time.time() - start_t) * 1000.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    native_fps = cap.get(cv2.CAP_PROP_FPS)

    print(f"[+] Connected in {connect_time_ms:.1f}ms")
    print(f"[+] Native Resolution : {width}x{height}")
    print(f"[+] Stream Native FPS : {native_fps:.1f}")
    print(f"[*] Reading {sample_frames} frames to measure real-time throughput & quality...")

    analyzer = VideoQualityAnalyzer(camera_id="PROBE-CAM")
    read_times = []
    frames_read = 0

    for _ in range(sample_frames):
        t0 = time.time()
        ret, frame = cap.read()
        if not ret or frame is None:
            break
        dt = (time.time() - t0) * 1000.0
        read_times.append(dt)
        frames_read += 1
        metrics = analyzer.analyze_frame(frame, latency_ms=dt)

    cap.release()

    if frames_read == 0:
        print("[-] Could not read frames from source.")
        return

    avg_latency = sum(read_times) / len(read_times)
    effective_fps = 1000.0 / avg_latency if avg_latency > 0 else 0

    print("\n" + "-" * 65)
    print("                   DIAGNOSTIC REPORT")
    print("-" * 65)
    print(f" Frames Analyzed       : {frames_read}/{sample_frames}")
    print(f" Avg Frame Latency     : {avg_latency:.2f} ms")
    print(f" Effective Sample FPS  : {effective_fps:.1f}")
    print(f" Quality Status        : {metrics.status.upper()}")
    print(f" Sharpness / Blur Score: {metrics.blur_score} (Laplacian var)")
    print(f" Brightness Score      : {metrics.brightness_score}/255")
    print(f" Contrast Score        : {metrics.contrast_score}")
    print(f" Stream Frozen         : {'YES (Degraded)' if metrics.is_frozen else 'NO (Live)'}")
    print("=" * 65)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Probe and analyze an RTSP, Webcam, or video file stream")
    parser.add_argument("--source", type=str, default="data/videos/test_perimeter_01.mp4", help="Camera URL, device index, or file path")
    parser.add_argument("--frames", type=int, default=50, help="Number of frames to sample")
    args = parser.parse_args()
    probe(source=args.source, sample_frames=args.frames)
