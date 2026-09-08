# Object Detection (YOLO) & Conditional Specialist-AI Triggers

**Assigned Engineer**: Sravani (Computer Vision / Detection Support)  
**Module Area**: `apps/inference/detector/`, `apps/inference/tracker/`, `apps/inference/face/`, `apps/inference/anpr/`  
**Status**: Implemented & Integration-Ready Prototype  

---

## 1. Overview & Architecture Flow

The Object Detection module serves as the primary visual perception layer of IBVAP. It ingests video frames from the edge ingestion pipeline, identifies threat targets via YOLO11, maintains track associations with ByteTrack, and conditionally routes candidates to specialist AI modules.

```text
VIDEO INGESTION (RTSP / MP4)
         │
         ▼
YOLO OBJECT DETECTOR (yolo11n.pt)
 ├── Target Filtering (person, car, truck, bus, motorcycle)
 └── Confidence Gate (conf >= 0.5)
         │
         ▼
BYTETRACK MULTI-OBJECT TRACKER
 ├── Kalman State Filter
 └── Persistent Track IDs (P001, V001...)
         │
         ▼
SPECIALIST TRIGGER ROUTER
 ├── Crop Quality Gate (Blur, Resolution, Contrast)
 ├── [Person Track]  ──► Face / Re-ID Specialist (Probabilistic Association)
 └── [Vehicle Track] ──► ANPR Specialist (Multi-Frame Plate Consensus)
         │
         ▼
CONTEXT ENGINE & THREAT FUSION (Pruthvik)
```

---

## 2. YOLO Detector Specifications

### 2.1 Configuration & Model Loading
* **Model**: `yolo11n.pt` (local edge model).
* **Target Classes**: Whitelist filtered to `{"person", "car", "truck", "bus", "motorcycle"}`.
* **Confidence Threshold**: Default `0.50` applied directly at Non-Maximum Suppression (NMS).
* **Device Selection**:
  * Automatic: Selects CUDA GPU index `0` if `torch.cuda.is_available()`, otherwise falls back to `"cpu"`.
  * Manual override: Accepts `device="cpu"` or `device=0`.
* **Logging & Error Handling**: Wrapped in `try...except` block with `logger.exception()`. Fallback sets `self.model = None` without crashing the edge runtime.

### 2.2 Detection Output Schema
Conforms to the IBVAP Section 7 Data Contract via Pydantic `DetectionResult`:
```python
class DetectionResult(BaseModel):
    class_name: str                  # Normalized: person, car, truck, bus, motorcycle
    confidence: float                # 0.0 <= conf <= 1.0 (rounded to 4 decimals)
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2) integer pixel coordinates
```

---

## 3. ByteTrack Tracking Integration

* **Class**: `ByteTrackTracker` ([apps/inference/tracker/tracker.py](file:///c:/Users/Shravani/IBVAP/apps/inference/tracker/tracker.py)).
* **Input**: `update(detections: List[DetectionResult], camera_id: str, timestamp: str) -> List[TrackObject]`.
* **Track IDs**: Deterministic and persistent across frames (`P001`, `P002` for persons; `V001`, `V002` for vehicles).
* **Empty Detection Resilience**: Feeding empty detections advances the internal Kalman frame clock to age out lost tracks without exceptions.

---

## 4. Conditional Specialist-AI Triggers

Specialist modules (Face/Re-ID and ANPR) are **never executed blindly on every frame**. They are conditionally gated by target class, motion tracking, and image quality.

### 4.1 Crop Quality Gate (`CropQualityGate`)
Prior to dispatch, target crops are evaluated against three thresholds:
1. **Resolution**: Minimum width 30px, minimum height 30px.
2. **Sharpness**: Laplacian variance threshold (`min_blur_variance = 25.0`). Rejects blurry motion crops.
3. **Contrast**: Pixel intensity standard deviation (`min_contrast = 12.0`). Rejects washed out or completely dark crops.

### 4.2 Person &rarr; Face / Re-ID Trigger (`FaceVerifier`)
* **Trigger Condition**: `track.object_type == "person"` AND crop passes `CropQualityGate`.
* **Quality Failure**: Returns `status="FACE_NOT_USABLE"`.
* **Output**: Normalized feature embedding vector (128-dim).
* **Cross-Camera Matching**: Strictly probabilistic. Label assigned is `"Possible same-person association"` (never claims `"Confirmed identity"`).

### 4.3 Vehicle &rarr; ANPR Trigger (`ANPRReader`)
* **Trigger Condition**: `track.object_type in {"car", "truck", "bus", "motorcycle", "vehicle"}` AND crop passes `CropQualityGate`.
* **Quality Failure**: Returns `status="ANPR_UNCERTAIN"`.
* **Multi-Frame Consensus**: Requires 2+ consistent observations across frames before elevating from `"ANPR_UNCERTAIN"` to `"ANPR_CONFIRMED"`.

### 4.4 Graceful Degradation
If any specialist module fails or encounters an exception, it is caught, logged, and returns a graceful fallback (`"FACE_NOT_USABLE"` or `"ANPR_UNCERTAIN"`). Core tracking and threat scoring continue uninterrupted.

---

## 5. Verification & Test Suite Summary

Tests are executable locally via `pytest`:
* `tests/unit/test_detector.py`: Model loading, inference, detection schema, person verification.
* `tests/unit/test_tracker.py`: ByteTrack initialization, single-frame tracking, empty frame handling.
* `tests/unit/test_tracker_sequence.py`: 5-frame moving sequence verifying persistent IDs for 2 persons and 1 car.
* `tests/unit/test_specialist_triggers.py`: Quality gates, conditional dispatch, graceful failure handling.
* `tests/unit/test_yolo_validation.py`: Phase 3 validation suite for 10 detection scenarios.
