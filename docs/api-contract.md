# IBVAP API Contract & Module Interfaces

## 1. Module Interfacing Hierarchy

```
DETECTION (Sravani)
   ↓ DetectionResult(class_name, confidence, bbox)
TRACKING (ByteTrack / Tracker)
   ↓ TrackObject(track_id, camera_id, bbox, timestamp, confidence)
CONTEXT ENGINE (Pruthvik)
   ↓ ContextAnalysisResult
THREAT FUSION & EXPLAINABILITY (Pruthvik)
   ↓ ThreatEvent
BACKEND & DASHBOARD (Nivish & Siri)
```

## 2. Python API Interfaces

### Context Engine
```python
from apps.inference.context.context_engine import ContextEngine

engine = ContextEngine(zones_config_path="configs/zones.yaml")
context = engine.analyze(
    camera_id="CAM-01",
    track_id="P104",
    bbox=(200, 315, 300, 415),
    timestamp="2026-09-07T22:30:25",
    object_type="person",
    detection_confidence=0.94,
)
```

### Threat Fusion Engine
```python
from apps.inference.threat.threat_engine import ThreatFusionEngine

threat_engine = ThreatFusionEngine(rules_config="configs/threat_rules.yaml")
event = threat_engine.evaluate_context(
    context=context,
    has_cross_camera=True,
    cross_camera_confidence=0.82,
)
```

### Cross-Camera Associator
```python
from apps.inference.reid.association import CrossCameraAssociator

associator = CrossCameraAssociator(zones_config_path="configs/zones.yaml")
result = associator.associate(source_observation, candidate_observation)
```

### Best-Evidence Ranker
```python
from apps.inference.evidence.evidence_ranker import BestEvidenceRanker

ranker = BestEvidenceRanker()
evidence_result = ranker.rank_evidence(multi_camera_evidence_candidates)
```

### Core AI Orchestrator
```python
from apps.inference.pipeline.orchestrator import CoreAIOrchestrator

orchestrator = CoreAIOrchestrator()
event = orchestrator.process_track(
    track=track_object,
    candidate_observations=candidate_tracks,
    multi_camera_evidence=evidence_candidates,
)
```

---

# IBVAP Backend REST & WebSocket API Documentation

## Overview
The **Intelligent Border Video Analytics Platform (IBVAP)** backend provides RESTful APIs and real-time WebSocket streaming for mission-critical border surveillance and threat intelligence operations.

All REST endpoints are rooted under `/api/v1`. WebSocket streams are served at `/ws/events`.

---

## Authentication
All state-modifying write endpoints (`POST`, `PATCH`, `DELETE`) require the `X-IBVAP-Key` HTTP header containing the shared edge API key.

```http
X-IBVAP-Key: ibvap-secure-api-key-edge-node-01
```

---

## Canonical Event Contract (FROZEN)

External CV and threat scoring engines deliver events to `POST /api/v1/events` using this immutable JSON schema:

```json
{
  "event_id": "EVT-1024",
  "camera_id": "CAM-04",
  "track_id": "P104",
  "timestamp": "2026-09-07T18:30:00Z",
  "object_type": "person",
  "bbox": [320, 180, 510, 620],
  "confidence": 0.94,
  "zone": "restricted",
  "night": true,
  "direction": "toward_fence",
  "dwell_seconds": 31,
  "ttf_seconds": 22,
  "ttf_status": null,
  "threat_score": 87,
  "severity": "CRITICAL",
  "reasons": [
    "restricted_zone",
    "night_movement",
    "toward_fence",
    "loitering"
  ],
  "association_confidence": 0.92,
  "related_event_ids": []
}
```

### Field Constraints
| Field | Type | Validation / Rules |
|---|---|---|
| `event_id` | `string` | Format `EVT-####` (unique primary key) |
| `camera_id` | `string` | Format `CAM-xx` |
| `track_id` | `string` | Target track e.g. `P104`, `V204` |
| `timestamp` | `string` | Timezone-aware ISO-8601 UTC string |
| `object_type` | `string` | Object classification (e.g. `person`, `vehicle`) |
| `bbox` | `array[int]` | `[x1, y1, x2, y2]` where `x1 < x2` and `y1 < y2` |
| `confidence` | `float` | `0.0 <= confidence <= 1.0` |
| `zone` | `string` | Sector zone (e.g. `restricted`, `buffer`, `perimeter`) |
| `night` | `boolean` | `true` if night-time conditions apply |
| `direction` | `string` | `toward_fence`, `away_from_fence`, `parallel`, `stationary`, `unknown` |
| `dwell_seconds`| `int` | Integer `>= 0` |
| `ttf_seconds` | `int/null` | Time-to-fence in seconds. Never convert `null` to `0`. |
| `ttf_status` | `string/null`| `not_available`, `speed_zero`, `insufficient_history`, `moving_away` |
| `threat_score`| `int` | Range `0 <= threat_score <= 100` |
| `severity` | `string` | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `reasons` | `array[str]` | Non-empty array of snake_case machine-readable reasons |
| `reasons_human`| `array[str]`| Server-computed human readable translation strings |

---

## REST Endpoints Reference

### 1. Ingest Threat Event
- **Endpoint**: `POST /api/v1/events`
- **Auth**: `X-IBVAP-Key` required
- **Status Codes**:
  - `201 Created`: Successfully persisted to PostgreSQL and broadcasted.
  - `200 OK`: Duplicate event detected and suppressed (idempotent).
  - `202 Accepted`: Database offline; safely enqueued in Durable Outbox (Zero Event Loss).
  - `422 Unprocessable Entity`: Schema validation failure.

#### Example cURL
```bash
curl -X POST http://localhost:8000/api/v1/events \
  -H "Content-Type: application/json" \
  -H "X-IBVAP-Key: ibvap-secure-api-key-edge-node-01" \
  -d '{
    "event_id": "EVT-1024",
    "camera_id": "CAM-04",
    "track_id": "P104",
    "timestamp": "2026-09-07T18:30:00Z",
    "object_type": "person",
    "bbox": [320, 180, 510, 620],
    "confidence": 0.94,
    "zone": "restricted",
    "night": true,
    "direction": "toward_fence",
    "dwell_seconds": 31,
    "ttf_seconds": 22,
    "ttf_status": null,
    "threat_score": 87,
    "severity": "CRITICAL",
    "reasons": ["restricted_zone", "night_movement", "toward_fence", "loitering"]
  }'
```

---

### 2. Query Events
- **Endpoint**: `GET /api/v1/events`
- **Query Params**:
  - `severity`: Exact severity filter (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`)
  - `severity_min`: Minimum severity threshold
  - `camera_id`: Camera filter (`CAM-04`)
  - `threat_score_min`: Minimum threat score (`80`)
  - `reason`: Snake_case reason tag (`restricted_zone`)
  - `from` / `to`: ISO timestamps
  - `limit`: Default 50 (max 500)
  - `offset`: Default 0
- **Response Headers**: `X-Total-Count`

---

### 3. Acknowledge Incident
- **Endpoint**: `POST /api/v1/events/{event_id}/acknowledge`
- **Auth**: `X-IBVAP-Key` required
- **Body**:
```json
{
  "operator": "operator-01",
  "note": "Verified by operator",
  "disposition": "true_positive"
}
```

---

### 4. Upload Evidence Artifact
- **Endpoint**: `POST /api/v1/evidence`
- **Auth**: `X-IBVAP-Key` required
- **Content-Type**: `multipart/form-data`
- **Form Fields**: `event_id`, `camera_id`, `quality_breakdown`, `image` (binary), `clip` (binary)

---

### 5. Stream Evidence File
- **Endpoint**: `GET /api/v1/evidence/{evidence_id}/file`
- **Headers**: Supports standard `Range: bytes=start-end` for partial content streaming (HTTP 206).

---

## WebSocket Protocol (`/ws/events`)

### Frame Format
```json
{
  "type": "event.created",
  "ts": "2026-09-07T18:30:00Z",
  "seq": 1042,
  "data": { ... }
}
```

### Client Actions
- **Subscribe / Filter**:
```json
{
  "type": "subscribe",
  "min_severity": "HIGH",
  "camera_ids": ["CAM-01", "CAM-04"]
}
```
- **Resume / Replay**:
```json
{
  "type": "resume",
  "after_seq": 1000
}
```
- **Heartbeat Ping**:
```json
{ "type": "ping" }
```
