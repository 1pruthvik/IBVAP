# IBVAP API Contract

## 1. REST Endpoints

### Camera APIs
- `GET /api/v1/cameras` — List all registered cameras.
- `GET /api/v1/cameras/{camera_id}/health` — Get health, fps, blur score, and latency.

### Event APIs
- `GET /api/v1/events` — Query threat events (filters: `severity`, `camera_id`, `threat_score`).
- `POST /api/v1/events` — Ingest threat event from inference engine.

## 2. Real-Time WebSocket
- `WS /ws/events` — Real-time bidirectional stream pushing new threat alerts and evidence notifications to dashboard clients.
