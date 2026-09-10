"""Threat Engine Simulator Script for IBVAP."""
import asyncio
import time
from datetime import datetime, timezone
import httpx
from apps.backend.core.config import settings

API_URL = "http://localhost:8000/api/v1/events"
HEADERS = {
    "Content-Type": "application/json",
    "X-IBVAP-Key": settings.API_KEY,
}


async def run_simulation():
    print(f"[*] Starting Threat Engine Simulator communicating with {API_URL}...")

    scenarios = [
        {
            "event_id": f"EVT-SIM-{int(time.time()) % 10000:04d}",
            "camera_id": "CAM-04",
            "track_id": "P104",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "object_type": "person",
            "bbox": [320, 180, 510, 620],
            "confidence": 0.95,
            "zone": "restricted",
            "night": True,
            "direction": "toward_fence",
            "dwell_seconds": 35,
            "ttf_seconds": 18,
            "ttf_status": None,
            "threat_score": 92,
            "severity": "CRITICAL",
            "reasons": [
                "restricted_zone",
                "night_movement",
                "toward_fence",
                "loitering",
                "cross_camera"
            ],
            "association_confidence": 0.94,
            "related_event_ids": []
        },
        {
            "event_id": f"EVT-SIM-{(int(time.time()) + 1) % 10000:04d}",
            "camera_id": "CAM-01",
            "track_id": "P105",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "object_type": "person",
            "bbox": [200, 150, 350, 480],
            "confidence": 0.89,
            "zone": "perimeter",
            "night": False,
            "direction": "parallel",
            "dwell_seconds": 15,
            "ttf_seconds": 40,
            "ttf_status": None,
            "threat_score": 68,
            "severity": "HIGH",
            "reasons": [
                "perimeter_approach",
                "loitering"
            ],
            "association_confidence": 0.80,
            "related_event_ids": []
        }
    ]

    async with httpx.AsyncClient(timeout=10.0) as client:
        for idx, payload in enumerate(scenarios, 1):
            print(f"[*] Dispatching Scenario {idx}: {payload['event_id']} ({payload['severity']} - {payload['reasons']})...")
            try:
                response = await client.post(API_URL, json=payload, headers=HEADERS)
                print(f"[+] Response HTTP {response.status_code}: {response.json()}")
            except Exception as e:
                print(f"[-] Request failed: {e}")
            await asyncio.sleep(1.0)

    print("[*] Threat Engine Simulation Completed.")


if __name__ == "__main__":
    asyncio.run(run_simulation())
