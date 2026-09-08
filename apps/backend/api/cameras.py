"""Camera management and health APIs."""
import os
import yaml
from typing import List, Dict
from fastapi import APIRouter

router = APIRouter()
CONFIG_PATH = "configs/cameras.yaml"


def _read_cameras_config() -> List[Dict]:
    if not os.path.exists(CONFIG_PATH):
        return []
    with open(CONFIG_PATH, "r") as f:
        data = yaml.safe_load(f) or {}
    return data.get("cameras", []) or []


@router.get("", response_model=List[Dict])
async def list_cameras():
    """List all registered cameras from real config."""
    return _read_cameras_config()


@router.get("/{camera_id}/health")
async def get_camera_health(camera_id: str):
    """Retrieve operational telemetry for a specific camera."""
    cameras = _read_cameras_config()
    cam = next((c for c in cameras if c.get("camera_id") == camera_id), None)
    if not cam:
        return {"camera_id": camera_id, "status": "not_configured"}

    return {
        "camera_id": camera_id,
        "name": cam.get("name"),
        "status": "online" if cam.get("enabled", True) else "disabled",
        "fps": cam.get("fps", 0),
        "source": cam.get("source"),
    }
