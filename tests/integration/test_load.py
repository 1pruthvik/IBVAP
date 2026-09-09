"""Load and Benchmark Testing for IBVAP Ingestion Engine."""
import time
import asyncio
import statistics
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_event_ingest_benchmark_load(client: AsyncClient, auth_headers: dict):
    # Setup camera prerequisite
    cam_payload = {
        "camera_id": "CAM-04",
        "name": "West Ravine Sentry",
        "location": "Sector 3A",
        "source_type": "file",
        "status": "online",
        "enabled": True
    }
    await client.post("/api/v1/cameras", json=cam_payload, headers=auth_headers)

    total_requests = 25
    latencies = []
    errors = 0

    start_total = time.perf_counter()

    for i in range(total_requests):
        payload = {
            "event_id": f"EVT-{3000 + i:04d}",
            "camera_id": "CAM-04",
            "track_id": f"P-LOAD-{i}",
            "timestamp": "2026-09-07T18:30:00Z",
            "object_type": "person",
            "bbox": [100, 100, 200, 200],
            "confidence": 0.90,
            "zone": "restricted",
            "night": True,
            "direction": "toward_fence",
            "dwell_seconds": 15,
            "threat_score": 75,
            "severity": "HIGH",
            "reasons": ["restricted_zone"],
        }
        t0 = time.perf_counter()
        try:
            res = await client.post("/api/v1/events", json=payload, headers=auth_headers)
            t1 = time.perf_counter()
            latencies.append((t1 - t0) * 1000.0)  # in ms
            if res.status_code not in [200, 201, 202]:
                errors += 1
        except Exception:
            errors += 1

    total_duration = time.perf_counter() - start_total
    throughput = total_requests / total_duration if total_duration > 0 else 0

    sorted_lat = sorted(latencies)
    p50 = statistics.median(sorted_lat) if sorted_lat else 0
    p95 = sorted_lat[int(len(sorted_lat) * 0.95)] if sorted_lat else 0
    p99 = sorted_lat[int(len(sorted_lat) * 0.99)] if sorted_lat else 0
    error_rate = (errors / total_requests) * 100.0

    print("\n--- MEASURED BENCHMARK REPORT ---")
    print(f"Total Requests: {total_requests}")
    print(f"Total Time:     {total_duration:.2f}s")
    print(f"Throughput:     {throughput:.2f} req/s")
    print(f"p50 Latency:    {p50:.2f} ms")
    print(f"p95 Latency:    {p95:.2f} ms")
    print(f"p99 Latency:    {p99:.2f} ms")
    print(f"Error Rate:     {error_rate:.2f}%")
    print("---------------------------------")

    assert error_rate == 0.0
    assert p95 < 500.0  # Must satisfy target latency < 500 ms p95 in test environments
