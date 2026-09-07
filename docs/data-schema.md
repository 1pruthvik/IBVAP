# Data Schemas & Integration Contracts

## 1. ThreatEvent Schema (Shared Integration Contract)
```json
{
  "event_id": "EVT-BD732F9A",
  "camera_id": "CAM-01",
  "track_id": "P104",
  "timestamp": "2026-09-07T22:30:25",
  "object_type": "person",
  "bbox": [200, 315, 300, 415],
  "confidence": 0.94,
  "tracking_confidence": 1.0,
  "zone": "Buffer Zone Alpha",
  "night": true,
  "direction": "toward_fence",
  "dwell_seconds": 25.0,
  "near_fence": true,
  "distance_to_fence": 35.0,
  "ttf_seconds": 24.1,
  "ttf_status": "estimate_available",
  "cross_camera_confidence": 0.82,
  "threat_score": 100,
  "severity": "CRITICAL",
  "reasons": [
    "restricted_zone",
    "night_movement",
    "toward_fence",
    "loitering",
    "cross_camera_confirmation",
    "near_virtual_fence"
  ],
  "human_reasons": [
    "Restricted-zone entry",
    "Night movement",
    "Movement toward virtual fence",
    "Loitering detected",
    "Cross-camera supporting evidence",
    "Near virtual fence"
  ],
  "status": "ACTIVE",
  "best_evidence_camera": "CAM-04",
  "metadata": {
    "best_evidence_explanation": "Selected CAM-04 based on higher object visibility, better image sharpness, higher detection confidence, unobstructed frame view",
    "best_evidence_score": 0.98
  }
}
```

## 2. ContextAnalysisResult Schema
```python
class ContextAnalysisResult(BaseModel):
    camera_id: str
    track_id: str
    timestamp: str
    timestamp_epoch: float
    bbox: Tuple[int, int, int, int]
    foot_point: Tuple[float, float]
    object_type: str = "person"
    zone_name: Optional[str] = None
    in_restricted_zone: bool = False
    zone_severity_multiplier: float = 1.0
    is_night: bool = False
    movement_state: MovementState
    direction: DirectionState
    speed_pixels_per_sec: float
    is_loitering: bool
    dwell_seconds: float
    near_fence: bool
    distance_to_fence: Optional[float]
    closest_fence_name: Optional[str]
    ttf_seconds: Optional[float]
    ttf_status: TTFStatus
    detection_confidence: float
    tracking_confidence: float
```
