"""Unit test suite for Cross-Camera Re-ID, Topology Validation, and Quality Gating.

Implements all 15 required cross-camera test scenarios.
"""
import numpy as np
import pytest

from apps.inference.reid.schemas import TrackObservation, CrossCameraAssociationResult
from apps.inference.reid.camera_graph import CameraTopologyGraph
from apps.inference.reid.similarity import (
    cosine_similarity,
    normalize_l2,
    MockReIDProvider,
    ColorSpatialHistReIDProvider,
)
from apps.inference.reid.quality import ReIDQualityGate
from apps.inference.reid.association import CrossCameraAssociator


@pytest.fixture
def mock_topology_dict():
    return {
        "topology": {
            "adjacent_cameras": {
                "CAM-01": ["CAM-02", "CAM-03"],
                "CAM-02": ["CAM-01", "CAM-04"],
                "CAM-03": ["CAM-01"],
                "CAM-04": ["CAM-02"],
            },
            "expected_transition_time_seconds": {
                "CAM-01_to_CAM-02": [5.0, 30.0],
                "CAM-02_to_CAM-04": [10.0, 45.0],
                "CAM-01_to_CAM-03": [8.0, 35.0],
            },
            "expected_transition_directions": {
                "CAM-01_to_CAM-02": ["right", "east", "toward_fence"],
                "CAM-02_to_CAM-04": ["down", "south", "toward_fence"],
            },
        }
    }


@pytest.fixture
def associator(mock_topology_dict):
    associator = CrossCameraAssociator(
        zones_config_path="configs/zones.yaml",
        min_association_confidence=0.55,
    )
    associator.topology_graph = CameraTopologyGraph(mock_topology_dict)
    return associator


# TEST 1: Same person CAM-01 -> CAM-02 (valid time window, high visual similarity)
def test_scenario_01_same_person_valid_transition(associator):
    vec = [0.2] * 64
    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec,
        confidence=0.92,
        direction="right",
    )
    target = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=115.0,  # dt = 15.0s (within [5s, 30s])
        bbox=(200, 120, 260, 280),
        feature_vector=vec,  # Same appearance
        confidence=0.90,
        direction="right",
    )

    result = associator.associate(source, target)
    assert result.is_associated is True
    assert result.status == "associated"
    assert result.association_confidence >= 0.75
    assert "Possible same-person association" in result.human_explanation
    assert "Confirmed" not in result.human_explanation


# TEST 2: Same person CAM-02 -> CAM-04 (adjacent link 2)
def test_scenario_02_same_person_cam02_to_cam04(associator):
    vec = [0.15] * 64
    source = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=200.0,
        bbox=(100, 100, 150, 240),
        feature_vector=vec,
        direction="down",
    )
    target = TrackObservation(
        camera_id="CAM-04",
        track_id="P401",
        timestamp_epoch=220.0,  # dt = 20.0s (within [10s, 45s])
        bbox=(300, 200, 360, 360),
        feature_vector=vec,
        direction="down",
    )

    result = associator.associate(source, target)
    assert result.is_associated is True
    assert result.target_camera == "CAM-04"


# TEST 3: Different person with different appearance (rejected)
def test_scenario_03_different_person_appearance(associator):
    vec_a = [1.0 if i < 32 else 0.0 for i in range(64)]
    vec_b = [0.0 if i < 32 else 1.0 for i in range(64)]

    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec_a,
    )
    target = TrackObservation(
        camera_id="CAM-02",
        track_id="P202",
        timestamp_epoch=115.0,
        bbox=(200, 120, 260, 280),
        feature_vector=vec_b,  # Orthogonal appearance
    )

    result = associator.associate(source, target)
    assert result.is_associated is False
    assert result.appearance_similarity < 0.60


# TEST 4: Low-quality crop rejected by Quality Gate
def test_scenario_04_low_quality_crop_rejection():
    qgate = ReIDQualityGate(min_width=32, min_height=64, min_sharpness_variance=15.0)

    # 1. Too small bbox (10x15)
    frame = np.ones((480, 640, 3), dtype=np.uint8) * 100
    res_small = qgate.check_quality(frame, (10, 10, 20, 25))
    assert res_small.is_valid is False
    assert "dimensions too small" in res_small.reason

    # 2. Blurred frame (Laplacian variance near 0)
    blurred_frame = np.ones((480, 640, 3), dtype=np.uint8) * 128
    res_blur = qgate.check_quality(blurred_frame, (50, 50, 120, 200))
    assert res_blur.is_valid is False
    assert "blur" in res_blur.reason.lower()


# TEST 5: Transition too fast (delta_t < min_t)
def test_scenario_05_transition_too_fast(associator):
    vec = [0.2] * 64
    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec,
    )
    target = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=101.0,  # dt = 1.0s (< min 5.0s)
        bbox=(200, 120, 260, 280),
        feature_vector=vec,
    )

    result = associator.associate(source, target)
    assert result.is_associated is False
    assert result.status == "rejected_time"
    assert "Transition too fast" in result.metadata["time_reason"]


# TEST 6: Transition too slow (delta_t > max_t)
def test_scenario_06_transition_too_slow(associator):
    vec = [0.2] * 64
    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec,
    )
    target = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=180.0,  # dt = 80.0s (> max 30.0s)
        bbox=(200, 120, 260, 280),
        feature_vector=vec,
    )

    result = associator.associate(source, target)
    assert result.is_associated is False
    assert result.status == "rejected_time"
    assert "Transition too slow" in result.metadata["time_reason"]


# TEST 7: Invalid camera transition (no topological adjacency)
def test_scenario_07_invalid_camera_transition(associator):
    vec = [0.2] * 64
    # CAM-03 to CAM-04 has no direct link
    source = TrackObservation(
        camera_id="CAM-03",
        track_id="P301",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec,
    )
    target = TrackObservation(
        camera_id="CAM-04",
        track_id="P401",
        timestamp_epoch=120.0,
        bbox=(200, 120, 260, 280),
        feature_vector=vec,
    )

    result = associator.associate(source, target)
    assert result.is_associated is False
    assert result.status == "rejected_topology"
    assert "topology_mismatch" in result.reasons


# TEST 8: Missing embedding (graceful fallback)
def test_scenario_08_missing_embedding_fallback(associator):
    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=None,  # No embedding
    )
    target = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=115.0,
        bbox=(200, 120, 260, 280),
        feature_vector=None,
    )

    result = associator.associate(source, target)
    assert result.appearance_similarity == 0.5
    assert "no_embedding_vector" in result.reasons


# TEST 9: Missing timestamp (fail safely)
def test_scenario_09_missing_timestamp_safe_fail(associator):
    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=None,
        bbox=(100, 100, 160, 260),
    )
    target = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=115.0,
        bbox=(200, 120, 260, 280),
    )

    result = associator.associate(source, target)
    assert result.is_associated is False
    assert "missing_timestamp" in result.reasons


# TEST 10: Camera offline (fail safely)
def test_scenario_10_camera_offline(associator):
    associator.topology_graph.set_camera_offline("CAM-02", True)
    vec = [0.2] * 64
    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec,
    )
    target = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=115.0,
        bbox=(200, 120, 260, 280),
        feature_vector=vec,
    )

    result = associator.associate(source, target)
    assert result.is_associated is False
    assert result.status == "camera_offline"
    associator.topology_graph.set_camera_offline("CAM-02", False)


# TEST 11: Candidate exists but topology does not permit transition
def test_scenario_11_candidate_blocked_by_topology(associator):
    source = TrackObservation(
        camera_id="CAM-04",
        track_id="P401",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
    )
    cand_unreachable = TrackObservation(
        camera_id="CAM-03",  # CAM-04 -> CAM-03 not connected
        track_id="P301",
        timestamp_epoch=115.0,
        bbox=(100, 100, 160, 260),
    )

    best = associator.find_best_association(source, [cand_unreachable])
    assert best is None


# TEST 12: Candidate exists but direction is impossible / contradicts path
def test_scenario_12_impossible_direction(associator):
    vec = [0.2] * 64
    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec,
        direction="left",  # Moving opposite to CAM-02 (which requires right/east)
    )
    target = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=115.0,
        bbox=(200, 120, 260, 280),
        feature_vector=vec,
        direction="left",
    )

    result = associator.associate(source, target)
    assert "direction_inconsistent" in result.reasons
    assert result.direction_score < 0.5


# TEST 13: Candidate exists with weak appearance similarity (< threshold)
def test_scenario_13_weak_appearance_similarity(associator):
    vec_a = [0.1] * 64
    vec_b = [-0.1] * 64  # Inverted

    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec_a,
    )
    target = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=115.0,
        bbox=(200, 120, 260, 280),
        feature_vector=vec_b,
    )

    result = associator.associate(source, target)
    assert result.is_associated is False
    assert result.status == "rejected_appearance"


# TEST 14: Multiple candidates - ranks and selects best candidate
def test_scenario_14_multiple_candidates_ranking(associator):
    vec_query = [0.2] * 64
    vec_weak = [0.05] * 64
    vec_strong = [0.2] * 64

    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec_query,
    )

    cand_weak = TrackObservation(
        camera_id="CAM-02",
        track_id="P201",
        timestamp_epoch=110.0,
        bbox=(100, 100, 160, 260),
        feature_vector=vec_weak,
    )
    cand_strong = TrackObservation(
        camera_id="CAM-02",
        track_id="P202",
        timestamp_epoch=115.0,
        bbox=(120, 100, 180, 260),
        feature_vector=vec_strong,
    )

    best = associator.find_best_association(source, [cand_weak, cand_strong])
    assert best is not None
    assert best.target_track == "P202"
    assert best.is_associated is True


# TEST 15: No candidate returns None cleanly
def test_scenario_15_no_candidates_returns_none(associator):
    source = TrackObservation(
        camera_id="CAM-01",
        track_id="P101",
        timestamp_epoch=100.0,
        bbox=(100, 100, 160, 260),
    )

    assert associator.find_best_association(source, []) is None
    assert associator.find_best_association(source, None) is None
