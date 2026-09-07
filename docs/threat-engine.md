# IBVAP Threat Engine & Explainable AI

## Concept
IBVAP avoids false-positive flood by fusing multiple contextual signals rather than triggering alerts on raw object detection.

## Signals & Fusion Table
| Signal | Typical Weight | Meaning |
|---|---|---|
| Base Object Detection | 5 - 10 | Baseline detection of person or vehicle |
| Restricted Zone | +25 | Target present inside designated polygon |
| Night Movement | +15 | Spatial movement during low-light hours |
| Toward Fence Direction | +20 | Vector heading toward virtual boundary |
| Loitering / Dwell | +15 | Target stationary or wandering > 20s |
| Cross-Camera Corroboration | +15 | Matched across adjacent camera views |
| Near Virtual Fence | +15 | Target within critical proximity threshold |

## Severity Thresholds
- **0–39**: `LOW` (Tracked, no active alarm)
- **40–69**: `MEDIUM` (Flagged on dashboard)
- **70–84**: `HIGH` (Audio-visual warning, priority streaming)
- **85–100**: `CRITICAL` (Immediate emergency alert + clip lock)
