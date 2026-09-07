"""Cross-camera track association combining topology, transition timing, and appearance."""
from typing import Dict, List, Optional, Tuple
from .schemas import TrackObservation, CrossCameraAssociationResult
from .camera_graph import CameraTopologyGraph
from .similarity import cosine_similarity, ReIDProvider, MockReIDProvider


class CrossCameraAssociator:
    """Associates entity tracks across adjacent cameras in the perimeter network."""

    def __init__(
        self,
        zones_config_path: str = "configs/zones.yaml",
        reid_provider: Optional[ReIDProvider] = None,
        min_association_confidence: float = 0.55,
    ):
        self.topology_graph = CameraTopologyGraph(zones_config_path)
        self.reid_provider = reid_provider or MockReIDProvider()
        self.min_association_confidence = min_association_confidence

    def associate(
        self,
        source_obs: TrackObservation,
        candidate_obs: TrackObservation,
    ) -> CrossCameraAssociationResult:
        """Evaluate whether a candidate observation corresponds to the source track.
        
        Evaluates:
        1. Camera topology adjacency
        2. Expected transition time window
        3. Feature appearance vector similarity (if present)
        """
        reasons = []
        scores = []
        weights = []

        # 1. Camera Adjacency Check
        is_adjacent = self.topology_graph.are_adjacent(source_obs.camera_id, candidate_obs.camera_id)
        if not is_adjacent and source_obs.camera_id != candidate_obs.camera_id:
            # Cameras are not topologically adjacent
            return CrossCameraAssociationResult(
                source_camera=source_obs.camera_id,
                source_track=source_obs.track_id,
                target_camera=candidate_obs.camera_id,
                target_track=candidate_obs.track_id,
                time_delta_seconds=round(candidate_obs.timestamp_epoch - source_obs.timestamp_epoch, 2),
                association_confidence=0.0,
                reasons=["topology_mismatch"],
                human_explanation="No direct topological transition path between cameras",
                is_associated=False,
            )

        reasons.append("topology_match")
        scores.append(1.0)
        weights.append(0.3)

        # 2. Transition Timing Check
        dt = candidate_obs.timestamp_epoch - source_obs.timestamp_epoch
        is_valid_time, time_score, time_reason = self.topology_graph.validate_transition_time(
            source_obs.camera_id, candidate_obs.camera_id, dt
        )

        if is_valid_time:
            reasons.append("valid_transition_time")
        scores.append(time_score)
        weights.append(0.35)

        # 3. Visual Appearance Similarity
        app_score = 0.5  # Neutral default if no vectors
        if source_obs.feature_vector is not None and candidate_obs.feature_vector is not None:
            app_score = cosine_similarity(source_obs.feature_vector, candidate_obs.feature_vector)
            if app_score >= 0.65:
                reasons.append("appearance_similarity")
        scores.append(app_score)
        weights.append(0.35)

        # Fused association confidence
        total_weight = sum(weights)
        fused_conf = sum(s * w for s, w in zip(scores, weights)) / total_weight if total_weight > 0 else 0.0
        fused_conf = round(min(1.0, max(0.0, fused_conf)), 3)

        is_associated = fused_conf >= self.min_association_confidence and is_valid_time

        return CrossCameraAssociationResult(
            source_camera=source_obs.camera_id,
            source_track=source_obs.track_id,
            target_camera=candidate_obs.camera_id,
            target_track=candidate_obs.track_id,
            time_delta_seconds=round(dt, 2),
            association_confidence=fused_conf,
            reasons=reasons,
            human_explanation="Possible same-person association" if is_associated else "Low association confidence",
            is_associated=is_associated,
        )

    def find_best_association(
        self,
        source_obs: TrackObservation,
        candidate_list: List[TrackObservation],
    ) -> Optional[CrossCameraAssociationResult]:
        """Find the strongest candidate track across the camera network."""
        best_match: Optional[CrossCameraAssociationResult] = None
        highest_conf = 0.0

        for cand in candidate_list:
            if cand.track_id == source_obs.track_id and cand.camera_id == source_obs.camera_id:
                continue
            res = self.associate(source_obs, cand)
            if res.is_associated and res.association_confidence > highest_conf:
                highest_conf = res.association_confidence
                best_match = res

        return best_match
