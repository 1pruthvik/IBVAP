"""Unit tests for Best-Evidence selection, image sharpness, and quality ranking."""
import pytest
from apps.inference.evidence.schemas import EvidenceCandidate
from apps.inference.evidence.quality import evaluate_candidate_quality
from apps.inference.evidence.evidence_ranker import BestEvidenceRanker


def test_evidence_quality_comparison():
    # Camera 1: Small distant blurry object, low confidence
    cand_poor = EvidenceCandidate(
        camera_id="CAM-01",
        track_id="P101",
        timestamp="2026-09-07T21:00:00",
        bbox=(10, 10, 30, 40),  # 20x30 = 600 area
        detection_confidence=0.5,
        sharpness_variance=10.0,
    )
    metrics_poor = evaluate_candidate_quality(cand_poor)

    # Camera 2: Large close sharp object, high confidence
    cand_good = EvidenceCandidate(
        camera_id="CAM-02",
        track_id="P202",
        timestamp="2026-09-07T21:00:00",
        bbox=(300, 200, 500, 600),  # 200x400 = 80000 area
        detection_confidence=0.95,
        sharpness_variance=250.0,
    )
    metrics_good = evaluate_candidate_quality(cand_good)

    assert metrics_good.overall_quality > metrics_poor.overall_quality


def test_best_evidence_ranker():
    ranker = BestEvidenceRanker()

    cands = [
        EvidenceCandidate(
            camera_id="CAM-01",
            track_id="P101",
            timestamp="2026-09-07T21:00:00",
            bbox=(50, 50, 90, 120),
            detection_confidence=0.6,
            sharpness_variance=20.0,
        ),
        EvidenceCandidate(
            camera_id="CAM-02",
            track_id="P202",
            timestamp="2026-09-07T21:00:00",
            bbox=(300, 200, 550, 700),  # Large, clear view
            detection_confidence=0.95,
            sharpness_variance=300.0,
        ),
        EvidenceCandidate(
            camera_id="CAM-03",
            track_id="P303",
            timestamp="2026-09-07T21:00:00",
            bbox=(100, 100, 200, 280),
            detection_confidence=0.75,
            sharpness_variance=70.0,
        ),
    ]

    result = ranker.rank_evidence(cands)
    assert result is not None
    assert result.best_camera_id == "CAM-02"
    assert result.best_evidence_score >= 0.7
    assert len(result.candidate_rankings) == 3
    assert "Selected CAM-02" in result.human_explanation
