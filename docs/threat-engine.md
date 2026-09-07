# IBVAP Threat Engine & Explainable AI

## 1. Innovation Positioning
IBVAP does not claim to invent underlying commodity detectors (YOLO, ByteTrack). Our core system-level innovation is **Explainable Multi-Signal Threat Fusion**.

The system prevents alert fatigue by synthesizing contextual evidence rather than raising alarms on raw object detections.

```
Person / Vehicle Detection
        +
Restricted Zone Presence
        +
Night-time Operation
        +
Movement Toward Fence
        +
Loitering / Dwell (>20s)
        +
Virtual Fence Proximity
        +
Cross-Camera Corroboration
        ↓
Threat Fusion Scorer
        ↓
Threat Score (0–100) & Severity (LOW, MEDIUM, HIGH, CRITICAL)
        ↓
Human-Readable Explanations
```

## 2. Signal Weighting & Scoring Model
All weights are dynamically loaded from `configs/threat_rules.yaml`.

| Signal Key | Default Weight | Explainable Label |
|---|---|---|
| `base_detection` | 10 (Person) / 10 (Vehicle) | Object presence detected |
| `restricted_zone` | +25 | Restricted-zone entry |
| `night_movement` | +15 | Night movement |
| `toward_fence` | +20 | Movement toward virtual fence |
| `loitering` | +15 | Loitering detected |
| `cross_camera_confirmation` | +15 | Cross-camera supporting evidence |
| `near_virtual_fence` | +15 | Near virtual fence |

## 3. Severity Thresholds
- **0–25**: `LOW` (Normal activity / non-critical movement)
- **26–50**: `MEDIUM` (Buffer zone entry, low priority notification)
- **51–70**: `HIGH` (Multiple risk factors, operator warning)
- **71–100**: `CRITICAL` (Imminent perimeter breach, emergency alarm)

## 4. Confidence Handling
Detection confidence is treated as an evidence-quality signal rather than an arbitrary multiplier that destroys legitimate high-risk events. The threat score reflects situational context, while uncertainty metrics are communicated separately.

## 5. Event Lifecycle & Debouncing
- **Debouncing**: `alert_cooldown_seconds` (default 10s) prevents repetitive alarms on ongoing tracks.
- **Escalation**: As an entity moves closer to the fence, threat state naturally escalates from `LOW -> MEDIUM -> HIGH -> CRITICAL`.
- **De-escalation & Resolution**: Threat score decreases as targets withdraw; tracks are marked `RESOLVED` upon scene exit.
