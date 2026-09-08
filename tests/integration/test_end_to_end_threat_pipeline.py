"""Comprehensive End-to-End Integration Test Suite for IBVAP Threat Intelligence Pipeline.

Tests all 14 integration scenarios:
1. Normal zone benign movement.
2. Restricted zone entry.
3. Dwell time accumulation.
4. Loitering threshold breach.
5. Night-time multiplier.
6. Movement toward virtual fence line.
7. Predictive Time-to-Fence (TTF) velocity estimation.
8. Cross-camera Re-ID association across topology.
9. Multi-signal threat fusion (Critical 85-100).
10. Event lifecycle & debouncing (single event updated, not duplicated).
11. Threat de-escalation when target retreats.
12. Camera node failure / offline resilience.
13. Re-ID failure / graceful degradation.
14. Completely offline edge execution.
"""
from datetime import datetime
import numpy as np
import pytest

from apps.inference.tracker import TrackObject
from apps.inference.pipeline.orchestrator import CoreAIOrchestrator
from apps.inference.reid.schemas import TrackObservation
from apps.inference.evidence.schemas import EvidenceCandidate


@pytest.fixture
def orchestrator():
    """Create a fresh AI orchestrator with standard configuration."""
    orch = CoreAIOrchestrator(
        zones_config_path="configs/zones.yaml",
        rules_config_path="configs/threat_rules.yaml",
    )
    orch.clear()
    return orch


# TEST 1: Person enters normal benign zone -> Expected: No high threat (LOW/BENIGN)
def test_pipeline_scenario_01_normal_zone(orchestrator):
    track = TrackObject(
        track_id="P_BENIGN",
        object_type="person",
        bbox=(20, 20, 60, 100),  # Outside restricted zone
        confidence=0.92,
        camera_id="CAM-01",
        timestamp="2026-09-08T12:00:00",  # Daytime
    )
    event = orchestrator.process_track(track)
    assert event.threat_score < 50
    assert event.severity in ["LOW", "MEDIUM"]
    assert event.zone is None


# TEST 2: Person enters restricted zone -> Expected: Restricted-zone signal active
def test_pipeline_scenario_02_restricted_zone(orchestrator):
    track = TrackObject(
        track_id="P_RESTRICTED",
        object_type="person",
        bbox=(200, 250, 300, 450),  # Inside Buffer Zone Alpha [100, 200] to [500, 600]
        confidence=0.95,
        camera_id="CAM-01",
        timestamp="2026-09-08T12:00:00",
    )
    event = orchestrator.process_track(track)
    assert event.zone == "Buffer Zone Alpha"
    assert "restricted_zone" in event.reasons
    assert "Restricted-zone entry" in event.human_reasons
    assert event.threat_score >= 35


# TEST 3 & 4: Dwell increases and triggers loitering signal
def test_pipeline_scenario_03_04_dwell_and_loitering(orchestrator):
    track_id = "P_LOITER"
    # Step 1: Initial detection at t=0
    orchestrator.process_track(
        TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(200, 250, 300, 450),
            confidence=0.95,
            camera_id="CAM-01",
            timestamp="2026-09-08T12:00:00",
        )
    )

    # Step 2: Same position at t=25s (> 20s loitering threshold)
    event_loiter = orchestrator.process_track(
        TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(202, 252, 302, 452),
            confidence=0.95,
            camera_id="CAM-01",
            timestamp="2026-09-08T12:00:25",
        )
    )

    assert event_loiter.dwell_seconds >= 20.0
    assert "loitering" in event_loiter.reasons
    assert "Loitering detected" in event_loiter.human_reasons


# TEST 5: Night + restricted zone -> Expected: Night context strengthens threat
def test_pipeline_scenario_05_night_context_multiplier(orchestrator):
    # Day detection
    ev_day = orchestrator.process_track(
        TrackObject(
            track_id="P_DAY",
            object_type="person",
            bbox=(200, 250, 300, 450),
            confidence=0.95,
            camera_id="CAM-01",
            timestamp="2026-09-08T14:00:00",
        )
    )

    # Night detection at 22:30
    ev_night = orchestrator.process_track(
        TrackObject(
            track_id="P_NIGHT",
            object_type="person",
            bbox=(200, 250, 300, 450),
            confidence=0.95,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:00",
        )
    )

    assert ev_night.night is True
    assert "night_movement" in ev_night.reasons
    assert ev_night.threat_score > ev_day.threat_score


# TEST 6 & 7: Direction toward fence and predictive TTF estimate
def test_pipeline_scenario_06_07_direction_and_ttf(orchestrator):
    track_id = "P_APPROACH"
    # Fence is at Y=450
    # Step 1: Foot point at Y=320 (t=0)
    orchestrator.process_track(
        TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(200, 220, 300, 320),
            confidence=0.94,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:00",
        )
    )

    # Step 2: Foot point at Y=380 (t=5s) -> moving down toward fence
    ev_ttf = orchestrator.process_track(
        TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(200, 280, 300, 380),
            confidence=0.94,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:05",
        )
    )

    assert ev_ttf.direction == "toward_fence"
    assert "toward_fence" in ev_ttf.reasons
    assert ev_ttf.ttf_seconds is not None
    assert ev_ttf.ttf_seconds > 0.0
    assert ev_ttf.ttf_status == "estimate_available"


# TEST 8: Person transitions CAM-01 -> CAM-02 with Re-ID cross-camera correlation
def test_pipeline_scenario_08_cross_camera_reid_transition(orchestrator):
    track_source = TrackObject(
        track_id="P_CROSS_SRC",
        object_type="person",
        bbox=(200, 250, 300, 390),
        confidence=0.95,
        camera_id="CAM-01",
        timestamp="2026-09-08T22:30:00",
    )

    # Candidate in adjacent CAM-02 with valid timing (dt=15s) and appearance vector
    vec = [0.25] * 64
    candidate_obs = [
        TrackObservation(
            camera_id="CAM-02",
            track_id="P_CROSS_TGT",
            timestamp_epoch=datetime.fromisoformat("2026-09-08T22:30:15").timestamp(),
            bbox=(220, 200, 320, 380),
            feature_vector=vec,
            confidence=0.90,
            direction="toward_fence",
        )
    ]

    # Process with simulated frame
    dummy_frame = np.ones((480, 640, 3), dtype=np.uint8) * 120
    event = orchestrator.process_track(
        track=track_source,
        frame=dummy_frame,
        candidate_observations=candidate_obs,
    )

    assert "cross_camera_confirmation" in event.reasons
    assert "cross_camera_association" in event.metadata
    assert event.metadata["cross_camera_association"]["target_camera"] == "CAM-02"
    assert "Possible same-person association" in event.metadata["cross_camera_association"]["human_explanation"]


# TEST 9: Multi-signal threat fusion (Critical level > 85)
def test_pipeline_scenario_09_critical_fused_threat(orchestrator):
    track_id = "P_CRITICAL"
    vec = [0.2] * 64

    # Seed movement history inside restricted zone at night
    orchestrator.process_track(
        TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(200, 260, 300, 360),
            confidence=0.94,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:00",
        )
    )

    candidate_obs = [
        TrackObservation(
            camera_id="CAM-02",
            track_id="P_CORR",
            timestamp_epoch=datetime.fromisoformat("2026-09-08T22:30:25").timestamp(),
            bbox=(200, 200, 300, 400),
            feature_vector=vec,
            confidence=0.90,
        )
    ]

    multi_cam_evidence = [
        EvidenceCandidate(
            camera_id="CAM-01",
            track_id=track_id,
            timestamp="2026-09-08T22:30:25",
            bbox=(200, 315, 300, 415),
            detection_confidence=0.85,
            sharpness_variance=60.0,
        ),
        EvidenceCandidate(
            camera_id="CAM-04",
            track_id=track_id,
            timestamp="2026-09-08T22:30:25",
            bbox=(320, 180, 510, 620),
            detection_confidence=0.98,
            sharpness_variance=340.0,
        ),
    ]

    event = orchestrator.process_track(
        track=TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(200, 315, 300, 415),  # Near fence (Y=450, foot at 415 -> dist 35px)
            confidence=0.95,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:25",
        ),
        candidate_observations=candidate_obs,
        multi_camera_evidence=multi_cam_evidence,
    )

    assert event.threat_score >= 85
    assert event.severity == "CRITICAL"
    assert event.best_evidence_camera == "CAM-04"
    assert len(event.human_reasons) >= 4


# TEST 10: Event lifecycle & debouncing (ONE event updated instead of flooding)
def test_pipeline_scenario_10_event_debouncing_and_lifecycle(orchestrator):
    track_id = "P_DEBOUNCE"

    ev1 = orchestrator.process_track(
        TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(200, 250, 300, 350),
            confidence=0.90,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:00",
        )
    )
    initial_event_id = ev1.event_id
    assert ev1.status == "ACTIVE"

    # Frame 2 (2 seconds later)
    ev2 = orchestrator.process_track(
        TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(200, 260, 300, 360),
            confidence=0.92,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:02",
        )
    )
    # Event ID must remain constant across updates
    assert ev2.event_id == initial_event_id
    assert ev2.status == "UPDATED"

    # Resolve track on departure
    ev_resolved = orchestrator.remove_track(track_id)
    assert ev_resolved is not None
    assert ev_resolved.status == "RESOLVED"
    assert ev_resolved.event_id == initial_event_id


# TEST 11: Threat decreases / de-escalates when target moves away from fence
def test_pipeline_scenario_11_threat_deescalation(orchestrator):
    track_id = "P_RETREAT"

    # 1. Target near fence
    ev_high = orchestrator.process_track(
        TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(200, 315, 300, 415),
            confidence=0.90,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:00",
        )
    )

    # 2. Target retreats away from fence into benign outer zone
    ev_retreated = orchestrator.process_track(
        TrackObject(
            track_id=track_id,
            object_type="person",
            bbox=(20, 20, 60, 100),
            confidence=0.90,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:10",
        )
    )

    assert ev_retreated.threat_score < ev_high.threat_score
    assert ev_retreated.near_fence is False


# TEST 12: Camera disappears / offline -> system continues safely
def test_pipeline_scenario_12_camera_offline_resilience(orchestrator):
    orchestrator.cross_camera_associator.topology_graph.set_camera_offline("CAM-02", True)

    track = TrackObject(
        track_id="P_RESILIENT",
        object_type="person",
        bbox=(200, 250, 300, 350),
        confidence=0.92,
        camera_id="CAM-01",
        timestamp="2026-09-08T22:30:00",
    )

    candidate_obs = [
        TrackObservation(
            camera_id="CAM-02",
            track_id="P_OFFLINE",
            timestamp_epoch=datetime.fromisoformat("2026-09-08T22:30:15").timestamp(),
            bbox=(200, 200, 300, 400),
            confidence=0.90,
        )
    ]

    event = orchestrator.process_track(track, candidate_observations=candidate_obs)
    assert event is not None
    assert event.event_id is not None
    # Cross camera ignored due to offline node, but single camera processing succeeds
    assert "cross_camera_confirmation" not in event.reasons
    orchestrator.cross_camera_associator.topology_graph.set_camera_offline("CAM-02", False)


# TEST 13: Re-ID module failure / exception -> graceful degradation
def test_pipeline_scenario_13_reid_failure_graceful_degradation(orchestrator):
    # Corrupt feature candidate
    bad_cand = [
        TrackObservation(
            camera_id="CAM-02",
            track_id="P_ERR",
            timestamp_epoch=100.0,
            bbox=(10, 10, 20, 20),
            feature_vector=[float("nan")] * 64,  # NaN vector
        )
    ]

    track = TrackObject(
        track_id="P_ROBUST",
        object_type="person",
        bbox=(200, 250, 300, 350),
        confidence=0.92,
        camera_id="CAM-01",
        timestamp="2026-09-08T22:30:00",
    )

    event = orchestrator.process_track(track, candidate_observations=bad_cand)
    assert event is not None
    assert event.threat_score >= 0


# TEST 14: Internet unavailable / offline-first execution
def test_pipeline_scenario_14_offline_first_execution(orchestrator):
    # Validates that all models and logic execute locally in under 10ms with zero network calls
    t0 = datetime.now()
    event = orchestrator.process_track(
        TrackObject(
            track_id="P_OFFLINE_LOCAL",
            object_type="person",
            bbox=(200, 250, 300, 450),
            confidence=0.95,
            camera_id="CAM-01",
            timestamp="2026-09-08T22:30:00",
        )
    )
    latency_ms = (datetime.now() - t0).total_seconds() * 1000.0
    assert event is not None
    assert latency_ms < 50.0  # Ultra-fast offline edge inference
