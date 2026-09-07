# IBVAP Data Schemas

## Detection Schema
```json
{
  "class_name": "person",
  "confidence": 0.94,
  "bbox": [320, 180, 510, 620]
}
```

## Track Schema
```json
{
  "track_id": "P104",
  "object_type": "person",
  "bbox": [320, 180, 510, 620],
  "confidence": 0.94,
  "camera_id": "CAM-04",
  "timestamp": "2026-09-07T18:30:00Z"
}
```

## Threat Event Schema
```json
{
  "event_id": "EVT-1024",
  "camera_id": "CAM-04",
  "track_id": "P104",
  "timestamp": "2026-09-07T18:30:00Z",
  "object_type": "person",
  "bbox": [320, 180, 510, 620],
  "confidence": 0.94,
  "zone": "restricted",
  "night": true,
  "direction": "toward_fence",
  "dwell_seconds": 31,
  "ttf_seconds": 22,
  "threat_score": 87,
  "severity": "CRITICAL",
  "reasons": [
    "restricted_zone",
    "night_movement",
    "toward_fence",
    "loitering"
  ]
}
```
