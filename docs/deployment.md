# Edge Deployment Guide

## Deployment Topologies
1. **Air-gapped Edge Node**: Local workstation with NVIDIA GPU running inference, local backend, and dashboard.
2. **Distributed Edge**: Low-power Jetson/NUC ingest nodes feeding an on-premise command post server.

## Running Locally
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run backend API
uvicorn apps.backend.main:app --host 0.0.0.0 --port 8000
```
