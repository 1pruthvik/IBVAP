# IBVAP Backend Architecture Document

## 1. System Overview
The **Intelligent Border Video Analytics Platform (IBVAP)** is a high-availability, offline-first surveillance intelligence platform designed for edge deployment at remote border corridors and checkpoint nodes.

```text
                    ┌─────────────────────┐
                    │ External AI Engine  │
                    └──────────┬──────────┘
                               │
                         POST /events
                               │
                               ▼
                    ┌─────────────────────┐
                    │      FastAPI        │
                    │   Validation/Auth   │
                    └──────────┬──────────┘
                               │
                    ┌──────────▼──────────┐
                    │   Event Service     │
                    │ Dedup / Persistence │
                    └───────┬───────┬─────┘
                            │       │
                ┌───────────┘       └───────────┐
                ▼                               ▼
       ┌─────────────────┐              ┌──────────────┐
       │   PostgreSQL    │              │    Redis     │
       │    PostGIS      │              │ Cache/PubSub │
       └────────┬────────┘              └──────┬───────┘
                │                             │
                │                             ▼
                │                    ┌─────────────────┐
                │                    │ WebSocket Layer │
                │                    └────────┬────────┘
                │                             │
                │                             ▼
                │                         Dashboard
                │
                ▼
       ┌──────────────────┐
       │ Evidence Service │
       └────────┬─────────┘
                │
          ┌─────┴──────┐
          ▼            ▼
       ┌───────┐   ┌──────────────┐
       │ MinIO │   │ Local Disk   │
       └───────┘   │  Fallback    │
                   └──────────────┘
```

---

## 2. Core Architectural Pillars

### 1. Offline-First Autonomous Operation
- Zero reliance on external cloud services, third-party authentication, or public internet networks.
- Local PostgreSQL 15 + PostGIS and Redis 7 operate self-contained at each edge outpost.

### 2. Zero Event Loss Guarantee (Durable Outbox)
- If PostgreSQL encounters transient connectivity loss or heavy disk I/O lockup, the ingestion pipeline automatically routes incoming threat events to an append-only JSONL outbox on disk (`data/outbox/events_outbox.jsonl`) and returns `202 Accepted`.
- An asynchronous background drain worker continuously flushes pending outbox records into the database upon recovery, ensuring zero event loss.

### 3. Real-Time Streaming & Low-Latency Fan-out
- Redis Pub/Sub combined with an in-process WebSocket connection manager provides instantaneous threat notification delivery to active dashboard operator consoles with `< 250ms` latency.
- WebSocket feeds support client-side filtering by minimum severity level and camera ID, automated sequence numbering, ping/pong heartbeats, backpressure buffer protection, and event replay recovery.

### 4. Deterministic Evidence Quality Scoring & Atomic Best-Selection
- Quality scores ($0.0 - 1.0$) are computed deterministically based on weights specified in `configs/system.yaml` (`size`, `sharpness`, `occlusion`, `visibility`, `face_visible`, `plate_visible`, `angle`).
- Upon each artifact upload, the database executes an atomic transaction setting `is_best_evidence=true` strictly for the highest quality item, enforced by partial unique constraints.

### 5. Multi-tiered Storage with Transparent Local Fallback
- Primary storage: S3-compatible MinIO object storage.
- Fallback storage: Local filesystem storage backend. If MinIO is unreachable, binary artifacts are saved to local disk with full SHA256 cryptographic verification and streaming range support.
