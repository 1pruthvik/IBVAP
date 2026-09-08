"""Cross-camera track association combining topology, transition timing, direction, and appearance.

Follows strict identity reporting guidelines:
Always outputs 'Possible same-person association' rather than claiming absolute confirmation.
"""
from typing import Dict, List, Optional, Tuple, Union
from .schemas import TrackObservation, CrossCameraAssociationResult
from .camera_graph import CameraTopologyGraph
from .similarity import cosine_similarity, ReIDProvider, MockReIDProvider
from .quality import ReIDQualityGate


class CrossCameraAssociator:
    """Associates entity tracks across adjacent cameras in the perimeter network."""

    def __init__(
        self,
        zones_config_path: str = "configs/zones.yaml",
        reid_provider: Optional[ReIDProvider] = None,
        quality_gate: Optional[ReIDQualityGate] = None,
        min_association_confidence: float = 0.55,
        weights: Optional[Dict[str, float]] = None,
    ):
        self.topology_graph = CameraTopologyGraph(zones_config_path)
        self.quality_gate = quality_gate or ReIDQualityGate()
        self.reid_provider = reid_provider or MockReIDProvider(quality_gate=self.quality_gate)
        self.min_association_confidence = min_association_confidence

        # Configurable weighting scheme
        self.weights = weights or {
            "appearance": 0.35,
            "temporal": 0.30,
            "topology": 0.20,
            "direction": 0.15,
        }

    def associate(
        self,
        source_obs: TrackObservation,
        candidate_obs: TrackObservation,
    ) -> CrossCameraAssociationResult:
        """Evaluate whether a candidate observation corresponds to the source track.

        Evaluates:
        1. Camera topology adjacency & offline status
        2. Expected transition time window
        3. Feature appearance vector similarity (if present)
        4. Directional spatial consistency
        """
        reasons = []

        # 0. Sanity & Offline Check
        if source_obs.camera_id in self.topology_graph.offline_cameras or candidate_obs.camera_id in self.topology_graph.offline_cameras:
            return CrossCameraAssociationResult(
                source_camera=source_obs.camera_id,
                source_track=source_obs.track_id,
                source_timestamp=source_obs.timestamp_epoch,
                target_camera=candidate_obs.camera_id,
                target_track=candidate_obs.track_id,
                target_timestamp=candidate_obs.timestamp_epoch,
                time_delta_seconds=0.0,
                association_confidence=0.0,
                status="camera_offline",
                reasons=["camera_offline"],
                human_explanation="Camera network node offline; cross-camera correlation suspended",
                is_associated=False,
            )

        # 1. Camera Adjacency Check
        is_adjacent = self.topology_graph.are_adjacent(source_obs.camera_id, candidate_obs.camera_id)
        if not is_adjacent and source_obs.camera_id != candidate_obs.camera_id:
            dt = (
                candidate_obs.timestamp_epoch - source_obs.timestamp_epoch
                if candidate_obs.timestamp_epoch and source_obs.timestamp_epoch
                else 0.0
            )
            return CrossCameraAssociationResult(
                source_camera=source_obs.camera_id,
                source_track=source_obs.track_id,
                source_timestamp=source_obs.timestamp_epoch,
                target_camera=candidate_obs.camera_id,
                target_track=candidate_obs.track_id,
                target_timestamp=candidate_obs.timestamp_epoch,
                time_delta_seconds=round(dt, 2),
                association_confidence=0.0,
                topology_score=0.0,
                status="rejected_topology",
                reasons=["topology_mismatch"],
                human_explanation="No direct topological transition corridor between cameras",
                is_associated=False,
            )

        topo_score = 1.0
        reasons.append("topology_match")

        # 2. Transition Timing Check
        if source_obs.timestamp_epoch is None or candidate_obs.timestamp_epoch is None:
            return CrossCameraAssociationResult(
                source_camera=source_obs.camera_id,
                source_track=source_obs.track_id,
                target_camera=candidate_obs.camera_id,
                target_track=candidate_obs.track_id,
                time_delta_seconds=0.0,
                association_confidence=0.0,
                status="rejected_time",
                reasons=["missing_timestamp"],
                human_explanation="Observation timestamp missing; cannot validate transition window",
                is_associated=False,
            )

        dt = candidate_obs.timestamp_epoch - source_obs.timestamp_epoch
        is_valid_time, time_score, time_reason = self.topology_graph.validate_transition_time(
            source_obs.camera_id, candidate_obs.camera_id, dt
        )

        if is_valid_time:
            reasons.append("valid_transition_time")
        else:
            reasons.append("invalid_transition_time")

        # 3. Visual Appearance Similarity
        app_score = 0.5  # Neutral default if no vectors provided
        if source_obs.feature_vector is not None and candidate_obs.feature_vector is not None:
            app_score = cosine_similarity(source_obs.feature_vector, candidate_obs.feature_vector)
            if app_score >= 0.65:
                reasons.append("appearance_similarity")
            else:
                reasons.append("low_appearance_similarity")
        else:
            reasons.append("no_embedding_vector")

        # 4. Movement Direction Consistency
        dir_valid, dir_score, dir_reason = self.topology_graph.validate_movement_direction(
            source_obs.camera_id,
            candidate_obs.camera_id,
            source_obs.direction,
            candidate_obs.direction,
        )
        if dir_valid:
            reasons.append("direction_consistent")
        else:
            reasons.append("direction_inconsistent")

        # Fused association confidence calculation
        w_app = self.weights.get("appearance", 0.35)
        w_time = self.weights.get("temporal", 0.30)
        w_topo = self.weights.get("topology", 0.20)
        w_dir = self.weights.get("direction", 0.15)
        total_w = w_app + w_time + w_topo + w_dir

        fused_conf = (
            w_app * app_score
            + w_time * time_score
            + w_topo * topo_score
            + w_dir * dir_score
        ) / total_w if total_w > 0 else 0.0

        fused_conf = round(min(1.0, max(0.0, fused_conf)), 3)

        # Determine association status
        # If appearance embeddings are present, they must meet minimum similarity threshold (0.65)
        has_embeddings = source_obs.feature_vector is not None and candidate_obs.feature_vector is not None
        app_passed = (app_score >= 0.65) if has_embeddings else True

        is_associated = (
            fused_conf >= self.min_association_confidence
            and is_valid_time
            and app_passed
        )

        status = "associated" if is_associated else (
            "rejected_time" if not is_valid_time else (
                "rejected_appearance" if not app_passed else "low_confidence"
            )
        )

        # Build human-readable explanation respecting security identity guidelines
        if is_associated:
            human_explanation = (
                f"Possible same-person association "
                f"({source_obs.camera_id} → {candidate_obs.camera_id}, dt={abs(dt):.1f}s, app_sim={app_score:.2f})"
            )
        else:
            human_explanation = f"Association rejected: {status.replace('_', ' ')} (conf={fused_conf:.2f})"

        return CrossCameraAssociationResult(
            source_camera=source_obs.camera_id,
            source_track=source_obs.track_id,
            source_timestamp=source_obs.timestamp_epoch,
            target_camera=candidate_obs.camera_id,
            target_track=candidate_obs.track_id,
            target_timestamp=candidate_obs.timestamp_epoch,
            time_delta_seconds=round(dt, 2),
            appearance_similarity=round(app_score, 3),
            topology_score=round(topo_score, 3),
            direction_score=round(dir_score, 3),
            spatial_score=round(topo_score, 3),
            association_confidence=fused_conf,
            status=status,
            reasons=reasons,
            human_explanation=human_explanation,
            is_associated=is_associated,
            metadata={
                "time_reason": time_reason,
                "direction_reason": dir_reason,
            },
        )

    def find_best_association(
        self,
        source_obs: TrackObservation,
        candidate_list: Optional[List[TrackObservation]],
    ) -> Optional[CrossCameraAssociationResult]:
        """Find the strongest valid candidate track across the camera network."""
        if not candidate_list:
            return None

        best_match: Optional[CrossCameraAssociationResult] = None
        highest_conf = 0.0

        for cand in candidate_list:
            # Skip self-observation
            if cand.track_id == source_obs.track_id and cand.camera_id == source_obs.camera_id:
                continue

            res = self.associate(source_obs, cand)
            if res.is_associated and res.association_confidence > highest_conf:
                highest_conf = res.association_confidence
                best_match = res

        return best_match
