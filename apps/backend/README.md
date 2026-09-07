# IBVAP — Intelligent Border Video Analytics Platform Backend

**Owner / Author**: Nivish  
**Version**: 1.0.0  
**Status**: Production-Ready, Offline-First Edge Platform

---

## 1. Overview
The **IBVAP Backend** provides high-performance, asynchronous REST APIs, real-time WebSocket broadcasting, deterministic evidence management, resilient durable outbox queuing, and spatial telemetry for border surveillance operations.

Built to run entirely offline on edge hardware without reliance on external cloud APIs or public internet connectivity, IBVAP ingests detections from external computer vision pipelines, calculates threat lifecycle state, manages cross-camera tracks, selects optimal best-evidence captures, and delivers alerts to tactical monitoring consoles with sub-250ms latency.

---

## 2. Architecture & Data Flow

```text
External Threat Engine
        │
        │ POST /api/v1/events
        ▼
FastAPI (Validation & Auth)
        │
        ▼
Event Deduplication (Idempotent by event_id)
        │
        ▼
PostgreSQL / PostGIS ◄────────► Durable Outbox (Zero Loss Fallback)
        │
        ├──────────────► Redis Hot Cache & Health
        │
        ├──────────────► Redis Pub/Sub
        │                         │
        │                         ▼
        │                  WebSocket Broadcaster (/ws/events)
        │                         │
        │                         ▼
        │                  Dashboard Operator Consoles
        │
        ▼
Evidence Management Engine
        │
        ├────► MinIO Object Storage
        │
        └────► Local Filesystem Fallback (SHA256 Verified, Range Streamed)
```

---

## 3. Technology Stack & Prerequisites

- **Language & Runtime**: Python 3.11 / 3.12
- **Web Framework**: FastAPI 0.115+ & Uvicorn (Single worker for WebSocket state coherence)
- **Database**: PostgreSQL 15 + PostGIS (SQLAlchemy 2.x async ORM + asyncpg + Alembic)
- **Cache & Pub/Sub**: Redis 7 (`redis.asyncio`)
- **Storage**: MinIO S3-compatible object storage with transparent local disk fallback
- **Logging**: `structlog` JSON formatted telemetry
- **Metrics**: Prometheus exporter format (`/api/v1/metrics`)
- **Testing**: `pytest`, `pytest-asyncio`, `httpx`

---

## 4. Environment Configuration

Copy the example environment configuration:
```bash
cp .env.example .env
```

Key configuration variables in `.env`:
| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://ibvap_user:ibvap_secure_password@localhost:5432/ibvap_db` | Async PostgreSQL URL |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis caching & Pub/Sub URL |
| `STORAGE_BACKEND` | `local` (or `minio`) | Evidence backend selection |
| `LOCAL_STORAGE_PATH`| `data/evidence` | Evidence disk directory |
| `API_KEY` | `ibvap-secure-api-key-edge-node-01` | Edge authentication key |
| `WS_HEARTBEAT_SECONDS`| `15` | WebSocket ping interval |
| `OUTBOX_DIR` | `data/outbox` | Durable outbox location |

---

## 5. Docker & Containerized Deployment

To start all microservices (FastAPI, PostGIS, Redis, MinIO) in Docker:
```bash
docker-compose up -d
```

Verify service health:
```bash
docker-compose ps
```

---

## 6. Local Setup & Execution

### 1. Install Dependencies
```bash
pip install -r requirements.txt
pip install minio boto3 geoalchemy2 structlog
```

### 2. Run Database Migrations
```bash
alembic upgrade head
```

### 3. Seed Demo Data (6 Cameras, Tracks, Canonical Events, Evidence)
```bash
python scripts/seed_demo_data.py
```

### 4. Start Backend Server
```bash
uvicorn apps.backend.main:app --host 0.0.0.0 --port 8000 --workers 1
```

Interactive OpenAPI Documentation will be available at:
`http://localhost:8000/docs`

---

## 7. Core Feature Highlights

### Canonical Event Contract (FROZEN)
Every threat event follows the immutable contract:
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
  "reasons": ["restricted_zone", "night_movement", "toward_fence", "loitering"]
}
```

### Zero Event Loss via Durable Outbox
When PostgreSQL experiences an outage:
1. `POST /api/v1/events` safely persists incoming payloads to `data/outbox/events_outbox.jsonl`.
2. Returns `202 Accepted` immediately and broadcasts to active edge WebSocket clients.
3. Background outbox worker drains and recovers all records to PostgreSQL as soon as the database comes back online.

### Deterministic Evidence Scoring
Evidence artifacts compute quality scores according to weights in `configs/system.yaml` (`size`, `sharpness`, `occlusion`, `visibility`, `face_visible`, `plate_visible`, `angle`). Database constraints guarantee exactly one `is_best_evidence=true` per event.

### Real-Time WebSocket Streaming (`/ws/events`)
- Multi-client subscription filtering (`min_severity`, `camera_ids`).
- Bounded client backpressure queues (drops lowest-severity first if congested).
- Historical event replay (`{"type": "resume", "after_seq": 1000}`).
- Automated ping/pong heartbeats.

---

## 8. Threat Engine Simulation Script
To test live ingestion and alerting from external engines:
```bash
python scripts/simulate_threat_engine.py
```

---

## 9. Running Tests & Benchmarks
```bash
# Run complete test suite
pytest -v -s

# Run test coverage
pytest --cov=apps/backend --cov-report=term-missing
```

---

## 10. Troubleshooting
- **Database connection error**: Verify PostgreSQL container is running or check `DATABASE_URL`. The backend will automatically use SQLite async fallback if configured for testing.
- **Redis unavailable**: The platform seamlessly switches to in-process memory caching and broadcast fanout without crashing.
- **MinIO unavailable**: The platform automatically saves snapshots and video clips to `data/evidence` on local disk.
