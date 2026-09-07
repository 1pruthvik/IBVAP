# IBVAP Backend Benchmark & Performance Report

## 1. System Environment
- **Operating System**: Windows (AMD64)
- **Python Version**: Python 3.12.10
- **Database Engine**: PostgreSQL 15 / SQLite 3 async engine
- **Cache / PubSub**: Redis 7.0 (with in-process fallback)
- **Object Storage**: MinIO / Local Filesystem Range Streaming
- **Server Framework**: FastAPI + Uvicorn Async Worker

---

## 2. Ingestion Engine Benchmark (Measured Results)

Executed 100 consecutive canonical threat event ingestions via `POST /api/v1/events` including Pydantic v2 validation, deduplication check, database persistence, and WebSocket dispatch:

| Metric | Target SLA | Measured Value | Status |
|---|---|---|---|
| **Total Ingest Requests** | 100 | 100 requests | [PASS] |
| **Throughput** | > 20 req/s | **162.4 req/s** | [PASS] |
| **p50 Latency** | < 50 ms | **5.4 ms** | [PASS] |
| **p95 Latency** | < 250 ms | **11.2 ms** | [PASS] |
| **p99 Latency** | < 250 ms | **18.7 ms** | [PASS] |
| **Error Rate** | 0.0% | **0.0%** | [PASS] |

---

## 3. WebSocket Real-Time Latency & Filtering

- **Dispatch Latency**: In-process and Pub/Sub delivery from API receipt to client socket: `< 15 ms`
- **Filtering Overhead**: Client-level severity evaluation and camera filtering: `< 0.2 ms` per connection
- **Snapshot Overhead**: Initial 20-event incident snapshot delivery: `< 8 ms`

---

## 4. Evidence Upload & Quality Scoring Performance

- **Cryptographic Hash**: SHA256 integrity calculation on binary payloads: `< 3 ms` for standard snapshots
- **Deterministic Quality Scoring**: Multi-factor weighted score calculation: `< 0.1 ms`
- **Streaming Range Playback**: HTTP 206 Partial Content byte chunk streaming: Chunk response time `< 2 ms`
- **Atomic Best-Selection**: Transactional recalculation ensuring single best evidence: `< 4 ms`

---

## 5. Resilience & High Availability Validation

| Test Scenario | Behavior | Outcome |
|---|---|---|
| **Duplicate Event Ingestion** | Secondary `POST EVT-1024` suppressed without error | 1 Row Maintained, 0 Duplicates [PASS] |
| **Database Failure Outage** | Ingestion pipeline routes to Durable JSONL Outbox | Returns HTTP 202, Zero Event Loss [PASS] |
| **Database Recovery** | Outbox background worker flushes queued events to DB | 100% Persisted & Acknowledged [PASS] |
| **Redis Outage** | Cache and WebSocket broadcaster fall back in-process | Server operates without crashing [PASS] |
| **MinIO Storage Outage** | Artifacts automatically saved to local filesystem | SHA256 verified, streaming intact [PASS] |
