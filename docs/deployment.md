# Edge Deployment Guide

## Deployment Topologies
1. **Air-gapped Edge Node**: Local workstation with NVIDIA GPU running inference, local backend, and dashboard.
2. **Distributed Edge**: Low-power Jetson/NUC ingest nodes feeding an on-premise command post server.

## Running Locally
```bash
docker-compose up -d
uvicorn apps.backend.main:app --host 0.0.0.0 --port 8000
```
