# IBVAP — Intelligent Border Video Analytics Platform   exsiting cctv with ai modules
<img width="633" height="587" alt="image" src="https://github.com/user-attachments/assets/6c9ed361-78a7-4ed7-9f79-e73f9f112e7d" />



[![Platform](https://img.shields.io/badge/Platform-IBVAP-blue.svg)](https://github.com/1pruthvik/IBVAP)
[![Branch](https://img.shields.io/badge/Branch-feature%2Fpruthvik--core-green.svg)](https://github.com/1pruthvik/IBVAP)
[![Tests](https://img.shields.io/badge/Tests-28%2F28%20Passed-emerald.svg)](tests/)
[![License](https://img.shields.io/badge/License-MIT-purple.svg)](LICENSE)

**IBVAP** is an edge-native, air-gapped intelligence platform designed to operate on top of standard IP CCTV border security infrastructure. It eliminates operator alert fatigue by synthesizing spatial, temporal, kinematic, and visual evidence into **Explainable Multi-Camera Threat Fusion**.

---

## 🏛️ Core System Architecture

```text
DETECTION (YOLO Edge Ingestion)
       ↓ DetectionResult(class_name, confidence, bbox)
TRACKING (ByteTrack / Track State)
       ↓ TrackObject(track_id, camera_id, bbox, timestamp)
CONTEXT ENGINE (Spatial & Kinematic Intelligence)
       ├── Ground-Contact Reference Point (Bottom-Center ((x1+x2)/2, y2))
       ├── Polygon Zones (Ray-Casting Point-in-Polygon)
       ├── Virtual Fence Proximity (Point-to-Segment Euclidean Distance)
       ├── Trajectory & Dwell Analysis (Speed px/s, Loitering Radius > 20s)
       ├── Operational Hours Filter (Midnight Crossover 19:00 -> 06:00)
       └── ESTIMATED TIME-TO-FENCE (TTF = Distance / Velocity + MA Smoothing)
       ↓ ContextAnalysisResult
CROSS-CAMERA ASSOCIATION (Re-ID & Spatial Plausibility)
       ├── Camera Topology Adjacency Graph (configs/zones.yaml)
       ├── Transition Time Window Validator ([min_s, max_s])
       └── Appearance Similarity (Cosine Similarity & Re-ID Abstraction)
       ↓
THREAT FUSION & EXPLAINABLE REASONING
       ├── Dynamic YAML Signal Weighting & Scoring (0–100, Clamped & Stable)
       ├── Severity Classifier (LOW, MEDIUM, HIGH, CRITICAL)
       ├── Explainable Human-Readable Reason Mapper (REASON_LABELS)
       └── Event Lifecycle Tracking (ACTIVE, UPDATED, RESOLVED, Debounce Cooldown)
       ↓
BEST EVIDENCE SELECTION ENGINE
       ├── Multidimensional Quality Scoring (Area, Laplacian Sharpness, Conf, Margin)
       └── Explainable Camera Selection ("Selected CAM-02 based on sharpness & resolution")
       ↓ ThreatEvent Schema
COMMAND CENTRE DASHBOARD (React + TypeScript + Three.js 3D WebGL)
```

---

## 🚀 Key Modules Implemented in `feature/pruthvik-core`

### 1. Spatial & Context Intelligence Engine (`apps/inference/context/`)
- **Ground-Contact Calculation (`geometry.py`)**: Uses the bottom-center of 2D bounding boxes `((x1+x2)/2, y2)` for accurate ground-plane zone intersection and fence proximity.
- **Zone Engine (`zone_manager.py`)**: Dynamic ray-casting point-in-polygon verification driven by `configs/zones.yaml`.
- **Movement & Loitering (`movement.py`)**: Trajectory sliding window (`TrackHistoryManager`), velocity calculation in px/s, and dwell detection within configurable radius (50px / 20s).
- **Night Operational Hours (`night.py`)**: Robust time validator supporting midnight crossover windows (e.g., 19:00 to 06:00).
- **Estimated Time-to-Fence (`time_to_fence.py`)**: The **only predictive component** in the architecture. Calculates approach velocity vector and remaining seconds to fence with moving average smoothing.

### 2. Explainable Threat Fusion & Scoring Engine (`apps/inference/threat/`)
- **Modular Scoring (`scoring.py`, `rules.py`)**: Combines active contextual signals (`restricted_zone`: +25, `night_movement`: +15, `toward_fence`: +20, `loitering`: +15, `cross_camera_confirmation`: +15, `near_virtual_fence`: +15) capped at 100.
- **Confidence Handling**: Does not allow detection confidence to destroy legitimate high-risk events; separates situational threat score from evidence quality metrics.
- **Severity Levels (`severity.py`)**: Configurable YAML thresholds (`LOW`: 0–25, `MEDIUM`: 26–50, `HIGH`: 51–70, `CRITICAL`: 71–100).
- **Explainability (`reasoning.py`)**: Maps internal signal keys to operator-ready human explanations.
- **Event Lifecycle (`threat_engine.py`)**: Stateful track tracking, alert debouncing cooldown (10s), escalation (`LOW -> MEDIUM -> HIGH -> CRITICAL`), de-escalation, and resolution.

### 3. Cross-Camera Association & Re-ID (`apps/inference/reid/`)
- **Topology Graph (`camera_graph.py`)**: Restricts association to physically connected cameras and validates plausible transition time windows (e.g. CAM-01 to CAM-02: [10s, 45s]).
- **Re-ID Abstraction (`similarity.py`)**: Clean `ReIDProvider` interface with edge-compatible color histograms, cosine similarity, and development mock providers.
- **Associator (`association.py`)**: Produces structured `"Possible same-person association"` corroboration.

### 4. Best-Evidence Selection Engine (`apps/inference/evidence/`)
- **Quality Evaluator (`quality.py`)**: Multi-factor scoring combining object pixel area (30%), Laplacian variance sharpness (25%), detection confidence (25%), aspect ratio (10%), and edge clipping penalties (10%).
- **Ranker (`evidence_ranker.py`)**: Evaluates multi-camera views of an incident and automatically selects and explains the clearest camera feed.

### 5. Conditional AI Orchestrator (`apps/inference/pipeline/orchestrator.py`)
- Central pipeline coordinator with **graceful degradation** (continues uninterrupted single-camera tracking and threat evaluation if cross-camera or specialist AI models are unavailable).

### 6. Command Centre Dashboard (`apps/dashboard/`)
- **Border Defence Command Centre UI**: Built with React, TypeScript, and Tailwind CSS.
- **3D WebGL Sector View (`BorderScene.tsx`)**: Lightweight Three.js scene showing physical camera nodes, coverage cones, virtual fence boundary, moving target marker with vector arrow, and cross-camera connection rays.
- **Surveillance Area (`CCTVViewer.tsx`)**: Realistic CCTV stream overlay, targeting brackets, distance telemetry, and virtual fence boundary line.
- **Radial Threat Score (`ThreatPanel.tsx`)**: Circular gauge, severity badge, activated explainable signals, Estimated TTF countdown, and best evidence callout.
- **Multi-Camera Scale (`CameraStrip.tsx`)**: Scales to 24+ perimeter cameras with smooth horizontal scrolling and sector filters.
- **Event Audit Modal (`EventDetailsModal.tsx`)**: Full deep-dive audit view for threat events.

---

## 📁 Repository Directory Structure

```text
IBVAP/
├── apps/
│   ├── backend/                     # FastAPI Backend & WebSockets
│   │   ├── api/                     # /cameras, /events, /ws/events
│   │   └── main.py                  # Entry point (port 8000)
│   ├── dashboard/                   # React + TypeScript + Three.js Command Centre
│   │   ├── src/
│   │   │   ├── components/
│   │   │   │   ├── Border3D/        # Three.js WebGL 3D Sector View
│   │   │   │   ├── CommandCentre/   # CCTVViewer, ThreatPanel, CameraStrip, etc.
│   │   │   │   └── Events/          # EventDetailsModal, etc.
│   │   │   ├── pages/               # Dashboard, EventsPage, CamerasPage, SystemPage
│   │   │   ├── services/            # REST API, WebSocket Client, Demo Scenarios
│   │   │   └── types/               # ThreatEvent & Camera TypeScript schemas
│   │   ├── package.json
│   │   └── vite.config.ts           # Vite + Tailwind + Proxy setup (port 3000)
│   └── inference/                   # Core AI Intelligence Layer
│       ├── context/                 # ContextEngine, Geometry, Movement, Dwell, Night, TTF
│       ├── threat/                  # ThreatFusionEngine, Scoring, Rules, Severity, Reasoning
│       ├── reid/                    # CrossCameraAssociator, TopologyGraph, ReIDProvider
│       ├── evidence/                # BestEvidenceRanker, Quality Evaluator
│       ├── tracker/                 # TrackObject, SimpleTrackState
│       ├── detector/                # YOLO Object Detector Wrapper
│       └── pipeline/                # CoreAIOrchestrator, Circular Buffer, Ingestion
├── configs/
│   ├── cameras.yaml                 # Registered camera definitions
│   ├── zones.yaml                   # Polygon zones, virtual fences & topology
│   ├── threat_rules.yaml            # Weights, thresholds, dwell & TTF limits
│   └── system.yaml                  # Variable FPS scheduling & storage settings
├── docs/                            # Comprehensive Technical Architecture Docs
│   ├── context-engine.md            # Context engine algorithms & reference point
│   ├── time-to-fence.md             # TTF formulation, smoothing & limitations
│   ├── threat-engine.md             # Threat weights, severity & lifecycle
│   ├── cross-camera.md              # Topology, transition timing & Re-ID
│   ├── evidence-selection.md        # Quality scoring & camera ranking
│   ├── data-schema.md               # ThreatEvent & ContextAnalysisResult schemas
│   ├── api-contract.md              # Python API interfacing hierarchy
│   ├── testing.md                   # Test suite guide & scenario coverage
│   └── architecture.md              # System block diagram & component boundaries
├── scripts/
│   ├── run_pipeline.py              # CLI demonstration & test runner
│   └── test_detector.py             # Detector smoke test
└── tests/
    ├── unit/                        # Unit tests (Geometry, Movement, TTF, Threat, Re-ID, Evidence)
    └── integration/                 # End-to-end multi-signal fusion integration tests
```

---

## 🧪 Test Suite & Verification

All **28 tests** across unit and integration suites pass in `< 1.0s`:

```bash
# Run the complete test suite
python -m pytest -v
```

### Verified Scenarios:
| Test File | Coverage |
|---|---|
| [`tests/unit/test_geometry.py`](file:///c:/Users/Pruthvik/Desktop/sih/IBVAP/tests/unit/test_geometry.py) | Bottom-center ground contact point, ray-casting point-in-polygon, line distance, segment intersection |
| [`tests/unit/test_movement.py`](file:///c:/Users/Pruthvik/Desktop/sih/IBVAP/tests/unit/test_movement.py) | Sliding window eviction, velocity estimation, stationary vs moving, toward/away fence direction, loitering dwell |
| [`tests/unit/test_ttf.py`](file:///c:/Users/Pruthvik/Desktop/sih/IBVAP/tests/unit/test_ttf.py) | Valid approach velocity, stationary target, moving away, insufficient history, moving average filter |
| [`tests/unit/test_context.py`](file:///c:/Users/Pruthvik/Desktop/sih/IBVAP/tests/unit/test_context.py) | Integrated context analysis, operational hours with midnight crossover (19:00 to 06:00) |
| [`tests/unit/test_threat_engine.py`](file:///c:/Users/Pruthvik/Desktop/sih/IBVAP/tests/unit/test_threat_engine.py) | Baseline threat, fused multi-signal critical score, rule weight normalization |
| [`tests/unit/test_reasoning.py`](file:///c:/Users/Pruthvik/Desktop/sih/IBVAP/tests/unit/test_reasoning.py) | Machine-to-human reason mappings, score bounds [0, 100], severity classification |
| [`tests/unit/test_cross_camera.py`](file:///c:/Users/Pruthvik/Desktop/sih/IBVAP/tests/unit/test_cross_camera.py) | Camera topology graph, transition time window bounds, cosine similarity, multi-camera correlation |
| [`tests/unit/test_evidence.py`](file:///c:/Users/Pruthvik/Desktop/sih/IBVAP/tests/unit/test_evidence.py) | Multidimensional quality factors comparison (area, sharpness, confidence, margin), ranker |
| [`tests/integration/test_end_to_end_fusion.py`](file:///c:/Users/Pruthvik/Desktop/sih/IBVAP/tests/integration/test_end_to_end_fusion.py) | Benign walk (`LOW`), daytime zone intrusion (`MEDIUM`/`HIGH`), **Full SIH Critical Incursion** (`CRITICAL` 100/100, all 6 reasons, TTF 24.1s, Best Evidence CAM-04), and graceful degradation |

---

## ⚡ Quick Start & Run Commands

### 1. Start the Frontend Command Centre
```bash
cd apps/dashboard
npm run dev
```
Open **[http://localhost:3000](http://localhost:3000)** in your browser.

### 2. Start the FastAPI Backend
```bash
# In repository root
python -m uvicorn apps.backend.main:app --host 0.0.0.0 --port 8000 --reload
```
Swagger API docs: **[http://localhost:8000/docs](http://localhost:8000/docs)**  
WebSocket Endpoint: **`ws://localhost:8000/ws/events`**

### 3. Run the Interactive Threat Intelligence CLI
```bash
# Critical threat incursion scenario
python scripts/run_pipeline.py --demo-scenario critical

# Restricted zone daytime intrusion
python scripts/run_pipeline.py --demo-scenario restricted

# Normal benign perimeter patrol
python scripts/run_pipeline.py --demo-scenario benign
```

---

## 🎯 Smart India Hackathon (SIH) Demonstration Guide

During evaluation demonstrations, use the top bar demo scenario buttons (`CRITICAL`, `RESTRICTED`, `BENIGN`):

1. **Step 1 — Baseline Patrol (`BENIGN`)**:
   - Shows normal surveillance on CAM-03.
   - Threat score is **15 / 100** (`LOW`), no alarm, zero operator fatigue.
2. **Step 2 — Zone Intrusion (`RESTRICTED`)**:
   - Shows person entering Buffer Zone Alpha on CAM-01 during daytime.
   - Threat score escalates to **45 / 100** (`MEDIUM`) with reason `"Restricted-zone entry"`.
3. **Step 3 — Critical Incursion (`CRITICAL`)**:
   - **CCTV Feed**: Shows target `P-104` on CAM-04 with ground distance `42.5m` and arrow pointing `TOWARD FENCE`.
   - **3D Scene**: Visualizes CAM-04 and CAM-02 camera coverage cones, boundary fence line, target position, and cross-camera ray.
   - **Threat Score**: Displays **87 / 100** (`HIGH` / `CRITICAL`).
   - **Explainable Reasons**: Lists all 6 active triggers:
     - *Restricted-zone entry*
     - *Night movement*
     - *Movement toward virtual fence*
     - *Loitering detected*
     - *Cross-camera supporting evidence*
     - *Near virtual fence*
   - **Estimated Time-to-Fence**: Displays **22s** countdown.
   - **Best Evidence**: Recommends `CAM-02` with 94% quality score and explainable justification.
   - **Inspect Threat State**: Clicking opens the full audit breakdown modal.

---

## ⚖️ Technical Honesty & Limitations
- **Estimated Time-to-Fence (TTF)**: The prototype calculates TTF based on 2D image coordinates and pixel displacement. Converting to physical metric units requires camera homography / ground-plane calibration.
- **Re-ID Matching**: Cross-camera appearance matching is probabilistic. The system outputs `"Possible same-person association"` rather than absolute identity confirmation.
- **Low-Light / Night Accuracy**: Thermal or IR capability on edge cameras improves night detection confidence.
- **Threat Weights**: Weights are configurable heuristics loaded dynamically from `configs/threat_rules.yaml`.
