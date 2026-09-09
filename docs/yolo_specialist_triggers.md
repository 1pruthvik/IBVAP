# Object Detection (YOLO) & Conditional Specialist-AI Triggers

**Assigned Engineer**: Sravani (Computer Vision / Detection Support)  
**Module Area**: `apps/inference/detector/`, `apps/inference/tracker/`, `apps/inference/face/`, `apps/inference/reid/`, `apps/inference/anpr/`  
**Status**: Real AI Production Specialists Integrated (InsightFace & EasyOCR)  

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
 ├── [Person Track]  ──► Face / Re-ID Specialist (InsightFace: RetinaFace + ArcFace)
 └── [Vehicle Track] ──► ANPR Specialist (EasyOCR: CRAFT + CRNN + Multi-Frame Consensus)
         │
         ▼
CONTEXT ENGINE & THREAT FUSION (Pruthvik)
```

### Production vs Prototype Designation

| Component | Status | Model / Implementation | Details |
| :--- | :--- | :--- | :--- |
| **Object Detection** | **PRODUCTION MODEL** | YOLO11n (`yolo11n.pt`) | Ultralytics deep learning detector with NMS & target filtering. |
| **Multi-Object Tracking** | **PRODUCTION MODEL** | ByteTrack | Kalman filter state estimation with Hungarian track association. |
| **Face Detection & Re-ID** | **PRODUCTION MODEL** | InsightFace (`buffalo_sc`) | RetinaFace face detector + ArcFace 512-dim normalized embedding extractor. |
| **License Plate OCR (ANPR)**| **PRODUCTION MODEL** | EasyOCR (CRAFT + CRNN) | Deep learning text detector & character sequence recognizer with GPU acceleration. |
| **Cross-Camera Gallery** | **PRODUCTION ENGINE** | `ReIDGallery` & `FaceVerifier` | Cosine similarity appearance matching with strict probabilistic labeling. |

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

## 4. Real AI Specialist Modules

Specialist modules are **never executed blindly on every frame**. They are conditionally gated by target class, motion tracking, and image quality.

### 4.1 Crop Quality Gate (`CropQualityGate`)
Prior to dispatch, target crops are evaluated against three thresholds:
1. **Resolution**: Minimum width 30px, minimum height 30px.
2. **Sharpness**: Laplacian variance threshold (`min_blur_variance = 25.0`). Rejects blurry motion crops.
3. **Contrast**: Pixel intensity standard deviation (`min_contrast = 12.0`). Rejects washed out or completely dark crops.

---

### 4.2 Real Face Detection & Re-ID Specialist (`FaceVerifier`)

* **Library & Model**: **InsightFace** with the lightweight `buffalo_sc` model suite:
  * **Face Detection**: RetinaFace (`det_500m.onnx`) detects human faces inside person crops.
  * **Feature Extraction**: ArcFace MobileFace (`w600k_mbf.onnx`) extracts deep appearance embeddings.
* **Embedding Vector**: 512-dimensional vector, normalized to unit Euclidean length ($\|v\|_2 = 1.0$).
* **Similarity Calculation**: Cosine similarity via unit dot product:
  $$\text{sim}(e_1, e_2) = \frac{e_1 \cdot e_2}{\|e_1\| \|e_2\|} = e_1 \cdot e_2$$
* **Why Identity is Probabilistic**:
  * Surveillance video captures unconstrained angles, varying lighting, low resolutions, and partial occlusions.
  * Biometric 1:1 verification standards do not apply to uncooperative CCTV video streams.
  * **Strict IBVAP Policy**: Matches with similarity $\ge 0.60$ produce **`"Possible same-person association"`**. The system **never claims `"Confirmed identity"`** from similarity alone.
* **Device Resolution**:
  * Supports CUDA GPU execution when `CUDAExecutionProvider` is available in ONNX Runtime.
  * Falls back to `CPUExecutionProvider` automatically and safely.
* **Failure Handling**:
  * If the person crop contains no detectable face (e.g., person seen from behind or face occluded), returns `None` &rarr; router marks `status="FACE_NOT_USABLE"`.
  * Empty or tiny crops (< 20px) are rejected immediately.

---

### 4.3 Real ANPR / OCR Specialist (`ANPRReader`)

* **Library & Model**: **EasyOCR** (PyTorch CRAFT text detection + CRNN sequence recognition).
* **Why EasyOCR instead of PaddleOCR**:
  * An investigation into the Python 3.14 environment showed that `paddlepaddle` currently has **no wheels or distributions for Python 3.14** (`pip install` fails with "No matching distribution found").
  * `easyocr` is fully compatible with Python 3.14 and runs natively on the existing CUDA-enabled PyTorch (`torch 2.11.0+cu128`).
* **Plate Region Extraction**:
  * Extracts candidate lower-central vehicle ROI: $y \in [50\%..95\%]$, $x \in [15\%..85\%]$.
  * Evaluates contrast ($\text{std} \ge 10.0$) before dispatching deep OCR.
* **Text Normalization**:
  * Strips whitespace, hyphens, and non-alphanumeric noise.
  * Uppercases output and enforces length constraints (4 to 12 characters).
  * Optical character disambiguation for standard plate formats: maps `O/0` and `I/1` according to expected state alpha prefix vs numeric series.
* **Multi-Frame Observation Consensus**:
  * **Frame 1**: Single observation is provisional &rarr; `status="ANPR_UNCERTAIN"`.
  * **Frame 2+**: Requires 2+ consistent observations of the same plate text for a vehicle track before promoting to **`status="ANPR_CONFIRMED"`**.
  * Conflicting or unstable OCR outputs remain `ANPR_UNCERTAIN`.
* **Device Resolution**:
  * Evaluates `torch.cuda.is_available()`. Operates on CUDA GPU when available (`gpu=True`), with graceful CPU fallback (`gpu=False`).

---

## 5. Model Weights & Cache Management

Model weights are dynamically downloaded on first run and cached locally outside the repository:

* **InsightFace Cache**: Stored in `~/.insightface/models/buffalo_sc/` (~15 MB total: `det_500m.onnx`, `w600k_mbf.onnx`).
* **EasyOCR Cache**: Stored in `~/.EasyOCR/model/` (`craft_mlt_25k.pth`, `english_g2.pth`).
* **Git Safety**: Both `.insightface/` and `.EasyOCR/` patterns are listed in [.gitignore](file:///c:/Users/Shravani/IBVAP/.gitignore). No binary weights (`*.pt`, `*.pth`, `*.onnx`, `*.engine`) are committed to Git.

---

## 6. Dependencies Added

The following packages were verified and added to [requirements.txt](file:///c:/Users/Shravani/IBVAP/requirements.txt):
* `insightface>=2.0.0`
* `onnxruntime>=1.20.0`
* `easyocr>=1.7.2`

---

## 7. Actual Measured Local Validation Results

The following metrics were **actually measured** on the local developer machine (NVIDIA GeForce RTX 4050 Laptop GPU, Windows, Python 3.14.4):

### 7.1 YOLO11 Object Detection
* **Input**: `bus.jpg` (810 x 1080 pixels)
* **Detections Count**: 5 targets
  * `bus`: Conf 0.9402, BBox `(3, 229, 796, 728)`
  * `person`: Conf 0.8881, BBox `(671, 394, 809, 878)`
  * `person`: Conf 0.8782, BBox `(47, 399, 239, 904)`
  * `person`: Conf 0.8557, BBox `(223, 408, 344, 860)`
  * `person`: Conf 0.6220, BBox `(0, 556, 68, 872)`
* **Inference Latency**: 1915.36 ms (first run cold-start)

### 7.2 ByteTrack Multi-Object Tracking
* **Active Tracks Created**: 5 persistent tracks (`V001`, `P001`, `P002`, `P003`, `P004`).

### 7.3 Conditional Specialist Trigger Router
* **Person Track `P001`**: Side/rear angle without visible face &rarr; Safe fallback: `status="FACE_NOT_USABLE"`, `quality_score=1.0000`.
* **Vehicle Track `V001`**: Dispatched to EasyOCR &rarr; Text recognized &rarr; Single observation: `status="ANPR_UNCERTAIN"`.

### 7.4 Real Face Detection & Embedding (InsightFace)
* **Input**: `zidane.jpg` (Contains 2 real human faces)
* **Faces Detected**: 2
* **Face 1 Embedding**:
  * Shape: `(512,)`
  * Euclidean Norm: `1.0000` (unit normalized)
  * Extraction Latency: **99.58 ms**
* **Face 2 Embedding**:
  * Shape: `(512,)`
  * Euclidean Norm: `1.0000`
* **Cosine Similarity - Different Persons**: `0.0425` &rarr; `is_associated=False`, Label: `"Unassociated"`.
* **Cosine Similarity - Same Person (Self)**: `1.0000` &rarr; `is_associated=True`, Label: **`"Possible same-person association"`** (Strictly non-identity).

### 7.5 Real ANPR / OCR with Multi-Frame Consensus (EasyOCR on CUDA)
* **Hardware Device**: NVIDIA GeForce RTX 4050 Laptop GPU (`gpu=True`)
* **Single Plate Crop Inference Latency**: **87.25 ms**
* **Frame 1 Observation**: Recognized `"KA01AB1234"`, Conf: `0.6564` &rarr; `status="ANPR_UNCERTAIN"` (provisional).
* **Frame 2 Observation**: Recognized `"KA01AB1234"`, Conf: `0.6564` &rarr; Consensus reached (2 matching frames) &rarr; **`status="ANPR_CONFIRMED"`**.

### 7.6 Degraded & Edge-Case Handling
* `None` vehicle crop &rarr; `("", 0.0, "ANPR_UNCERTAIN")`
* `None` face crop &rarr; `None`
* Blurry/low-contrast crop &rarr; Rejected by `CropQualityGate` with `reason="LOW_CONTRAST"`.

---

## 8. Test Suite Results

Full automated test suite executed via `pytest`:

```text
============================= test session starts =============================
platform win32 -- Python 3.14.4, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\Shravani\IBVAP
plugins: anyio-4.15.1, asyncio-1.4.0
collected 46 items

tests\unit\test_detector.py .                                            [  2%]
tests\unit\test_specialist_triggers.py ..........................        [ 58%]
tests\unit\test_threat_engine.py ..                                      [ 63%]
tests\unit\test_tracker.py ......                                        [ 76%]
tests\unit\test_tracker_sequence.py .                                    [ 78%]
tests\unit\test_yolo_validation.py .s.s......                            [100%]

======================= 44 passed, 2 skipped in 25.63s ========================
```

* **Specialist Unit Tests**: 26 passed out of 26.
* **Full IBVAP Unit Suite**: 44 passed, 2 skipped (no regressions against YOLO, ByteTrack, Threat Engine, or Data Contract validation).
