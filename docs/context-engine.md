# Context Engine Specification

## Purpose
The Context Engine transforms raw bounding box tracks into rich spatial, temporal, and kinematic intelligence. It provides the foundation for explainable multi-signal threat evaluation without hardcoded camera parameters.

## Architecture & Flow
```
Track Observation (track_id, camera_id, bbox, timestamp)
   ↓
Ground-Contact Reference Point (Bottom-Center calculation)
   ↓
Zone Evaluation (Ray-casting Point-in-Polygon)
   ↓
Fence Proximity (Point-to-Line Segment Euclidean Distance)
   ↓
Movement & Dwell Analysis (Trajectory History, Speed, Loitering Radius)
   ↓
Operational Night Time Filter (Midnight Crossover Support)
   ↓
Estimated Time-to-Fence (TTF) Calculation
   ↓
ContextAnalysisResult Schema
```

## Ground-Contact Reference Point
- **Choice**: Bottom-center of the 2D bounding box `((x1 + x2)/2, y2)`.
- **Rationale**: In border surveillance cameras angled downwards, the bottom-center approximates the ground-contact point (feet of person, tires of vehicle), providing true planar proximity compared to centroid or top-left corners.

## Key Sub-Modules
1. **`geometry.py`**: Point-in-polygon ray-casting, shortest distance to line segment, vector projection, and segment intersection.
2. **`zone_manager.py`**: Dynamic loader and query manager for `configs/zones.yaml`.
3. **`movement.py`**: Trajectory sliding window (`TrackHistoryManager`), speed estimation in px/s, and loitering detector (radius and dwell threshold).
4. **`night.py`**: Operational hours checker with midnight crossover (e.g., 19:00 to 06:00).
5. **`time_to_fence.py`**: Predictive approach time computation.

## Limitations
- Operates on 2D pixel coordinates by default.
- Homography / camera calibration parameters are required to map pixel measurements to metric meters.
