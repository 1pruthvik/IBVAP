"""Best-Evidence Ranker: Selects and explains the highest quality camera feed for an event."""
from typing import Dict, List, Optional
import numpy as np
from .schemas import EvidenceCandidate, EvidenceRankingResult
from .quality import evaluate_candidate_quality


class BestEvidenceRanker:
    """Ranks multi-camera evidence candidates to provide the operator the best visual stream."""

    def __init__(self, min_quality_threshold: float = 0.4):
        self.min_quality_threshold = min_quality_threshold

    def rank_evidence(
        self,
        candidates: List[EvidenceCandidate],
        crops: Optional[Dict[str, np.ndarray]] = None,
    ) -> Optional[EvidenceRankingResult]:
        """Evaluate and rank all camera candidates for an incident."""
        if not candidates:
            return None

        ranked = []
        for cand in candidates:
            crop = crops.get(cand.camera_id) if crops else None
            metrics = evaluate_candidate_quality(cand, crop)
            ranked.append({
                "camera_id": cand.camera_id,
                "track_id": cand.track_id,
                "metrics": metrics,
                "score": metrics.overall_quality,
            })

        # Sort descending by quality score
        ranked.sort(key=lambda x: x["score"], reverse=True)

        best = ranked[0]
        best_cam = best["camera_id"]
        best_track = best["track_id"]
        best_metrics = best["metrics"]
        best_score = best["score"]

        # Formulate explainable reasons
        reasons = []
        if best_metrics.bbox_area_score >= 0.7:
            reasons.append("higher_object_visibility")
        if best_metrics.sharpness_score >= 0.6:
            reasons.append("better_image_sharpness")
        if best_metrics.detection_conf_score >= 0.85:
            reasons.append("higher_detection_confidence")
        if best_metrics.edge_margin_score == 1.0:
            reasons.append("unobstructed_frame_view")

        if not reasons:
            reasons.append("highest_aggregate_quality_score")

        human_reasons_str = ", ".join([r.replace("_", " ") for r in reasons])
        explanation = f"Selected {best_cam} based on {human_reasons_str}"

        return EvidenceRankingResult(
            best_camera_id=best_cam,
            best_track_id=best_track,
            best_evidence_score=best_score,
            selection_reasons=reasons,
            human_explanation=explanation,
            candidate_rankings=[
                {
                    "camera_id": r["camera_id"],
                    "track_id": r["track_id"],
                    "quality_score": r["score"],
                    "metrics": r["metrics"].model_dump(),
                }
                for r in ranked
            ],
        )
