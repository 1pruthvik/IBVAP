"""Conditional AI Orchestration Layer for IBVAP.

Coordinates:
Detection -> Tracking -> Context -> Virtual Fence -> TTF ->
Cross-Camera Association -> Threat Fusion -> Explainable Reasoning -> Best Evidence
"""
import time
from typing import Dict, List, Optional, Tuple, Any
import numpy as np

from apps.inference.context.context_engine import ContextEngine
from apps.inference.context.schemas import ContextAnalysisResult
from apps.inference.threat.threat_engine import ThreatFusionEngine
from apps.inference.threat.schemas import ThreatEvent
from apps.inference.reid.association import CrossCameraAssociator
from apps.inference.reid.schemas import TrackObservation, CrossCameraAssociationResult
from apps.inference.evidence.evidence_ranker import BestEvidenceRanker
from apps.inference.evidence.schemas import EvidenceCandidate, EvidenceRankingResult
from apps.inference.tracker import TrackObject


class CoreAIOrchestrator:
    """Central AI orchestrator coordinating real-time threat intelligence with graceful degradation."""

    def __init__(
        self,
        zones_config_path: str = "configs/zones.yaml",
        rules_config_path: str = "configs/threat_rules.yaml",
        alert_cooldown_seconds: float = 10.0,
    ):
        self.context_engine = ContextEngine(
            zones_config_path=zones_config_path,
            rules_config_path=rules_config_path,
        )
        self.threat_engine = ThreatFusionEngine(
            rules_config=rules_config_path,
            alert_cooldown_seconds=alert_cooldown_seconds,
        )
        self.cross_camera_associator = CrossCameraAssociator(
            zones_config_path=zones_config_path
        )
        self.evidence_ranker = BestEvidenceRanker()

    def process_track(
        self,
        track: TrackObject,
        frame: Optional[np.ndarray] = None,
        candidate_observations: Optional[List[TrackObservation]] = None,
        multi_camera_evidence: Optional[List[EvidenceCandidate]] = None,
    ) -> ThreatEvent:
        """Execute complete threat fusion pipeline on a single track observation."""
        # 1. Context, Zone, Fence, Movement, Loitering, and TTF Intelligence
        context: ContextAnalysisResult = self.context_engine.analyze(
            camera_id=track.camera_id,
            track_id=track.track_id,
            bbox=track.bbox,
            timestamp=track.timestamp,
            object_type=track.object_type,
            detection_confidence=track.confidence,
        )

        # 2. Conditional Cross-Camera Association (Graceful Degradation)
        has_cross_camera = False
        cross_cam_conf = None
        if candidate_observations:
            try:
                # Extract feature if ReID is available
                source_feat = None
                if frame is not None and hasattr(self.cross_camera_associator, "reid_provider"):
                    source_feat = self.cross_camera_associator.reid_provider.extract_embedding(frame, track.bbox)

                source_obs = TrackObservation(
                    camera_id=track.camera_id,
                    track_id=track.track_id,
                    timestamp_epoch=context.timestamp_epoch,
                    bbox=track.bbox,
                    object_type=track.object_type,
                    feature_vector=source_feat,
                    confidence=track.confidence,
                )

                best_assoc: Optional[CrossCameraAssociationResult] = (
                    self.cross_camera_associator.find_best_association(
                        source_obs, candidate_observations
                    )
                )

                if best_assoc is not None and best_assoc.is_associated:
                    has_cross_camera = True
                    cross_cam_conf = best_assoc.association_confidence
            except Exception:
                # Degradation: Continue single-camera intelligence if cross-camera check fails
                has_cross_camera = False
                cross_cam_conf = None

        # 3. Threat Fusion & Explainable Reasoning
        event: ThreatEvent = self.threat_engine.evaluate_context(
            context=context,
            has_cross_camera=has_cross_camera,
            cross_camera_confidence=cross_cam_conf,
        )

        # 4. Conditional Best Evidence Selection (Graceful Degradation)
        if multi_camera_evidence and len(multi_camera_evidence) > 1:
            try:
                evidence_result: Optional[EvidenceRankingResult] = (
                    self.evidence_ranker.rank_evidence(multi_camera_evidence)
                )
                if evidence_result:
                    event.best_evidence_camera = evidence_result.best_camera_id
                    event.metadata["best_evidence_explanation"] = evidence_result.human_explanation
                    event.metadata["best_evidence_score"] = evidence_result.best_evidence_score
            except Exception:
                # Degradation: Default to source camera if ranking fails
                event.best_evidence_camera = track.camera_id

        return event

    def remove_track(self, track_id: str) -> Optional[ThreatEvent]:
        """Resolve track when target leaves scene."""
        self.context_engine.remove_track(track_id)
        return self.threat_engine.resolve_track(track_id)
