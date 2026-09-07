# Data Schemas & Integration Contracts

## 1. ThreatEvent Schema (Shared Integration Contract)
```json
{
  "event_id": "EVT-BD732F9A",
  "camera_id": "CAM-01",
  "track_id": "P104",
  "timestamp": "2026-09-07T22:30:25",
  "object_type": "person",
  "bbox": [200, 315, 300, 415],
  "confidence": 0.94,
  "tracking_confidence": 1.0,
  "zone": "Buffer Zone Alpha",
  "night": true,
  "direction": "toward_fence",
  "dwell_seconds": 25.0,
  "near_fence": true,
  "distance_to_fence": 35.0,
  "ttf_seconds": 24.1,
  "ttf_status": "estimate_available",
  "cross_camera_confidence": 0.82,
  "threat_score": 100,
  "severity": "CRITICAL",
  "reasons": [
    "restricted_zone",
    "night_movement",
    "toward_fence",
    "loitering",
    "cross_camera_confirmation",
    "near_virtual_fence"
  ],
  "human_reasons": [
    "Restricted-zone entry",
    "Night movement",
    "Movement toward virtual fence",
    "Loitering detected",
    "Cross-camera supporting evidence",
    "Near virtual fence"
  ],
  "status": "ACTIVE",
  "best_evidence_camera": "CAM-04",
  "metadata": {
    "best_evidence_explanation": "Selected CAM-04 based on higher object visibility, better image sharpness, higher detection confidence, unobstructed frame view",
    "best_evidence_score": 0.98
  }
}
```

## 2. ContextAnalysisResult Schema
```python
class ContextAnalysisResult(BaseModel):
    camera_id: str
    track_id: str
    timestamp: str
    timestamp_epoch: float
    bbox: Tuple[int, int, int, int]
    foot_point: Tuple[float, float]
    object_type: str = "person"
    zone_name: Optional[str] = None
    in_restricted_zone: bool = False
    zone_severity_multiplier: float = 1.0
    is_night: bool = False
    movement_state: MovementState
    direction: DirectionState
    speed_pixels_per_sec: float
    is_loitering: bool
    dwell_seconds: float
    near_fence: bool
    distance_to_fence: Optional[float]
    closest_fence_name: Optional[str]
    ttf_seconds: Optional[float]
    ttf_status: TTFStatus
    detection_confidence: float
    tracking_confidence: float
```

---

# IBVAP Database Schema Documentation

## Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    cameras ||--o{ tracks : "monitors"
    cameras ||--o{ events : "generates"
    cameras ||--o{ evidence : "records"
    cameras ||--o{ camera_health : "telemetry"
    events ||--o{ evidence : "contains"

    cameras {
        string camera_id PK
        string name
        string location
        float latitude
        float longitude
        geometry geom
        string source_type
        string status
        boolean enabled
        timestamptz created_at
        timestamptz updated_at
    }

    tracks {
        uuid id PK
        string track_id
        string camera_id FK
        string object_type
        timestamptz first_seen
        timestamptz last_seen
        float confidence
        int frame_count
    }

    events {
        string event_id PK
        string camera_id FK
        string track_id
        timestamptz timestamp
        string event_type
        string object_type
        jsonb bbox
        float confidence
        string zone
        boolean night
        string direction
        int dwell_seconds
        int ttf_seconds
        string ttf_status
        int threat_score
        string severity
        jsonb reasons
        float association_confidence
        jsonb related_event_ids
        boolean acknowledged
        string acknowledged_by
        timestamptz acknowledged_at
        text operator_note
        timestamptz created_at
    }

    evidence {
        string evidence_id PK
        string event_id FK
        string camera_id FK
        string image_path
        string clip_path
        float quality_score
        jsonb quality_breakdown
        boolean is_best_evidence
        timestamptz timestamp
        bigint bytes_size
        string checksum_sha256
    }

    camera_health {
        uuid id PK
        string camera_id FK
        string status
        float fps
        float latency_ms
        string resolution
        float brightness
        float blur_score
        float contrast
        boolean frozen
        int dropped_frames
        string quality
        timestamptz recorded_at
    }
```

---

## Field Data Dictionary

### 1. `cameras` Table
- `camera_id` (VARCHAR(50), Primary Key): Unique camera identifier format `CAM-xx`.
- `name` (VARCHAR(100), NOT NULL): Human-readable sensor name.
- `location` (VARCHAR(100)): Sector or geographical placement name.
- `latitude` / `longitude` (FLOAT): Geographic coordinates.
- `geom` (GEOMETRY(POINT, 4326)): PostGIS spatial point geometry.
- `source_type` (VARCHAR(20)): Ingestion source: `rtsp`, `mp4`, `onvif`, `file`.
- `status` (VARCHAR(20)): Node status: `online`, `offline`, `degraded`, `unknown`.
- `enabled` (BOOLEAN): Operational toggle flag.
- `created_at` / `updated_at` (TIMESTAMPTZ): Audit timestamps.

### 2. `tracks` Table
- `id` (UUID / CHAR(36), Primary Key): Internal unique track record ID.
- `track_id` (VARCHAR(50), NOT NULL): Object track ID (e.g. `P104`, `V204`).
- `camera_id` (VARCHAR(50), FK -> cameras.camera_id): Origin camera.
- `object_type` (VARCHAR(50), NOT NULL): Classification (e.g. `person`, `vehicle`).
- `first_seen` / `last_seen` (TIMESTAMPTZ): Track duration window.
- `confidence` (FLOAT): Target confidence score `0.0 - 1.0`.
- `frame_count` (INTEGER): Number of aggregated frames.
- **Constraints**: Unique on `(track_id, camera_id, first_seen)`.

### 3. `events` Table
- `event_id` (VARCHAR(50), Primary Key): Canonical identifier format `EVT-####`.
- `camera_id` (VARCHAR(50), FK -> cameras.camera_id): Reporting camera.
- `track_id` (VARCHAR(50)): Associated target track ID.
- `timestamp` (TIMESTAMPTZ): Event occurrence timestamp (UTC).
- `event_type` (VARCHAR(50)): Event category (default `threat`).
- `object_type` (VARCHAR(50)): Detected entity type.
- `bbox` (JSONB): Target bounding box `[x1, y1, x2, y2]`.
- `confidence` (FLOAT): Detection confidence `0.0 - 1.0`.
- `zone` (VARCHAR(50)): Target zone (`restricted`, `perimeter`, `buffer`).
- `night` (BOOLEAN): Low-light / infrared condition flag.
- `direction` (VARCHAR(30)): Relative movement trajectory.
- `dwell_seconds` (INTEGER): Time spent in zone.
- `ttf_seconds` (INTEGER, Nullable): Time to fence in seconds.
- `ttf_status` (VARCHAR(50), Nullable): Reason if TTF is null.
- `threat_score` (INTEGER, CHECK 0..100): Calculated risk integer.
- `severity` (VARCHAR(20)): `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
- `reasons` (JSONB): Machine-readable array of snake_case threat factors.
- `association_confidence` (FLOAT, Nullable): Cross-camera correlation score.
- `related_event_ids` (JSONB): Correlated event identifier array.
- `acknowledged` (BOOLEAN): Operator triage status.
- `acknowledged_by` (VARCHAR(100)): Operator identity.
- `acknowledged_at` (TIMESTAMPTZ): Triage timestamp.
- `operator_note` (TEXT): Operator notes and disposition (`[true_positive]`, `[false_positive]`, `[unclear]`).

### 4. `evidence` Table
- `evidence_id` (VARCHAR(50), Primary Key): Unique evidence artifact ID `EVD-####`.
- `event_id` (VARCHAR(50), FK -> events.event_id ON DELETE CASCADE).
- `camera_id` (VARCHAR(50), FK -> cameras.camera_id).
- `image_path` / `clip_path` (VARCHAR(255)): Object storage or local path.
- `quality_score` (FLOAT): Deterministic quality score `0.0 - 1.0`.
- `quality_breakdown` (JSONB): Detailed component scores (`size`, `sharpness`, `occlusion`, `visibility`, `face_visible`, `plate_visible`, `angle`).
- `is_best_evidence` (BOOLEAN): Flag indicating if this is the single best capture.
- `bytes_size` (BIGINT): File byte length.
- `checksum_sha256` (VARCHAR(64)): Cryptographic SHA256 integrity hash.
- **Constraints**: Partial unique index enforcing maximum one `is_best_evidence=true` per `event_id`.

### 5. `camera_health` Table
- `id` (UUID / CHAR(36), Primary Key): Telemetry log ID.
- `camera_id` (VARCHAR(50), FK -> cameras.camera_id).
- `status` (VARCHAR(20)): `online`, `offline`, `degraded`, `unknown`.
- `fps` (FLOAT): Stream framerate.
- `latency_ms` (FLOAT): End-to-end stream latency in milliseconds.
- `resolution` (VARCHAR(50)): Image resolution (e.g. `1920x1080`).
- `brightness` / `contrast` (FLOAT): Normalized image metrics.
- `blur_score` (FLOAT): Laplacian variance sharpness score.
- `frozen` (BOOLEAN): Video freeze detection flag.
- `dropped_frames` (INTEGER): Dropped frame count.
- `quality` (VARCHAR(20)): Overall score: `good`, `fair`, `poor`.
- `recorded_at` (TIMESTAMPTZ): Time of health telemetry sample.
