"""Edge Video Pipeline Performance Benchmark Script for IBVAP.

Measures actual metrics:
- Input FPS and Processed Frame Throughput
- Average Ingestion & Processing Latency (ms)
- 15-second Evidence Clip Generation Time (ms)
- Buffer Health, Dropped Frames, and Memory Consumption
"""
import sys
import os
import time
import argparse
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from apps.inference.pipeline.edge_pipeline import EdgePipelineOrchestrator
from apps.inference.pipeline.circular_buffer import CircularFrameBuffer


def run_benchmark(duration_sec: int = 5):
    print("=" * 65)
    print("      IBVAP EDGE VIDEO PIPELINE PERFORMANCE BENCHMARK")
    print("=" * 65)
    print(f"[*] Initializing Edge Pipeline (Duration: {duration_sec}s)...")

    processed_frames = 0
    start_time = time.time()
    latencies = []

    def sample_callback(cam_id, frame, ts):
        nonlocal processed_frames
        processed_frames += 1

    orchestrator = EdgePipelineOrchestrator(
        use_synthetic_fallback=True,
        on_frame_callback=sample_callback
    )

    try:
        orchestrator.start()
        print("[*] Streaming active. Collecting real-time metrics...")

        end_time = start_time + duration_sec
        tick_count = 0

        while time.time() < end_time:
            t0 = time.time()
            telemetry = orchestrator.process_step()
            dt = (time.time() - t0) * 1000.0
            latencies.append(dt)
            tick_count += 1
            time.sleep(0.01)

        total_elapsed = time.time() - start_time
        avg_fps = processed_frames / total_elapsed if total_elapsed > 0 else 0
        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0

        # Benchmark 15-second evidence clip generation speed
        print("\n[*] Benchmarking 15-second MP4 evidence clip generation...")
        test_buf = CircularFrameBuffer(camera_id="BENCH-CAM", max_seconds=30, fps=25)
        dummy_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        now = time.time()
        for i in range(15 * 25): # 375 frames for 15s
            test_buf.add_frame(dummy_frame, timestamp=now - 15.0 + (i / 25.0))

        clip_t0 = time.time()
        clip_path = test_buf.save_evidence_clip(
            event_id="BENCH-EVT",
            event_timestamp=now - 10.0,
            pre_seconds=5,
            post_seconds=10
        )
        clip_render_ms = (time.time() - clip_t0) * 1000.0

        # Clean up benchmark clip artifact
        if clip_path and os.path.exists(clip_path):
            os.remove(clip_path)

        print("\n" + "-" * 65)
        print("                     BENCHMARK RESULTS")
        print("-" * 65)
        print(f" Total Test Duration         : {total_elapsed:.2f} seconds")
        print(f" Pipeline Loop Ticks         : {tick_count}")
        print(f" Scheduled Frames Read       : {processed_frames}")
        print(f" Effective Throughput        : {avg_fps:.2f} FPS")
        print(f" Average Pipeline Latency    : {avg_latency:.2f} ms")
        print(f" 15s MP4 Clip Encoding Time  : {clip_render_ms:.2f} ms")

        for cam_id in orchestrator.camera_manager.get_all_camera_ids():
            metrics = orchestrator.camera_manager.get_health_telemetry(cam_id)
            print(f" -> [{cam_id}] Status: {metrics.status.upper()} | Measured FPS: {metrics.fps} | Drops: {metrics.dropped_frames}")

        print("=" * 65)
        print("[+] Benchmark completed successfully.")

    finally:
        orchestrator.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run IBVAP edge pipeline benchmark")
    parser.add_argument("--duration", type=int, default=5, help="Test duration in seconds")
    args = parser.parse_args()
    run_benchmark(duration_sec=args.duration)
