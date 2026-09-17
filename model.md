# IBVAP AI Model Technical Specification & System Architecture
> **Internal AI Developer Guide & Engineering Blueprint**  
> *Target Audience:* Autonomous AI Agents, LLM Coding Assistants, and Core System Engineers.  
> *Update Mandate:* **Whenever any component, API route, schema, model configuration, or rule in this codebase is modified, this document (`model.md`) MUST be updated synchronously to reflect the exact state of the project.**

---

## 1. System Mission & Operational Paradigm

**IBVAP (Intelligent Border Video Analytics Platform)** is an edge-native, air-gapped, high-throughput surveillance and threat intelligence system built for high-security border perimeters, military checkposts, and critical infrastructure.

### Core Architectural Philosophy:
1. **Zero Operator Alert Fatigue**: Eliminates noisy raw detection alerts by synthesizing spatial, temporal, kinematic, and visual evidence into **Explainable Multi-Camera Threat Fusion**.
2. **Zero-Lag Decoupled Frame Processing**: Dedicated threaded frame grabbers decouple high-FPS video streaming (25–30 FPS display) from asynchronous AI inference workers (10 FPS best-clarity sampling).
3. **Deterministic & Explainable Scoring**: Threat scores are bounded within `[0, 100]` and derived from transparent YAML rules (`configs/threat_rules.yaml`) with explicit human-readable reasons (e.g., *"Target in Restricted Zone"*, *"Rapidly Approaching Fence"*).
4. **Autonomous Offline Resilience**: Automatic seamless fallback from cloud/Postgres/Redis services to local SQLite (`data/ibvap_db.sqlite`), local filesystem evidence storage, and in-memory caches.

---

## 2. Master Repository Directory Map

```text
IBVAP/
├── apps/
│   ├── backend/                     # FastAPI ASGI Server (Port 8000)
│   │   ├── api/
│   │   │   ├── deps.py              # API key auth & DB dependency injection
│   │   │   └── v1/                  # Versioned API routes
│   │   │       ├── cameras.py       # Streamer pool, live MJPEG, probe, upload, camera CRUD
│   │   │       ├── events.py        # Threat event query, filtering, acknowledgement
│   │   │       ├── health.py        # Camera telemetry & edge hardware health
│   │   │       ├── router.py        # Aggregated FastAPI APIRouter
│   │   │       └── ws.py            # Real-time WebSocket event broadcaster
│   │   ├── database/
│   │   │   ├── init_db.py           # Auto-init schema with SQLite fallback
│   │   │   ├── models.py            # SQLAlchemy ORM models (Camera, Event, Track, Evidence)
│   │   │   └── session.py           # AsyncSession engine with timeout & SQLite fallback
│   │   ├── schemas/                 # Pydantic v2 validation models
│   │   │   ├── camera.py            # CameraCreate, CameraUpdate, CameraResponse
│   │   │   ├── event.py             # ThreatEvent, EventFilter, CanonicalEvent
│   │   │   └── health.py            # CameraHealth, HardwareTelemetry
│   │   ├── services/                # Business logic & microservices
│   │   │   ├── broadcaster.py       # Thread-safe WebSocket broadcast hub
│   │   │   ├── cache.py             # In-memory LRU cache with Redis fallback
│   │   │   ├── camera_service.py    # Camera registration & state manager
│   │   │   ├── event_service.py     # Event persistence, debouncing & retrieval
│   │   │   ├── evidence_service.py  # Evidence clip & crop metadata management
│   │   │   ├── outbox.py            # Outbox pattern reliable event delivery
│   │   │   ├── retention.py         # Automated disk & evidence cleanup worker
│   │   │   └── storage/             # Object storage abstraction
│   │   │       ├── base.py          # StorageBackend protocol
│   │   │       ├── local_backend.py # Local filesystem evidence storage
│   │   │       └── minio_backend.py # S3 / MinIO backend adapter
│   │   └── main.py                  # ASGI entry point & lifespan manager
│   ├── dashboard/                   # React 18 + Vite + TypeScript Frontend (Port 3000)
│   │   ├── src/
│   │   │   ├── components/
│   │   │   │   ├── Border3D/        # Three.js WebGL 3D sector visualization
│   │   │   │   │   └── BorderScene.tsx # 3D sector nodes, frustums, fences & tracks
│   │   │   │   ├── CommandCentre/   # CCTV stream, telemetry, and camera grid
│   │   │   │   │   ├── CameraStrip.tsx  # Multi-camera horizontal selector
│   │   │   │   │   ├── CCTVViewer.tsx   # Live annotated feed with tactical overlays
│   │   │   │   │   └── ThreatPanel.tsx  # Radial threat meter, active reasons, TTF
│   │   │   │   ├── Events/          # Event log & audit dialogs
│   │   │   │   │   └── EventDetailsModal.tsx # Forensics & evidence view
│   │   │   │   └── CameraLensIntro.tsx # Cinematic 8K aperture intro & connection modal
│   │   │   ├── pages/               # Primary application views
│   │   │   │   ├── Dashboard.tsx    # Unified tactical command centre
│   │   │   │   ├── CamerasPage.tsx  # Camera matrix & stream health manager
│   │   │   │   ├── EventsPage.tsx   # Historical threat event filter & timeline
│   │   │   │   └── SystemPage.tsx   # Hardware telemetry & model performance
│   │   │   ├── services/            # Client API adapters
│   │   │   │   ├── api.ts           # REST API client & stream probe
│   │   │   │   └── websocket.ts     # Resilient auto-reconnecting WebSocket client
│   │   │   ├── types/               # TypeScript interfaces & domain schemas
│   │   │   ├── App.tsx              # Root dashboard coordinator & state engine
│   │   │   └── main.tsx             # DOM mount point
│   │   ├── index.html
│   │   ├── package.json
│   │   └── vite.config.ts
│   └── inference/                   # Autonomous AI Pipeline & Analytics
│       ├── anpr/                    # Automatic Number Plate Recognition
│       │   └── anpr_reader.py       # Multi-frame OCR consensus plate parser
│       ├── context/                 # Spatial, Kinematic & Temporal Context Engine
│       │   ├── context_engine.py    # Master context evaluation coordinator
│       │   ├── geometry.py          # Ground-contact bottom-center, ray-casting polygon
│       │   ├── movement.py          # Sliding window velocity, trajectory & loitering
│       │   ├── night.py             # Midnight-crossing operational hours & luminance
│       │   └── time_to_fence.py     # Predictive Time-to-Fence (TTF) vector engine
│       ├── detector/                # Primary object detection
│       │   ├── detector.py          # YOLO11 / YOLOv8 ONNX inference engine
│       │   └── schemas.py           # DetectionResult, BoundingBox
│       ├── evidence/                # Best-Evidence Selection Engine
│       │   ├── evidence_ranker.py   # Multi-camera incident evidence ranker
│       │   └── quality.py           # Multi-factor image quality evaluator
│       ├── face/                    # Specialist Face Verification
│       │   ├── face_detector.py     # YuNet ONNX face detection
│       │   └── face_verifier.py     # SFace ONNX feature embedding & verification
│       ├── pipeline/                # Video Ingestion & Frame Scheduling
│       │   ├── circular_buffer.py   # RAM ring buffer for pre/post-event video clips
│       │   ├── orchestrator.py      # CoreAIOrchestrator pipeline coordinator
│       │   ├── quality_analyzer.py  # Laplacian sharpness, frozen/dropped frame analyzer
│       │   ├── scheduler.py         # Risk-adaptive frame rate scheduler
│       │   └── video_reader.py      # Threaded non-blocking RTSP/video grabber
│       ├── reid/                    # Cross-Camera Association & Tracking
│       │   ├── association.py       # Cross-camera multi-target association
│       │   ├── camera_graph.py      # Physical topology graph & transition time window
│       │   └── similarity.py        # Re-ID feature extraction & cosine similarity
│       ├── threat/                  # Explainable Threat Fusion
│       │   ├── reasoning.py         # Explainable human-readable reason mapper
│       │   ├── rules.py             # YAML rule parser & dynamic weight evaluator
│       │   ├── scoring.py           # Bounded threat score calculation & dampeners
│       │   ├── severity.py          # LOW / MEDIUM / HIGH / CRITICAL classifier
│       │   └── threat_engine.py     # Stateful threat state machine & alert lifecycle
│       └── tracker/                 # Multi-Object Tracking
│           └── tracker.py           # ByteTrack implementation & SimpleTrackState
├── configs/                         # Declarative System Configurations
│   ├── cameras.yaml                 # Camera nodes, RTSP sources, positions & zones
│   ├── system.yaml                  # Performance profiles, thresholds, buffer sizes
│   ├── threat_rules.yaml            # Threat weights, severity thresholds, dampeners
│   └── zones.yaml                   # 2D/3D polygon vertices & virtual fence line definitions
├── data/                            # Persistent Runtime Data
│   ├── evidence/                    # Event snapshot images & MP4 clips
│   ├── outbox/                      # Reliable event queuing store
│   └── videos/                      # Local surveillance video sample library
├── docs/                            # Architectural & Benchmark Documentation
├── migrations/                      # Alembic relational database migrations
├── models/                          # ONNX & PyTorch AI Model Binaries
│   ├── model_manifest.yaml          # Model checksums, input shapes & inference configs
│   └── yolov8n.onnx                 # Real YOLOv8/YOLO11 ONNX detection weights
├── scripts/                         # Operational & Benchmark CLI Utilities
│   ├── benchmark_edge.py            # Latency, FPS, and VRAM edge benchmarking
│   ├── download_models.py           # Automated model weight downloader
│   ├── probe_camera.py              # CLI RTSP and local video probe tool
│   └── seed_demo_data.py            # Synthetic incident database seeder
├── tests/                           # Pytest Test Suite
│   └── unit/                        # 109 Comprehensive unit test modules
├── start_all.ps1                    # One-click Windows PowerShell platform launcher
├── start_all.bat                    # One-click Windows Batch launcher
├── requirements.txt                 # Master Python dependencies
├── alembic.ini                      # Database migration configuration
└── pytest.ini                       # Test runner configuration
```

---

## 3. Subsystem Deep-Dive & Algorithms

### 3.1. Video Ingestion & Decoupled Streamer Pool (`apps/backend/api/v1/cameras.py`)
- **`LowLatencyStreamer`**: Maintains dedicated background grabber and renderer threads per active camera feed.
- **Shared Detector Singleton (`get_shared_detector`)**: Shares a single YOLO model runtime session across all active streamer instances to eliminate redundant memory footprint and CPU thread contention.
- **Clarity Window Frame Selection**: Samples 30 FPS video down to 10 FPS for AI inference by calculating the Laplacian variance of each frame in a 3-frame sliding window and selecting the highest-clarity frame.
- **Visual Overlays**: Uses green bounding boxes for nominal/low-threat targets (`threat_score < 50`) and red bounding boxes for high-threat/breaching targets (`threat_score >= 50`), with target ID badges (`P-101`, `V-202`) and velocity vectors.
- **Resilient Path Resolution (`_resolve_local_video_path`)**: Supports absolute paths, workspace-relative paths, automatic video extension fallback (`.mp4`, `.avi`, `.mkv`), `file://` URIs, and fuzzy prefix/substring matching in `data/videos/`.
- **Graceful Multi-Stream Handling**: Async MJPEG generator (`_frame_stream`) cleanly catches `asyncio.CancelledError` and `GeneratorExit` upon layout changes or client disconnects.

### 3.2. Primary Object Detection & Tracking (`apps/inference/detector/`, `apps/inference/tracker/`)
- **Detector (`detector.py`)**: Runs ONNX Runtime (CPU/CUDA) or Ultralytics PyTorch on `models/yolov8n.onnx` with NMS and confidence thresholding.
- **Tracker (`tracker.py`)**: Implements ByteTrack 2-stage association with Lucas-Kanade optical flow pixel tracking and static deadzones.
- **Ground-Contact Calculation**: For all spatial analysis, uses the bottom-center coordinate:
  $$\text{Ground Point} = \left(\frac{x_1 + x_2}{2}, y_2\right)$$
- **Track State Formatting**: Generates deterministic prefixed track IDs: `P` prefix (Person e.g. `P101`), `V` prefix (Vehicle e.g. `V100`).
- **Vehicle vs. Pedestrian Neural Disambiguation & Decayed Consensus Architecture**:
  - **Neural Score Disambiguation (`detector.py`)**: Surveillance cameras often observe people seated behind desks or checkout counters, crouching, or viewed from high-ceiling CCTV angles where bounding-box width naturally exceeds height ($w / h \ge 0.88$). Raw aspect-ratio heuristics incorrectly forced these people into vehicles. Under the neural disambiguation architecture, real humans produce zero vehicle activation (`best_veh_score == 0.000`) and strictly remain `person`. A detection is only disambiguated to a vehicle if YOLO itself produced a strong competing vehicle neural score (`best_veh_score >= 0.20` and `best_veh_score >= max_score * 0.65`).
  - **Nested Phantom Person Suppression**: Suppresses spurious `person` bounding boxes overlapping $>40\%$ with an already detected genuine vehicle.
  - **Decayed Consensus Tracking (`SimpleTrackState` in `tracker.py`)**:
    - **Cross-Class Spatial Association**: When bounding box spatial overlap is high ($\text{IoU} \ge 0.35$), tracks allow cross-class association to seamlessly follow physical objects across frames.
    - **Decayed Class Consensus**: Tracks maintain exponentially decayed class confidence scores (`scores[k] *= 0.88` per frame). Incoming confident detections rapidly accumulate, allowing genuine vehicles that initially spawned with weak tentative person scores (e.g. parked motorcycles) to smoothly converge to their true vehicle identity.
    - **Dynamic Track ID Synchronization**: Track ID prefixes dynamically synchronize with the winning class (`P` for person e.g. `P100`, `V` for vehicle e.g. `V100`). Seated shop people maintain pure person scores and remain `P... PERSON` perpetually, while vehicles converge to `V... MOTORCYCLE / CAR`.
  - **Direct Overlay Integrity**: Tactical overlays render the tracker's validated object type and track ID directly without artificial aspect-ratio overrides, ensuring zero false-positive vehicle detections in retail and indoor environments.

### 3.3. Spatial & Kinematic Context Engine (`apps/inference/context/`)
- **Zone Polygon Containment (`geometry.py`)**: Uses ray-casting algorithm to test whether the target's ground contact point is inside polygon zones defined in `configs/zones.yaml`.
- **Virtual Fence Proximity (`geometry.py`)**: Calculates point-to-segment Euclidean distance to virtual fence line segments.
- **Kinematics & Speed Categorization (`movement.py`)**:
  - `STATIONARY`: $< 10\text{ px/s}$
  - `SLOW_WALK`: $10\text{ to }40\text{ px/s}$
  - `NORMAL_PACE`: $40\text{ to }120\text{ px/s}$
  - `FAST_RUN`: $120\text{ to }280\text{ px/s}$
  - `SPRINT`: $\ge 280\text{ px/s}$
- **Loitering & Dwell**: Detects stationary or localized movement within a $50\text{ px}$ radius. Dwell time is tracked continuously; in unrestricted/safe zones during normal conditions it is classified as nominal presence ($+0\text{ PTS}$), while in restricted/buffer zones or near fences it triggers loitering security alerts ($+20\text{ PTS}$).
- **Action & Posture Intelligence**: Stealth crawling strictly requires active horizontal movement ($\ge 6\text{ px/s}$) with a low-profile prone aspect ratio ($\ge 1.75$ and height $< 120\text{ px}$). Stationary sitting, resting, or standing postures are recognized as nominal activity and never misclassified as stealth incursions.
- **Night / Low-Light Context (`night.py`)**: Evaluates operational hours with midnight crossover support (e.g. 19:00 to 06:00) and calculates mean frame luminance across the HSV V-channel ($< 55\text{ = LOW\_LIGHT}$).
- **Estimated Time-to-Fence (TTF) (`time_to_fence.py`)**: Calculates approaching velocity component towards the virtual fence line:
  $$\text{Approach Speed} = v \cdot \cos(\theta)$$
  $$\text{TTF} = \frac{\text{Distance to Fence}}{\text{Approach Speed}} \quad (\text{with Exponential Moving Average smoothing})$$

### 3.4. Explainable Threat Fusion Engine (`apps/inference/threat/`)
- **Scoring Equation**:
  $$\text{Threat Score} = \min\left(100, \sum w_i \cdot s_i - \sum d_j\right)$$
- **Configurable Weights (`configs/threat_rules.yaml`)**:
  - Base Person / Vehicle: $10\text{–}15\text{ PTS}$
  - Nominal Sitting / Safe-Area Dwell: $+0\text{ PTS}$ (Dampened, Green badge)
  - Loitering in Buffer / Restricted Zone: $+20\text{ PTS}$
  - Restricted Zone Entry: $+55\text{ PTS}$
  - Virtual Fence Proximity / Breach: $+45\text{–}65\text{ PTS}$
  - Night Low-Light Movement: $+15\text{ PTS}$
  - High Approach Velocity: $+20\text{ PTS}$
  - Whitelisted Patrol / Friendly Vehicle: $-30\text{ to }-50\text{ PTS}$
- **Severity Tiers**:
  - `LOW`: $0\text{–}39\text{ PTS}$ (Green box / badge, nominal monitoring)
  - `MEDIUM`: $40\text{–}69\text{ PTS}$ (Tactical attention)
  - `HIGH`: $70\text{–}84\text{ PTS}$ (Warning alert)
  - `CRITICAL`: $85\text{–}100\text{ PTS}$ (Red box, emergency alert)
- **Explainability Dictionary (`reasoning.py`)**:
  - `nominal_presence` $\rightarrow$ *"Stationary Nominal Presence"*
  - `restricted_zone_breach` $\rightarrow$ *"Target inside Restricted Perimeter Zone"*
  - `virtual_fence_breach` $\rightarrow$ *"Target breached Virtual Security Fence"*
  - `rapid_approach_fence` $\rightarrow$ *"Target approaching perimeter fence at high speed"*
  - `night_movement` $\rightarrow$ *"Unscheduled movement detected during restricted night hours"*
  - `prolonged_loitering` $\rightarrow$ *"Target loitering in surveillance zone"*

### 3.5. Specialist AI Pipelines & Cross-Camera Re-ID (`apps/inference/`)
- **ObjectDetector Thread Safety (`detector.py`)**: Protected with internal `_inference_lock` for safe concurrent YOLO PyTorch/ONNX inference across multi-camera streams without race conditions.
- **YuNet Face Detector (`face_detector.py`)** & **SFace Recognizer (`face_verifier.py`)**: Real ONNX inference for face identification on high-resolution crops.
- **ANPR Reader (`anpr_reader.py`)**: Multi-frame consensus OCR license plate extraction for vehicle surveillance.
- **Cross-Camera Topology Graph (`camera_graph.py`)**: Validates physical adjacency between cameras and acceptable transit time windows $[t_{\min}, t_{\max}]$.
- **Best Evidence Selection (`evidence_ranker.py`)**: Evaluates multi-camera views of an incident and automatically nominates the clearest camera view using area (30%), Laplacian sharpness (25%), confidence (25%), and framing margin (20%).

### 3.6. Resilient Database & Storage Architecture (`apps/backend/database/`)
- **Fast Non-Blocking Socket Pre-Check (`session.py`)**: Before establishing async connection pools, `session.py` performs a non-blocking TCP probe (150ms timeout) on `DATABASE_URL`. If PostgreSQL is offline, it instantly routes to the local SQLite database (`data/ibvap_db.sqlite`) with zero hanging.
- **Camera Streamer Pool Isolation (`cameras.py`)**: `get_or_create_streamer` isolates stream playback instances strictly per `camera_id` so that each camera in 2-camera, 3-camera, and 4-camera grid views decodes, tracks, and renders independently without cross-camera stream hijacking.
- **Fail-Safe Connection Probe (`probeStream`)**: Fast non-blocking verification with 4s soft timeout that seamlessly connects to live feeds without blocking operator UI workflow.
- **Durable Outbox Pattern (`outbox.py`)**: When external databases or networks undergo intermittent disruption, events are safely written to append-only JSONL files (`data/outbox/events_outbox.jsonl`) and drained upon reconnect.
- **Background Retention (`retention.py`)**: Prunes low-severity evidence after 3 days and archives old telemetry after 7 days to maintain constant bounded disk usage on edge appliances.

---

## 4. API Endpoints & Contract Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | System health, service status, and offline readiness |
| `POST` | `/api/v1/cameras` | Register a new camera node (supports flexible Camera IDs e.g. `CAM-01`, `CAM - 02`) |
| `POST` | `/api/v1/cameras/upload` | Multipart surveillance video file upload (`data/videos/`) |
| `POST` | `/api/v1/cameras/probe` | Test RTSP stream, local video file, or webcam device |
| `GET` | `/api/v1/cameras/{id}/stream` | High-throughput MJPEG tactical video stream with overlays |
| `GET` | `/api/v1/cameras/{id}/snapshot` | Instant JPEG snapshot capture |
| `POST` | `/api/v1/cameras/{id}/pause` | Pause video playback streamer |
| `POST` | `/api/v1/cameras/{id}/resume` | Resume video playback streamer |
| `POST` | `/api/v1/cameras/{id}/restart` | Restart video playback from frame 0 |
| `POST` | `/api/v1/cameras/{id}/seek` | Seek video playback to specified second |
| `POST` | `/api/v1/cameras/{id}/speed` | Adjust playback speed multiplier (0.25x - 4.0x) |
| `POST` | `/api/v1/cameras/{id}/step` | Advance single frame forward while paused |
| `POST` | `/api/v1/cameras/{id}/stop` | Stop and release video stream resources |
| `GET` | `/api/v1/cameras/{id}/targets` | Real-time active detected targets and track states |
| `GET` | `/api/v1/cameras/{id}/telemetry` | Playback position, duration, and FPS telemetry |
| `GET` | `/api/v1/events` | Query threat events with filtering (camera, severity, time) |
| `PATCH` | `/api/v1/events/{id}/ack` | Acknowledge active threat event |
| `GET` | `/api/v1/health/summary` | Aggregated camera and hardware telemetry |
| `WS` | `/ws/events` | Real-time bidirectional WebSocket event stream |

> **Note on Camera IDs & URI Encoding**: Camera IDs support standard prefixes (`CAM-xx`, `CAM - xx`, `CAM_xx`). The frontend encodes path parameters via `encodeURIComponent(cameraId)` to ensure robust transmission across all REST endpoints.

---

## 5. Development, Execution & Testing Commands

### Prerequisites:
- Python 3.10+ (tested on Python 3.10 – 3.14)
- Node.js 18+ & npm
- Windows PowerShell or Bash

### Starting the Platform:
1. **Full Platform (One-Click Launcher)**:
   ```powershell
   powershell -ExecutionPolicy Bypass -File start_all.ps1
   ```
2. **Backend Server Standalone**:
   ```bash
   python -m uvicorn apps.backend.main:app --host 0.0.0.0 --port 8000
   ```
3. **Frontend Dashboard Standalone**:
   ```bash
   cd apps/dashboard
   npm run dev
   ```

### Executing Unit Tests:
```bash
python -m pytest tests/unit -v
```
*(All 110 test modules must pass with 0 failures).*

---

## 6. AI Engineer Guidelines & Coding Rules

When continuing work or modifying any part of this codebase:
1. **Preserve Decoupled Streaming**: Never perform blocking I/O or heavy synchronous inference inside async FastAPI endpoint routes or WebSocket handlers. Use async chunking or background thread pools.
2. **Instant Pre-Cached First Frames**: LowLatencyStreamer must decode and cache the initial video frame upon capture open to guarantee instantaneous `<5ms` MJPEG stream readiness.
3. **Non-Blocking Microservice Resilience**: Never allow network probes (PostgreSQL, Redis) to block the uvicorn event loop. Use sub-50ms non-blocking raw socket pre-checks with automatic fallback to local SQLite and in-memory caches.
4. **Deterministic Bounding**: All threat scores must remain clamped within `[0, 100]`. Never allow unweighted metrics or arbitrary multipliers to exceed bounds.
5. **Ground-Contact Geometry**: Always use bottom-center `((x1+x2)/2, y2)` for ground polygon intersection and fence distance calculations.
6. **Offline Autonomy**: Never add a dependency on an external cloud service without providing a complete, self-healing local fallback (e.g. SQLite for Postgres, in-memory LRU for Redis, local disk for S3/MinIO).
7. **RFC-Compliant MJPEG Streaming**: Every multipart JPEG frame in `_frame_stream` must include the `Content-Length` header and a periodic heartbeat refresh (<=0.5s) to ensure Chrome/Chromium image parsers don't drop or time out the continuous stream.
8. **Client CORS & Lifecycle Management**: Streaming `<img>` elements must avoid `crossOrigin="anonymous"` when rendered over same-origin Vite proxies to prevent Chromium strict CORS stream abortion. Dashboard connection state defaults to `connected=true` with instant local/backend camera synchronization and video preset selectors.
9. **Synchronous Documentation Update**: Any changes to schemas, APIs, threat weights, or file structures must be updated in this file (`model.md`) in the same turn.
10. **Re-entrant Streamer Pool Locks & Non-Blocking Uploads**: `_streamer_pool_lock` in `apps/backend/api/v1/cameras.py` MUST be instantiated as `threading.RLock()` to prevent self-deadlocks when nested functions (e.g. `find_streamer` invoking `get_or_create_streamer`) execute on the same thread. File uploads to `/api/v1/cameras/upload` MUST offload disk writing to `asyncio.to_thread` using buffered `shutil.copyfileobj` with automatic Windows handle-lock fallbacks to prevent event-loop stalls.
