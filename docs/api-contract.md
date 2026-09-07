# API Contract & Module Interfaces

## 1. Module Interfacing Hierarchy

```
DETECTION (Sravani)
   ↓ DetectionResult(class_name, confidence, bbox)
TRACKING (ByteTrack / Tracker)
   ↓ TrackObject(track_id, camera_id, bbox, timestamp, confidence)
CONTEXT ENGINE (Pruthvik)
   ↓ ContextAnalysisResult
THREAT FUSION & EXPLAINABILITY (Pruthvik)
   ↓ ThreatEvent
BACKEND & DASHBOARD (Nivish & Siri)
```

## 2. Python API Interfaces

### Context Engine
```python
from apps.inference.context.context_engine import ContextEngine

engine = ContextEngine(zones_config_path="configs/zones.yaml")
context = engine.analyze(
    camera_id="CAM-01",
    track_id="P104",
    bbox=(200, 315, 300, 415),
    timestamp="2026-09-07T22:30:25",
    object_type="person",
    detection_confidence=0.94,
)
```

### Threat Fusion Engine
```python
from apps.inference.threat.threat_engine import ThreatFusionEngine

threat_engine = ThreatFusionEngine(rules_config="configs/threat_rules.yaml")
event = threat_engine.evaluate_context(
    context=context,
    has_cross_camera=True,
    cross_camera_confidence=0.82,
)
```

### Cross-Camera Associator
```python
from apps.inference.reid.association import CrossCameraAssociator

associator = CrossCameraAssociator(zones_config_path="configs/zones.yaml")
result = associator.associate(source_observation, candidate_observation)
```

### Best-Evidence Ranker
```python
from apps.inference.evidence.evidence_ranker import BestEvidenceRanker

ranker = BestEvidenceRanker()
evidence_result = ranker.rank_evidence(multi_camera_evidence_candidates)
```

### Core AI Orchestrator
```python
from apps.inference.pipeline.orchestrator import CoreAIOrchestrator

orchestrator = CoreAIOrchestrator()
event = orchestrator.process_track(
    track=track_object,
    candidate_observations=candidate_tracks,
    multi_camera_evidence=evidence_candidates,
)
```
