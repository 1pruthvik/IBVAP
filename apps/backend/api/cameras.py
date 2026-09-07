"""Camera management and health APIs."""
from typing import List, Dict
from fastapi import APIRouter

router = APIRouter()

REGISTERED_CAMERAS: List[Dict] = [
    {"camera_id": "CAM-01", "name": "Sector 1A Gate", "location": "Sector 1A", "status": "online", "fps": 25, "latency_ms": 38, "threat_score": 25, "threat_severity": "LOW"},
    {"camera_id": "CAM-02", "name": "East Fence Line Alpha", "location": "Sector 1B", "status": "online", "fps": 24, "latency_ms": 45, "threat_score": 87, "threat_severity": "HIGH"},
    {"camera_id": "CAM-03", "name": "Main Checkpoint", "location": "Sector 1C", "status": "online", "fps": 25, "latency_ms": 32, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-04", "name": "Border Sector 04", "location": "Sector 2A", "status": "online", "fps": 25, "latency_ms": 41, "threat_score": 87, "threat_severity": "HIGH"},
    {"camera_id": "CAM-05", "name": "Ridge Overwatch West", "location": "Sector 2B", "status": "online", "fps": 25, "latency_ms": 36, "threat_score": 15, "threat_severity": "LOW"},
    {"camera_id": "CAM-06", "name": "Perimeter Sensor Tower 2", "location": "Sector 2C", "status": "online", "fps": 25, "latency_ms": 39, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-07", "name": "Riverbed Approach Alpha", "location": "Sector 3A", "status": "online", "fps": 25, "latency_ms": 44, "threat_score": 20, "threat_severity": "LOW"},
    {"camera_id": "CAM-08", "name": "Buffer Zone East", "location": "Sector 3B", "status": "online", "fps": 24, "latency_ms": 40, "threat_score": 15, "threat_severity": "LOW"},
    {"camera_id": "CAM-09", "name": "Culvert Sensor Post", "location": "Sector 3C", "status": "online", "fps": 25, "latency_ms": 35, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-10", "name": "Sector 4 Outpost North", "location": "Sector 4A", "status": "online", "fps": 25, "latency_ms": 42, "threat_score": 15, "threat_severity": "LOW"},
    {"camera_id": "CAM-11", "name": "Sector 4 East Fence", "location": "Sector 4B", "status": "online", "fps": 25, "latency_ms": 37, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-12", "name": "South Observation Mast", "location": "Sector 4C", "status": "online", "fps": 25, "latency_ms": 38, "threat_score": 15, "threat_severity": "LOW"},
    {"camera_id": "CAM-13", "name": "Valley Pass Alpha", "location": "Sector 5A", "status": "online", "fps": 25, "latency_ms": 43, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-14", "name": "Valley Pass Bravo", "location": "Sector 5B", "status": "online", "fps": 25, "latency_ms": 41, "threat_score": 15, "threat_severity": "LOW"},
    {"camera_id": "CAM-15", "name": "Border Pillar 104", "location": "Sector 5C", "status": "online", "fps": 24, "latency_ms": 46, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-16", "name": "Forward Sensor Node 16", "location": "Sector 6A", "status": "online", "fps": 25, "latency_ms": 39, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-17", "name": "Forward Sensor Node 17", "location": "Sector 6B", "status": "online", "fps": 25, "latency_ms": 38, "threat_score": 15, "threat_severity": "LOW"},
    {"camera_id": "CAM-18", "name": "Secondary Gate Alpha", "location": "Sector 6C", "status": "online", "fps": 25, "latency_ms": 34, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-19", "name": "Patrol Track West", "location": "Sector 7A", "status": "online", "fps": 25, "latency_ms": 40, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-20", "name": "Patrol Track East", "location": "Sector 7B", "status": "online", "fps": 25, "latency_ms": 42, "threat_score": 15, "threat_severity": "LOW"},
    {"camera_id": "CAM-21", "name": "Perimeter Floodlight Mast", "location": "Sector 7C", "status": "online", "fps": 25, "latency_ms": 36, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-22", "name": "Command Station South", "location": "Sector 8A", "status": "online", "fps": 25, "latency_ms": 33, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-23", "name": "Command Station North", "location": "Sector 8B", "status": "online", "fps": 25, "latency_ms": 35, "threat_score": 10, "threat_severity": "LOW"},
    {"camera_id": "CAM-24", "name": "Rear Gate Access", "location": "Sector 8C", "status": "online", "fps": 25, "latency_ms": 37, "threat_score": 10, "threat_severity": "LOW"},
]


@router.get("", response_model=List[Dict])
async def list_cameras():
    """List all 24 registered perimeter border cameras."""
    return REGISTERED_CAMERAS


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
