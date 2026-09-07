# IBVAP — FULL TEAM DEVELOPMENT & EXECUTION README

## Intelligent Border Video Analytics Platform

**GitHub Repository:** https://github.com/1pruthvik/IBVAP  
**Project:** IBVAP — Intelligent Border Video Analytics Platform  
**Team:** Infinite Horizons  
**SIH 2026 Problem Statement:** PS 26187  
**Development Model:** One repository + one branch per member + Pull Requests into `main`

---

# 0. PURPOSE OF THIS README

This document is the **complete working plan for the team**.

It explains:

- exactly what every member must build
- which files/modules each person owns
- what inputs each module receives
- what outputs each module must produce
- what technologies can be used
- how the modules connect
- what each person must test
- what each person must document
- how branches should be used
- when a task is considered complete
- what the final integrated product must demonstrate

The objective is:

> **Do not create six independent pieces of software. Build one working IBVAP product.**

---

# 1. PRODUCT OBJECTIVE

IBVAP is a software-defined AI video analytics layer that works on top of existing IP CCTV infrastructure.

The basic idea:

```text
EXISTING CCTV
      ↓
IBVAP VIDEO INGESTION
      ↓
AI DETECTION
      ↓
TRACKING
      ↓
CONTEXT ANALYSIS
      ↓
CROSS-CAMERA INTELLIGENCE
      ↓
VIRTUAL FENCE
      ↓
TIME-TO-FENCE
      ↓
THREAT FUSION
      ↓
EXPLAINABLE THREAT SCORE
      ↓
BEST EVIDENCE
      ↓
EVENT STORAGE
      ↓
REAL-TIME ALERT
      ↓
COMMAND DASHBOARD
      ↓
HUMAN OPERATOR
```

The system should be capable of operating locally at the edge.

---

# 2. CORE FEATURES

The prototype should eventually contain:

1. Existing CCTV input
2. RTSP video ingestion
3. MP4 test-video fallback
4. Person detection
5. Vehicle detection
6. Object tracking
7. Track IDs
8. Restricted zones
9. Virtual fence
10. Direction detection
11. Dwell/loitering detection
12. Night-time context
13. Conditional specialist AI
14. Face detection/Re-ID where required
15. ANPR where required
16. Cross-camera association
17. Time-to-Fence estimate
18. Threat fusion
19. Threat score 0–100
20. Explainable alert reasons
21. Best-evidence selection
22. Circular video buffer
23. Event clip generation
24. Intelligent event storage
25. Camera health monitoring
26. Offline/local operation
27. Backend APIs
28. Real-time WebSocket alerts
29. Database
30. Command dashboard
31. Human-in-the-loop operation

---

# 3. IMPORTANT INNOVATION POSITIONING

Do not tell judges:

> "We invented YOLO."

Do not tell judges:

> "We invented ANPR."

Do not tell judges:

> "We invented face recognition."

Those are established technologies.

The stronger IBVAP contribution is:

> **Explainable Multi-Camera Threat Fusion over existing CCTV infrastructure.**

The system combines multiple weak/strong signals:

```text
Person detected
      +
Restricted zone
      +
Night
      +
Loitering
      +
Toward fence
      +
Cross-camera evidence
      +
Fence proximity
      ↓
THREAT FUSION
      ↓
THREAT SCORE
      ↓
EXPLANATION
      ↓
BEST EVIDENCE
```

---

# 4. TEAM STRUCTURE

| Member | Main Role | Branch |
|---|---|---|
| **Pruthvik** | Team Lead + System Architect + Threat Intelligence + Integration | `pruthvik` |
| **Sravani** | Computer Vision Detection Support | `sravani` |
| **Ujwal** | Video Pipeline + Edge Deployment | `ujwal` |
| **Nivish** | Backend + Database + Evidence | `nivish` |
| **Sanjana** | Research + Documentation + PPT | `sanjana` |
| **Siri** | Dashboard + UI/UX + PPT Visuals | `siri-ui` |

---

# 5. WHO DEPENDS ON WHOM

```text
                         PRUTHVIK
                   SYSTEM ARCHITECTURE
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
      SRAVANI            UJWAL            NIVISH
     DETECTION        VIDEO + EDGE       BACKEND
          |                |                |
          +----------------+----------------+
                           |
                           v
                    IBVAP AI ENGINE
                           |
                           v
                         SIRI
                    DASHBOARD / UI
                           |
                           v
                       SANJANA
                  RESEARCH / PPT / DOCS
```

Actual data flow:

```text
UJWAL
Video frames
   ↓
SRAVANI
Detections
   ↓
Tracking / Context
   ↓
PRUTHVIK
Threat Intelligence
   ↓
NIVISH
Events + APIs + Storage
   ↓
SIRI
Dashboard
```

Sanjana documents and presents the complete system.

---

# 6. REPOSITORY STRUCTURE

Use this structure as the target:

```text
IBVAP/
│
├── apps/
│   │
│   ├── inference/
│   │   ├── detector/
│   │   ├── tracker/
│   │   ├── face/
│   │   ├── reid/
│   │   ├── anpr/
│   │   ├── context/
│   │   ├── threat/
│   │   ├── evidence/
│   │   └── pipeline/
│   │
│   ├── backend/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── database/
│   │   └── main.py
│   │
│   └── dashboard/
│       ├── src/
│       ├── components/
│       ├── pages/
│       ├── services/
│       └── types/
│
├── configs/
│   ├── cameras.yaml
│   ├── zones.yaml
│   ├── threat_rules.yaml
│   └── system.yaml
│
├── models/
│
├── data/
│   ├── videos/
│   ├── test/
│   └── evidence/
│
├── docs/
│   ├── architecture.md
│   ├── api-contract.md
│   ├── data-schema.md
│   ├── threat-engine.md
│   ├── deployment.md
│   ├── testing.md
│   ├── research.md
│   ├── references.md
│   └── demo-script.md
│
├── scripts/
│
├── tests/
│   ├── unit/
│   └── integration/
│
├── docker/
│
├── .env.example
├── .gitignore
├── docker-compose.yml
├── requirements.txt
└── README.md
```

---

# 7. COMMON DATA CONTRACT

This is one of the most important team agreements.

Every module must communicate using predictable structures.

## Detection object

```json
{
  "class_name": "person",
  "confidence": 0.94,
  "bbox": [320, 180, 510, 620]
}
```

## Track object

```json
{
  "track_id": "P104",
  "object_type": "person",
  "bbox": [320, 180, 510, 620],
  "confidence": 0.94,
  "camera_id": "CAM-04",
  "timestamp": "2026-09-07T18:30:00"
}
```

## Threat event

```json
{
  "event_id": "EVT-1024",
  "camera_id": "CAM-04",
  "track_id": "P104",
  "timestamp": "2026-09-07T18:30:00",
  "object_type": "person",
  "bbox": [320, 180, 510, 620],
  "confidence": 0.94,
  "zone": "restricted",
  "night": true,
  "direction": "toward_fence",
  "dwell_seconds": 31,
  "ttf_seconds": 22,
  "threat_score": 87,
  "severity": "CRITICAL",
  "reasons": [
    "restricted_zone",
    "night_movement",
    "toward_fence",
    "loitering"
  ]
}
```

Do not randomly rename:

```text
camera_id
track_id
confidence
bbox
timestamp
threat_score
reasons
```

---

# 8. PRUTHVIK — COMPLETE RESPONSIBILITY

## Branch

```text
feature/pruthvik-core
```

## Role

**Team Lead + System Architect + Threat Intelligence + Integration**

Pruthvik owns the most important system-level intelligence.

---

## 8.1 Architecture Ownership

Create:

```text
docs/architecture.md
docs/system-flow.md
docs/api-contract.md
```

Document:

- input
- video pipeline
- detection
- tracking
- specialist AI
- context
- cross-camera
- virtual fence
- Time-to-Fence
- threat fusion
- evidence
- backend
- dashboard

Create an architecture diagram.

---

# 8.2 Threat Engine

Create:

```text
apps/inference/threat/
```

Suggested files:

```text
threat_engine.py
score.py
rules.py
reasoning.py
severity.py
```

The engine receives contextual signals.

Example:

```text
restricted_zone = true
night = true
loitering = true
toward_fence = true
cross_camera = true
near_fence = true
```

It outputs:

```text
Threat Score = 87
Severity = CRITICAL
Reasons = [...]
```

---

# 8.3 Threat Rules

Create:

```text
configs/threat_rules.yaml
```

Example:

```yaml
restricted_zone: 20
night_movement: 10
toward_fence: 20
loitering: 15
cross_camera_confirmation: 15
near_virtual_fence: 10
```

The weights must be configurable.

Do not scatter numbers throughout Python code.

---

# 8.4 False Positive Reduction

This is a major demonstration feature.

Example:

### Situation A

```text
Person detected
```

Score:

```text
15
```

Result:

```text
LOW
No major alert
```

### Situation B

```text
Person
+
Restricted zone
```

Score:

```text
35
```

Result:

```text
MEDIUM
```

### Situation C

```text
Person
+
Restricted zone
+
Night
+
Toward fence
+
Loitering
+
Cross-camera confirmation
```

Score:

```text
85+
```

Result:

```text
CRITICAL
```

This shows that IBVAP does not blindly alert on every detection.

---

# 8.5 Explainable Reasoning

Create an output such as:

```text
THREAT SCORE: 87/100

WHY?

1. Restricted-zone entry
2. Night movement
3. Direction toward virtual fence
4. Loitering detected
5. Supporting evidence from another camera
6. Close to virtual fence
```

This must be sent to:

```text
Backend
Dashboard
Evidence record
```

---

# 8.6 Virtual Fence

Define a virtual line/polygon.

Example:

```text
CAMERA
|
|   Person
|      ↓
|      ↓
|--------------------  VIRTUAL FENCE
```

Detect:

```text
approaching
crossing
distance
direction
```

Do not rely only on bounding-box centre if a more suitable reference point is required. Define the chosen point consistently.

---

# 8.7 Time-to-Fence

Inputs:

```text
current position
fence position
estimated direction
estimated speed
```

Output:

```text
Estimated Time-to-Fence: 22 seconds
```

Recalculate continuously.

Example:

```text
T = distance / speed
```

Handle:

```text
speed = 0
direction away from fence
insufficient tracking history
```

Possible output:

```text
ttf_seconds: null
ttf_status: "not_available"
```

Do not fabricate a value.

---

# 8.8 Cross-Camera Association

Build:

```text
apps/inference/reid/
```

The association layer should consider:

```text
appearance similarity
timestamp
camera topology
movement direction
reasonable travel time
```

Example:

```text
CAM-01
Person P104
18:31:10

        ↓

CAM-02
Possible P104
18:31:24
```

Output:

```text
association_confidence = 0.82
```

Use:

```text
Possible same-person association
```

rather than claiming perfect identity.

---

# 8.9 Best Evidence

When an event appears on multiple cameras:

```text
CAM-01 → 71
CAM-02 → 93
CAM-03 → 64
```

Select:

```text
CAM-02
```

Quality factors:

- object size
- sharpness
- occlusion
- visibility
- face visibility
- plate visibility
- camera angle
- overall image quality

---

# 8.10 Graceful Degradation

The system must not collapse if one specialist module fails.

Examples:

```text
Face module fails
      ↓
Tracking continues
```

```text
ANPR fails
      ↓
Vehicle tracking continues
```

```text
Internet fails
      ↓
Local AI continues
```

```text
GPU overloaded
      ↓
Lower inference profile
```

---

# 8.11 Pruthvik Final Deliverables

```text
Architecture
Threat engine
Threat rules
Threat scoring
Severity
Explainable reasoning
Virtual fence
Time-to-Fence
Cross-camera association
Best evidence
Integration
Final system testing
Demo coordination
```

---

# 9. SRAVANI — COMPLETE RESPONSIBILITY

## Branch

```text
feature/sravani-detection
```

## Role

**Computer Vision Detection Support**

The scope is intentionally focused.

Sravani should deliver a stable detector that other team members can consume.

---

# 9.1 Environment Setup

Install and verify:

```text
Python
OpenCV
YOLO package/runtime
NumPy
```

Create a detector environment.

Document installation.

---

# 9.2 Detector

Create:

```text
apps/inference/detector/
```

Files:

```text
detector.py
schemas.py
config.py
README.md
```

The detector must accept:

```text
image/frame
```

and return:

```text
detections
```

---

# 9.3 Required Detection Classes

Prototype:

```text
person
car
truck
bus
motorcycle
```

If the selected model uses different class naming, normalize it to the IBVAP schema.

---

# 9.4 Bounding Box

Every detection needs:

```text
x1
y1
x2
y2
```

Validate that:

```text
x1 < x2
y1 < y2
```

and coordinates stay inside the frame.

---

# 9.5 Confidence

Return confidence:

```text
0.0–1.0
```

Do not hide confidence.

The threat engine may later use confidence to reduce weak detections.

---

# 9.6 Detector Interface

Example:

```python
detections = detector.detect(frame)
```

Expected:

```python
[
    {
        "class_name": "person",
        "confidence": 0.94,
        "bbox": [320, 180, 510, 620]
    }
]
```

---

# 9.7 Test Videos

Test at minimum:

```text
1. Daytime
2. Night/low-light
3. Multiple people/vehicles
```

Record:

```text
FPS
confidence
missed objects
false detections
```

---

# 9.8 Detector Documentation

Write:

```text
Model
Model version
Input resolution
Confidence threshold
Classes
Hardware
FPS
Known limitations
```

---

# 9.9 Handoff to Ujwal

Sravani's output must be easy for Ujwal to connect.

Provide:

```text
Input
Output schema
Example
Test command
```

Example:

```text
python scripts/test_detector.py --source data/videos/test.mp4
```

---

# 9.10 Sravani Final Deliverables

```text
detector.py
schemas.py
config.py
README.md
test script
sample output
benchmark notes
```

No need to own:

```text
Threat engine
Time-to-Fence
Backend
Database
Dashboard
Cross-camera system
Final deployment
```

---

# 10. UJWAL — COMPLETE RESPONSIBILITY

## Branch

```text
feature/ujwal-video-edge
```

## Role

**Video Pipeline + Edge Deployment Engineer**

Ujwal owns the path:

```text
CCTV → Frame → AI
```

---

# 10.1 Video Inputs

Support:

```text
MP4
RTSP
```

Optional:

```text
ONVIF camera discovery/configuration
```

MP4 must work even when no physical camera exists.

---

# 10.2 Video Ingestion

Build:

```text
apps/inference/pipeline/
```

Responsibilities:

```text
open stream
decode frames
timestamp frames
handle disconnect
reconnect
send frames to detector
```

---

# 10.3 RTSP Reconnection

If stream fails:

```text
Stream lost
   ↓
wait
   ↓
retry
   ↓
reconnect
   ↓
continue
```

Do not crash the complete application.

---

# 10.4 Camera Manager

Create camera configuration:

```yaml
cameras:
  - camera_id: CAM-01
    name: Border Gate 01
    source: rtsp://...
    enabled: true

  - camera_id: CAM-02
    name: Border Road 02
    source: rtsp://...
    enabled: true
```

Never commit real passwords or private camera URLs.

---

# 10.5 Camera Health

Track:

```text
online
offline
FPS
latency
resolution
frozen
blur
brightness
dropped frames
```

Example:

```json
{
  "camera_id": "CAM-01",
  "status": "online",
  "fps": 24,
  "latency_ms": 82,
  "blur_score": 0.18
}
```

---

# 10.6 Quality Analysis

Calculate or approximate:

```text
brightness
sharpness
contrast
resolution
frozen-frame detection
```

If quality is poor:

```text
quality = poor
```

Downstream confidence can be reduced or marked degraded.

---

# 10.7 Frame Scheduler

Do not run every expensive model on every frame.

Prototype strategy:

```text
LOW RISK     → 5 FPS
HIGH RISK    → 15 FPS
CRITICAL     → 25 FPS
```

These values are configurable and must be benchmarked on actual hardware.

---

# 10.8 Circular Buffer

Keep recent frames/video.

Example:

```text
10 seconds before event
        +
event
        +
10 seconds after event
```

When a critical event occurs:

```text
SAVE CLIP
```

This is essential for evidence.

---

# 10.9 Edge Deployment

Target:

```text
CCTV
 ↓
Local LAN
 ↓
Edge Computer
 ↓
AI
 ↓
Local storage
 ↓
Dashboard
```

The system must not require continuous internet.

---

# 10.10 GPU Optimization

If NVIDIA hardware is available:

```text
TensorRT
FP16
DeepStream
GPU decoding
```

Measure:

```text
FPS
GPU utilization
CPU utilization
RAM
VRAM
latency
```

---

# 10.11 Ujwal Final Deliverables

```text
video ingestion
RTSP support
MP4 fallback
reconnection
camera manager
camera health
quality analysis
frame scheduler
circular buffer
edge deployment
GPU optimization
performance benchmark
```

---

# 11. NIVISH — COMPLETE RESPONSIBILITY

## Branch

```text
feature/nivish-backend
```

## Role

**Backend + Database + Evidence + Real-Time Communication**

---

# 11.1 Backend Setup

Use:

```text
Python
FastAPI
Pydantic
WebSocket
```

Create:

```text
apps/backend/
```

---

# 11.2 Camera APIs

Implement:

```text
GET /cameras
GET /cameras/{camera_id}
GET /cameras/{camera_id}/health
```

---

# 11.3 Event APIs

Implement:

```text
GET /events
GET /events/{event_id}
POST /events
```

Optional filters:

```text
severity
camera_id
date
threat_score
event_type
```

---

# 11.4 Real-Time WebSocket

Create:

```text
/ws/events
```

Flow:

```text
AI
 ↓
Backend
 ↓
WebSocket
 ↓
Dashboard
```

When a critical event occurs, dashboard should receive it immediately.

---

# 11.5 PostgreSQL

Recommended tables:

```text
cameras
tracks
events
evidence
camera_health
```

---

# 11.6 Camera Table

Fields:

```text
camera_id
name
location
latitude
longitude
source_type
status
created_at
```

---

# 11.7 Track Table

Fields:

```text
track_id
camera_id
object_type
first_seen
last_seen
confidence
```

---

# 11.8 Event Table

Fields:

```text
event_id
camera_id
track_id
timestamp
event_type
threat_score
severity
reasons
ttf_seconds
```

---

# 11.9 Evidence Table

Fields:

```text
evidence_id
event_id
camera_id
image_path
clip_path
quality_score
is_best_evidence
timestamp
```

---

# 11.10 Redis

Use Redis for:

```text
real-time state
temporary track/event state
caching
WebSocket/event coordination
```

Do not use Redis as the permanent source of truth for historical events.

---

# 11.11 Object Storage

Use:

```text
MinIO
```

or local storage.

Store:

```text
snapshots
clips
event images
```

PostgreSQL stores metadata and paths.

---

# 11.12 Nivish Final Deliverables

```text
FastAPI
Pydantic schemas
camera API
event API
health API
WebSocket
PostgreSQL models
Redis
MinIO/local object storage
evidence service
API documentation
```

---

# 12. SIRI — COMPLETE RESPONSIBILITY

## Branch

```text
feature/siri-ui
```

## Role

**Dashboard + UI/UX + Visual Presentation**

---

# 12.1 Dashboard Goal

The dashboard must allow an operator to understand the situation quickly.

The operator should immediately see:

```text
What happened?
Where?
When?
How serious?
Why?
Which camera?
What evidence?
How much time to fence?
```

---

# 12.2 Main Dashboard

Create:

```text
Camera Grid
Threat Alerts
Threat Score
Event Timeline
System Health
```

---

# 12.3 Camera Grid

Each camera card should show:

```text
CAM-01
ONLINE
FPS: 24
```

Live view should show:

```text
bounding boxes
track IDs
virtual fence
direction
```

---

# 12.4 Threat Alert Card

Example:

```text
CRITICAL

THREAT SCORE
87 / 100

CAMERA
CAM-04

TRACK
P104

TIME-TO-FENCE
22 sec

REASONS
Restricted Zone
Night Movement
Toward Fence
Loitering
Cross-Camera Evidence
```

---

# 12.5 Evidence Panel

Show:

```text
BEST EVIDENCE
CAM-02

Image / clip
Timestamp
Camera
Track
Threat Score
Reasons
```

---

# 12.6 Map

If implemented:

```text
MapLibre
```

Show:

```text
camera locations
virtual fence
restricted zones
active incidents
track movement
```

---

# 12.7 System Health

Show:

```text
Cameras online: 5/6
GPU: 74%
FPS: 21
Storage: 62%
Internet: OFFLINE
AI Engine: RUNNING
```

The dashboard should make offline operation visible.

---

# 12.8 UI States

Design:

```text
Normal
Medium
High
Critical
Camera Offline
No Evidence
No Time-to-Fence
Loading
Error
```

Do not design only the perfect case.

---

# 12.9 Siri Final Deliverables

```text
dashboard
camera grid
alert cards
threat panel
evidence panel
event timeline
system health
map
responsive layout
UI documentation
PPT visuals
```

---

# 13. SANJANA — COMPLETE RESPONSIBILITY

## Branch

```text
feature/sanjana-research
```

## Role

**Research + Documentation + SIH Presentation Content**

---

# 13.1 Research Areas

Study and document:

```text
Intelligent Video Analytics
Border Surveillance
Existing CCTV Analytics
Edge AI
Multi-Camera Tracking
Object Detection
Threat Detection
Explainable AI
Event-Based Storage
Video Management
```

---

# 13.2 Research Notes

For each source:

```text
Title
Author
Year
Source
Main idea
Relevant technology
How it relates to IBVAP
What IBVAP adds at system level
```

Do not claim novelty for something that already exists.

---

# 13.3 Research References

Maintain:

```text
docs/references.md
```

Include sources such as:

- SIH 2026 PS 26187
- Intelligent Video Analytics research
- border-security video analytics
- existing CCTV AI deployments
- edge video analytics
- command-centre workflows

---

# 13.4 PPT

Maintain the six-slide SIH structure:

```text
1. Title
2. Idea
3. Technical Approach
4. Feasibility
5. Impact & Benefits
6. Research & References
```

Keep:

```text
short text
large visuals
clear diagrams
strong keywords
```

Avoid:

```text
large paragraphs
tiny fonts
unexplained technical jargon
```

---

# 13.5 Demo Script

Create:

```text
docs/demo-script.md
```

Include:

```text
Opening
Problem
Solution
Live demo
Threat example
False-positive example
Offline demonstration
Closing pitch
```

---

# 13.6 Sanjana Final Deliverables

```text
research notes
references
README documentation
architecture explanation
PPT content
demo script
SIH documentation
```

---

# 14. CONDITIONAL AI DESIGN

This is a shared architecture rule.

Do not execute every expensive model on every object.

Use:

```text
OBJECT DETECTION
       |
       +---- PERSON
       |       ↓
       |    FACE / RE-ID
       |
       +---- VEHICLE
       |       ↓
       |     ANPR
       |
       +---- SUSPICIOUS EVENT
               ↓
         BEHAVIOUR ANALYSIS
```

Benefits:

```text
lower GPU usage
lower latency
better scalability
less unnecessary computation
```

---

# 15. SPECIALIST AI OWNERSHIP

| Feature | Primary | Integration |
|---|---|---|
| YOLO detection | Sravani | Ujwal |
| ByteTrack | Ujwal/Pruthvik | Sravani output |
| Face | Pruthvik | Sravani support if required |
| Re-ID | Pruthvik | Ujwal |
| ANPR | Pruthvik | Nivish |
| Behaviour | Pruthvik | Ujwal |
| Threat engine | Pruthvik | Nivish |
| Evidence | Nivish | Pruthvik |
| Dashboard | Siri | Nivish |

---

# 16. TECHNOLOGY STACK

Recommended:

## Video

```text
OpenCV
GStreamer
DeepStream where NVIDIA is available
```

## Detection

```text
YOLO-family model
ONNX
TensorRT where appropriate
```

Pin the exact model/version used by the prototype.

## Tracking

```text
ByteTrack
```

## Face / Re-ID

```text
SCRFD
ArcFace/InsightFace-style embeddings
OSNet/Torchreid-style Re-ID
```

## ANPR

```text
plate detector
PaddleOCR or equivalent OCR
```

## Backend

```text
FastAPI
Python
WebSocket
```

## Database

```text
PostgreSQL
PostGIS
Redis
```

## Storage

```text
MinIO
local object storage
```

## Dashboard

```text
React
TypeScript
Tailwind
MapLibre
```

## Deployment

```text
Docker
NVIDIA Container Toolkit where applicable
```

## Monitoring

```text
Prometheus
Grafana
```

---

# 17. CONFIGURATION FILES

## cameras.yaml

Contains:

```text
camera ID
name
location
source
enabled
```

## zones.yaml

Contains:

```text
restricted zones
virtual fences
camera association/topology
```

## threat_rules.yaml

Contains:

```text
signal weights
thresholds
severity levels
```

Do not hard-code everything.

---

# 18. GIT WORKFLOW

## Clone

```bash
git clone https://github.com/1pruthvik/IBVAP.git
cd IBVAP
```

## Update main

```bash
git checkout main
git pull origin main
```

## Create your branch

Example:

```bash
git checkout -b feature/sravani-detection
```

---

# 19. DAILY BRANCH WORKFLOW

Before work:

```bash
git checkout main
git pull origin main
git checkout feature/your-branch
git merge main
```

Then work.

After work:

```bash
git status
git add .
git commit -m "feat: add detector output schema"
git push origin feature/your-branch
```

Create Pull Request.

---

# 20. PULL REQUEST FORMAT

Every PR should contain:

```text
## What changed?

## Why?

## Files changed?

## How to test?

## Expected output?

## Screenshots/video if UI?

## Any breaking changes?
```

---

# 21. MERGE RULE

No one should silently overwrite another person's work.

Before modifying another person's module:

```text
Ask owner
↓
Agree interface
↓
Make change
↓
PR
↓
Review
↓
Merge
```

---

# 22. BRANCH OWNERSHIP

### Pruthvik

```text
feature/pruthvik-core
```

Own:

```text
architecture
threat
context
integration
```

### Sravani

```text
feature/sravani-detection
```

Own:

```text
detector
```

### Ujwal

```text
feature/ujwal-video-edge
```

Own:

```text
video
edge
camera health
```

### Nivish

```text
feature/nivish-backend
```

Own:

```text
backend
database
storage
```

### Sanjana

```text
feature/sanjana-research
```

Own:

```text
research
docs
PPT content
```

### Siri

```text
feature/siri-ui
```

Own:

```text
dashboard
visuals
PPT graphics
```

---

# 23. DEVELOPMENT ORDER

Do not build everything simultaneously.

## Stage 1

```text
Ujwal → video input
Sravani → YOLO
```

Result:

```text
Video → YOLO → Bounding Boxes
```

---

## Stage 2

```text
Tracking
```

Result:

```text
Person P101
Person P102
Vehicle V201
```

---

## Stage 3

```text
Zones
Fence
Direction
Dwell
Night
```

---

## Stage 4

```text
Threat Engine
```

Result:

```text
Threat Score
```

---

## Stage 5

```text
Time-to-Fence
```

---

## Stage 6

```text
Face/Re-ID
ANPR
```

Only invoke when necessary.

---

## Stage 7

```text
Cross-camera association
```

---

## Stage 8

```text
Evidence storage
```

---

## Stage 9

```text
Backend
Dashboard
```

---

## Stage 10

```text
Full integration
Testing
Demo
```

---

# 24. TEST SCENARIOS

## Scenario 1 — Normal Person

```text
Person walking in safe zone
```

Expected:

```text
Detection
Tracking
LOW threat
No critical alert
```

---

## Scenario 2 — Restricted Zone

```text
Person enters restricted zone
```

Expected:

```text
Zone signal
Threat score increases
Alert depending on configured threshold
```

---

## Scenario 3 — Night Movement

```text
Person moves at night
```

Expected:

```text
Night context
Score increases
```

---

## Scenario 4 — Toward Fence

```text
Person moves toward virtual fence
```

Expected:

```text
Direction = toward_fence
TTF calculated when sufficient history exists
```

---

## Scenario 5 — Combined Threat

```text
Restricted zone
+
Night
+
Loitering
+
Toward fence
+
Near fence
```

Expected:

```text
HIGH/CRITICAL
Explainable alert
Evidence
```

---

## Scenario 6 — Cross Camera

```text
CAM-01
Person P104

        ↓

CAM-02
Possible P104
```

Expected:

```text
association
confidence
timeline
```

---

## Scenario 7 — False Positive

```text
Person
+
one weak signal
```

Expected:

```text
low/moderate score
no unnecessary critical alert
```

---

## Scenario 8 — Camera Failure

```text
CAM-03 offline
```

Expected:

```text
Dashboard shows OFFLINE
Other cameras continue
AI system continues
```

---

## Scenario 9 — Internet Failure

Turn internet off.

Expected:

```text
Detection continues
Threat scoring continues
Evidence continues
Database continues
Dashboard continues
```

---

# 25. PERFORMANCE BENCHMARK

Measure:

```text
FPS
end-to-end latency
GPU utilization
CPU utilization
RAM
VRAM
camera count
dropped frames
event generation time
```

For example:

```text
Camera count: 4
Average FPS: __
Latency: __ ms
GPU: __ %
CPU: __ %
RAM: __ GB
```

Never invent benchmark numbers.

Measure them.

---

# 26. FAILURE HANDLING

## Detector failure

System should log:

```text
detector unavailable
```

and recover if possible.

## Tracker failure

Detection should continue.

## Face failure

Tracking should continue.

## ANPR failure

Vehicle tracking should continue.

## Backend failure

Local inference should ideally continue and queue/retry events.

## Internet failure

Core operation continues.

## Storage failure

System should log the problem and avoid crashing the entire pipeline.

## Camera failure

Only that camera should be marked unavailable.

---

# 27. SECURITY

Never commit:

```text
passwords
API keys
tokens
camera credentials
private RTSP URLs
.env
```

Use:

```text
.env.example
```

Example:

```env
DATABASE_URL=
REDIS_URL=
MINIO_ENDPOINT=
MODEL_PATH=
```

---

# 28. EVIDENCE POLICY

When an important event occurs:

```text
CIRCULAR BUFFER
      ↓
PRE-EVENT
      +
EVENT
      +
POST-EVENT
      ↓
EVIDENCE CLIP
```

Store:

```text
event ID
camera
timestamp
track
threat score
reasons
best evidence
clip path
```

Avoid saving every second of every camera unnecessarily.

---

# 29. CAMERA COVERAGE / BLIND SPOTS

The system should record:

```text
camera position
coverage
restricted zones
virtual fences
```

If a region has no camera coverage, dashboard can indicate:

```text
COVERAGE GAP
```

This is useful for command-centre awareness.

---

# 30. HUMAN-IN-THE-LOOP

IBVAP should assist the operator.

Correct model:

```text
AI detects
   ↓
AI scores
   ↓
AI explains
   ↓
AI preserves evidence
   ↓
HUMAN OPERATOR DECIDES
```

Do not claim that the AI independently makes operational/security decisions.

---

# 31. DOCUMENTATION REQUIREMENTS

Every major module must have:

```text
Purpose
Input
Output
Installation
Usage
Configuration
Example
Known limitations
Testing
Owner
```

Example:

```text
## Detector

Purpose:
Detect people and vehicles.

Input:
OpenCV frame.

Output:
Detection objects.

Run:
python scripts/test_detector.py

Owner:
Sravani

Limitations:
Low-light accuracy depends on source-camera quality.
```

---

# 32. FINAL REPOSITORY QUALITY CHECK

Before SIH submission:

```text
[ ] main runs
[ ] installation documented
[ ] .env.example exists
[ ] no secrets committed
[ ] requirements pinned
[ ] Docker works if used
[ ] detector works
[ ] tracking works
[ ] threat engine works
[ ] dashboard works
[ ] backend works
[ ] evidence works
[ ] offline mode tested
[ ] demo videos included/documented
[ ] architecture diagram included
[ ] API documented
[ ] screenshots included
[ ] SIH PPT finalized
```

---

# 33. FINAL DEMO SCRIPT

## Opening — 30 seconds

> "IBVAP transforms existing CCTV infrastructure into an intelligent, explainable border-surveillance platform without requiring replacement of the camera infrastructure."

---

## Step 1

Show normal CCTV.

```text
Existing CCTV
```

---

## Step 2

Person appears.

```text
Person detected
Track P104
```

---

## Step 3

Person enters restricted area.

```text
Restricted zone
```

Threat score increases.

---

## Step 4

Night context.

```text
Night movement
```

---

## Step 5

Person moves toward fence.

```text
Direction: Toward Fence
Estimated Time-to-Fence: 22 sec
```

---

## Step 6

Second camera sees the person.

```text
Cross-camera association
```

---

## Step 7

Threat engine combines signals.

```text
THREAT SCORE: 87/100
```

---

## Step 8

Explain why.

```text
Restricted zone
Night
Toward fence
Loitering
Cross-camera evidence
```

---

## Step 9

Show best evidence.

```text
CAM-02
Best Evidence
```

---

## Step 10

Turn off internet.

Show:

```text
Internet: OFFLINE
AI: RUNNING
Dashboard: RUNNING
```

This is a strong practical demonstration.

---

# 34. WHAT NOT TO DO

Do not:

```text
❌ build features without integrating them
❌ use random JSON structures
❌ hard-code camera passwords
❌ commit model binaries unnecessarily
❌ claim unsupported accuracy
❌ claim every detection is a threat
❌ call Time-to-Fence a guaranteed prediction
❌ claim invented AI algorithms
❌ depend entirely on internet/cloud
❌ create a dashboard that only shows fake data
❌ make slides before understanding the actual implementation
```

---

# 35. WHAT TO PRIORITIZE IF TIME IS SHORT

If the team has limited time, prioritize:

### Priority 1

```text
Video
+
YOLO
+
Tracking
```

### Priority 2

```text
Virtual Fence
+
Threat Score
+
Explainable Reasons
```

### Priority 3

```text
Time-to-Fence
+
Evidence
```

### Priority 4

```text
Dashboard
+
Backend
```

### Priority 5

```text
Cross-camera
+
ANPR
+
Face/Re-ID
```

A smaller working system is better than ten incomplete modules.

---

# 36. FINAL PRODUCT TARGET

The minimum convincing IBVAP prototype should be:

```text
4–6 CCTV/video feeds
        ↓
Local Edge Computer
        ↓
Detection
        ↓
Tracking
        ↓
Context
        ↓
Virtual Fence
        ↓
Threat Fusion
        ↓
0–100 Explainable Score
        ↓
Time-to-Fence
        ↓
Evidence
        ↓
Backend
        ↓
Dashboard
        ↓
Human Operator
```

---

# 37. FINAL RESPONSIBILITY TABLE

| Area | Owner | Final Output |
|---|---|---|
| Architecture | Pruthvik | System design |
| Detection | Sravani | Person/vehicle detections |
| Video ingestion | Ujwal | Frames from CCTV |
| Tracking | Ujwal + Pruthvik | Track IDs |
| Camera health | Ujwal | Health status |
| Face/Re-ID | Pruthvik | Specialist identity/association signals |
| ANPR | Pruthvik | Plate information |
| Context | Pruthvik | Zone/night/direction/dwell |
| Virtual fence | Pruthvik | Fence events |
| Time-to-Fence | Pruthvik | TTF estimate |
| Threat fusion | Pruthvik | 0–100 score |
| Explainability | Pruthvik | Reasons |
| Evidence | Nivish | Images/clips/metadata |
| Backend | Nivish | APIs |
| Database | Nivish | Persistent event data |
| Dashboard | Siri | Operator UI |
| Research | Sanjana | Research/reference base |
| PPT | Sanjana + Siri | SIH presentation |
| Integration | Pruthvik | Final product |

---

# 38. FINAL RULE

The team should remember this:

```text
SRAVANI
   ↓
"WHAT OBJECT IS THERE?"

UJWAL
   ↓
"HOW DO WE GET AND PROCESS THE VIDEO?"

PRUTHVIK
   ↓
"WHAT DOES THE COMBINATION OF SIGNALS MEAN?"

NIVISH
   ↓
"HOW DO WE STORE AND SERVE THE INFORMATION?"

SIRI
   ↓
"HOW DOES THE OPERATOR SEE IT?"

SANJANA
   ↓
"HOW DO WE DOCUMENT AND PRESENT IT?"
```

Together:

```text
                IBVAP
                  |
        +---------+---------+
        |         |         |
     PERCEIVE   UNDERSTAND  ACT
        |         |         |
        v         v         v
    Detection   Threat    Alert
    Tracking    Fusion    Evidence
        |         |         |
        +---------+---------+
                  |
                  v
           HUMAN OPERATOR
```

**Build one product. Keep interfaces stable. Test every module. Merge only working code.**
