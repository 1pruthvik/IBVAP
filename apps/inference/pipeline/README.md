# IBVAP Video Pipeline & Edge Ingestion Module

**Owner:** Ujwal (`ujwal` / Video Pipeline & Edge Deployment Engineer)  
**Role:** Ingestion, Reconnection, Quality Telemetry, Adaptive Frame Scheduling, and Circular Evidence Buffering.

---

## 1. Overview & Architecture

```text
[ RTSP / CCTV / MP4 Files ]
            │
            ▼
┌────────────────────────────────────────────────────────┐
│  VideoStreamReader (apps.inference.pipeline)           │
│  - Non-blocking threaded worker                        │
│  - Drop-oldest frame queues to eliminate lag           │
│  - Exponential backoff auto-reconnection               │
│  - Synthetic fallback for offline edge testing         │
└───────────────────────────┬────────────────────────────┘
                            │ (frame, timestamp)
                            ▼
┌────────────────────────────────────────────────────────┐
│  VideoQualityAnalyzer                                  │
│  - Sharpness / blur score (Laplacian variance)         │
│  - Brightness & contrast evaluation                    │
│  - Temporal frame diff frozen-frame detection          │
│  - Telemetry: online, degraded, frozen, offline        │
└───────────────────────────┬────────────────────────────┘
                            │
            ┌───────────────┴────────────────┐
            ▼                                ▼
┌───────────────────────┐        ┌───────────────────────┐
│  FrameScheduler       │        │  CircularFrameBuffer  │
│  - Adaptive sampling  │        │  - RAM ring buffer    │
│  - LOW: 5 FPS         │        │  - Pre/Post event clip│
│  - CRITICAL: 25 FPS   │        │  - Snapshot capture   │
└───────────┬───────────┘        └───────────────────────┘
            │
            ▼ (camera_id, frame, timestamp)
┌────────────────────────────────────────────────────────┐
│  Handoff to Sravani (Detector) & Pruthvik (Threat)     │
└────────────────────────────────────────────────────────┘
```

---

## 2. Quick Integration Example (For Teammates)

### Python Handoff Code:
```python
from apps.inference.pipeline import EdgePipelineOrchestrator

def on_frame_received(camera_id: str, frame, timestamp: float):
    # Pass frame to Sravani's YOLO detector
    # detections = detector.detect(frame)
    print(f"Received scheduled frame from {camera_id} at {timestamp}")

# Initialize orchestrator from configs/cameras.yaml
pipeline = EdgePipelineOrchestrator(
    config_path="configs/cameras.yaml",
    use_synthetic_fallback=True,
    on_frame_callback=on_frame_received
)

pipeline.start()

# In your main execution loop:
telemetry = pipeline.process_step()

# Trigger evidence recording on threat detection:
pipeline.trigger_evidence_capture(camera_id="CAM-01", event_id="EVT-101", event_time=timestamp)

pipeline.stop()
```

---

## 3. CLI Tools & Test Commands

### Generate Sample Video Files:
```bash
python scripts/generate_sample_videos.py
```

### Probe Camera / RTSP Stream:
```bash
python scripts/probe_camera.py --source data/videos/test_perimeter_01.mp4
# Or live RTSP:
# python scripts/probe_camera.py --source rtsp://192.168.1.100:554/stream1
```

### Run Performance Benchmark:
```bash
python scripts/benchmark_edge.py --duration 5
```

### Run Unit Test Suite:
```bash
pytest tests/unit
```
