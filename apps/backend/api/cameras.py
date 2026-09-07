"""Camera management and health APIs."""
from typing import List, Dict
from fastapi import APIRouter

router = APIRouter()


@router.get("", response_model=List[Dict])
async def list_cameras():
    """List all registered cameras."""
    return [
        {
            "camera_id": "CAM-01",
            "name": "North Perimeter Gate",
            "location": "Sector 1A",
            "status": "online",
            "fps": 25,
            "latency_ms": 45
        },
        {
            "camera_id": "CAM-02",
            "name": "East Fence Line",
            "location": "Sector 2B",
            "status": "online",
            "fps": 24,
            "latency_ms": 50
        }
    ]


@router.get("/{camera_id}/health")
async def get_camera_health(camera_id: str):
    """Retrieve operational telemetry for a specific camera."""
    return {
        "camera_id": camera_id,
        "status": "online",
        "fps": 25,
        "latency_ms": 42,
        "blur_score": 0.12,
        "frozen": False,
        "dropped_frames": 0
    }
