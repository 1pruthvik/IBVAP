"""Unit tests for Cross-Camera Re-ID Association, Topology, and Timing."""
import pytest
from apps.inference.reid.schemas import TrackObservation
from apps.inference.reid.camera_graph import CameraTopologyGraph
from apps.inference.reid.similarity import cosine_similarity, MockReIDProvider
from apps.inference.reid.association import CrossCameraAssociator


def test_camera_topology_graph():
    graph = CameraTopologyGraph("configs/zones.yaml")
    assert graph.are_adjacent("CAM-01", "CAM-02") is True
    assert graph.are_adjacent("CAM-01", "CAM-03") is True
    assert graph.are_adjacent("CAM-02", "CAM-03") is False

    # Transition time test for CAM-01 to CAM-02 (window: 10s - 45s)
    valid, score, reason = graph.validate_transition_time("CAM-01", "CAM-02", 20.0)
    assert valid is True
    assert score >= 0.6

    # Transition time too fast (< 10s)
    fast_valid, fast_score, fast_reason = graph.validate_transition_time("CAM-01", "CAM-02", 3.0)
    assert fast_valid is False

    # Transition time too slow (> 45s)
    slow_valid, slow_score, slow_reason = graph.validate_transition_time("CAM-01", "CAM-02", 80.0)
    assert slow_valid is False


def test_cosine_similarity():
    vec_a = [1.0, 0.0, 0.0]
    vec_b = [1.0, 0.0, 0.0]
    vec_c = [0.0, 1.0, 0.0]
    
    assert pytest.approx(cosine_similarity(vec_a, vec_b), 0.01) == 1.0
    assert pytest.approx(cosine_similarity(vec_a, vec_c), 0.01) == 0.5


def test_cross_camera_association_flow():
    associator = CrossCameraAssociator("configs/zones.yaml")
    mock_reid = MockReIDProvider(vector_dim=64)

    feat1 = mock_reid.extract_embedding(None, (100, 100, 200, 300))
    feat2 = mock_reid.extract_embedding(None, (100, 100, 200, 300))

    obs_source = TrackObservation(
        camera_id="CAM-01",
        track_id="P104",
        timestamp_epoch=1000.0,
        bbox=(100, 100, 200, 300),
        feature_vector=feat1,
    )

    obs_target_valid = TrackObservation(
        camera_id="CAM-02",
        track_id="P203",
        timestamp_epoch=1025.0,  # 25 seconds later (within 10-45s)
        bbox=(100, 100, 200, 300),
        feature_vector=feat2,
    )

    result = associator.associate(obs_source, obs_target_valid)
    assert result.is_associated is True
    assert result.association_confidence >= 0.6
    assert "topology_match" in result.reasons
    assert "valid_transition_time" in result.reasons
    assert result.human_explanation == "Possible same-person association"
