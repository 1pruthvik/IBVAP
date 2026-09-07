# IBVAP System Architecture

## 1. Overview
The Intelligent Border Video Analytics Platform (IBVAP) operates as an intelligent overlay on top of standard IP CCTV border infrastructure.

```text
+-------------------------------------------------------------+
|                     Edge Cameras (RTSP/IP)                  |
+-------------------------------------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                 Inference & Vision Engine                   |
|  - Video Ingestion & Resilient Reconnection (Ujwal)         |
|  - Real-Time Object Detection - YOLO (Sravani)              |
|  - Multi-Object Tracking & Track IDs - ByteTrack            |
|  - Spatial & Context Analysis (Zones, Virtual Fence)        |
|  - Multi-Camera Association & Re-ID                         |
|  - Threat Fusion & Explainable Scoring Engine (Pruthvik)    |
|  - Best Evidence Extraction & Circular Ring Buffer          |
+-------------------------------------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                 Backend & Storage Layer (Nivish)            |
|  - FastAPI REST Endpoints & WebSocket Server                |
|  - PostgreSQL Metadata Store                                |
|  - Redis Real-Time State Cache                              |
|  - MinIO / Local Object Store for Evidence Media            |
+-------------------------------------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                 Command Dashboard (Siri)                    |
|  - Real-Time Threat Alerts & Explainable Reason Breakdown   |
|  - Multi-Camera Live Grid with Bounding Boxes & Fences      |
|  - Time-To-Fence Proximity Countdown                        |
|  - Best Evidence Snapshot & Clip Viewer                     |
+-------------------------------------------------------------+
```

## 2. Component Boundaries
- **Edge Inference Pipeline**: Decoupled from backend via structured schemas and message streams.
- **Graceful Degradation**: If advanced specialist modules (e.g. Face / ANPR) fail or lag, core tracking and threat scoring continue uninterrupted.
- **Air-Gapped Local Operation**: All processing occurs locally at the edge station without requiring an active internet connection.
