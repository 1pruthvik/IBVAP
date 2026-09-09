"""Comprehensive End-to-End Synthetic Integration Tests for IBVAP Threat Fusion Platform.

Tests the full multi-signal pipeline:
Detection/Track -> Context -> Virtual Fence -> TTF -> Cross-Camera Association ->
Threat Fusion -> Explainable Reasoning -> Best Evidence Selection -> ThreatEvent
"""
import pytest
from datetime import datetime
from apps.inference.tracker import TrackObject
from apps.inference.pipeline.orchestrator import CoreAIOrchestrator
from apps.inference.reid.schemas import TrackObservation
from apps.inference.evidence.schemas import EvidenceCandidate


def test_baseline_benign_scenario():
    """Case 1: Person walking normally outside restricted zone during daytime."""
    orchestrator = CoreAIOrchestrator()

    track = TrackObject(
        track_id="P101",
        object_type="person",
        bbox=(10, 10, 50, 90),
        confidence=0.92,
        camera_id="CAM-01",
        timestamp="2026-09-07T14:00:00",
    )

    event = orchestrator.process_track(track)
    assert event.threat_score <= 25
    assert event.severity == "LOW"
    assert len(event.reasons) == 0


def test_restricted_zone_daytime():
    """Case 2: Person inside restricted zone during daytime."""
    orchestrator = CoreAIOrchestrator()

    # Buffer Zone Alpha: [100, 200] to [500, 600] on CAM-01
    track = TrackObject(
        track_id="P102",
        object_type="person",
        bbox=(200, 250, 300, 450),  # foot_point at (250, 450) -> inside zone
        confidence=0.95,
        camera_id="CAM-01",
        timestamp="2026-09-07T15:30:00",
    )

    event = orchestrator.process_track(track)
    assert event.threat_score >= 35
    assert event.severity in ("MEDIUM", "HIGH")
    assert "restricted_zone" in event.reasons
    assert "Restricted-zone entry" in event.human_reasons


def test_full_critical_threat_fusion_demonstration():
    """Case 3: Complete SIH Demo Flow (Section 70 Specification).
    
    Person P104 on CAM-01:
    - Restricted zone (Buffer Zone Alpha)
    - Night movement (22:30)
    - Movement toward virtual fence (Border Fence 1 at y=450)
    - Loitering detected (> 20 seconds dwell in region)
    - Near virtual fence (dist <= 80px)
    - Estimated Time-to-Fence calculated
    - Corroborating observation on adjacent CAM-02
    - Multi-camera evidence ranking selecting best camera
    """
    orchestrator = CoreAIOrchestrator(alert_cooldown_seconds=5.0)

    # Base timestamp
    dt0 = datetime.fromisoformat("2026-09-07T22:30:00")
    t0_epoch = dt0.timestamp()

    # Step 1: Initial position at t=0s inside Buffer Zone Alpha
    # Foot point at (250, 370), near fence at y=450 (dist = 80px)
    orchestrator.process_track(
        TrackObject(
            track_id="P104",
            object_type="person",
            bbox=(200, 270, 300, 370),
            confidence=0.92,
            camera_id="CAM-01",
            timestamp="2026-09-07T22:30:00",
        )
    )

    # Step 2: 10s later, approaching fence (foot point 250, 395)
    orchestrator.process_track(
        TrackObject(
            track_id="P104",
            object_type="person",
            bbox=(200, 295, 300, 395),
            confidence=0.94,
            camera_id="CAM-01",
            timestamp="2026-09-07T22:30:10",
        )
    )

    # Step 3: 25s later, foot point (250, 415), dist to fence is 35px (< 80px threshold)
    # Total displacement over 25s is 45px (within 50px loitering radius) -> is_loitering=True, toward_fence=True
    cand_obs = [
        TrackObservation(
            camera_id="CAM-02",
            track_id="P203",
            timestamp_epoch=t0_epoch + 15.0,  # Corroborating candidate observed 15s in
            bbox=(200, 200, 300, 400),
            feature_vector=[0.1] * 64,
            confidence=0.88,
        )
    ]

    multi_cam_evidence = [
        EvidenceCandidate(
            camera_id="CAM-01",
            track_id="P104",
            timestamp="2026-09-07T22:30:25",
            bbox=(200, 315, 300, 415),
            detection_confidence=0.85,
            sharpness_variance=60.0,
        ),
        EvidenceCandidate(
            camera_id="CAM-04",
            track_id="P104",
            timestamp="2026-09-07T22:30:25",
            bbox=(320, 180, 510, 620),  # High resolution close-up
            detection_confidence=0.96,
            sharpness_variance=320.0,
        ),
    ]

    event = orchestrator.process_track(
        track=TrackObject(
            track_id="P104",
            object_type="person",
            bbox=(200, 315, 300, 415),
            confidence=0.94,
            camera_id="CAM-01",
            timestamp="2026-09-07T22:30:25",
        ),
        candidate_observations=cand_obs,
        multi_camera_evidence=multi_cam_evidence,
    )

    # Verify All Demonstration Assertions
    assert event.threat_score >= 85, f"Expected critical score >= 85, got {event.threat_score}"
    assert event.severity == "CRITICAL"
    assert event.night is True
    assert event.near_fence is True
    assert event.distance_to_fence is not None and event.distance_to_fence <= 80.0
    assert event.dwell_seconds is not None and event.dwell_seconds >= 20.0
    assert event.best_evidence_camera == "CAM-04"

    # Verify explainability reasons
    assert "restricted_zone" in event.reasons
    assert "night_movement" in event.reasons
    assert "toward_fence" in event.reasons
    assert "loitering" in event.reasons
    assert "near_virtual_fence" in event.reasons
    assert "cross_camera_confirmation" in event.reasons

    assert "Restricted-zone entry" in event.human_reasons
    assert "Night movement" in event.human_reasons
    assert "Movement toward virtual fence" in event.human_reasons
    assert "Loitering detected" in event.human_reasons
    assert "Cross-camera supporting evidence" in event.human_reasons
    assert "Near virtual fence" in event.human_reasons


def test_track_resolution_and_graceful_degradation():
    """Verify track removal, event resolution, and graceful degradation under partial failures."""
    orchestrator = CoreAIOrchestrator()

    track = TrackObject(
        track_id="P999",
        object_type="person",
        bbox=(200, 300, 300, 400),
        confidence=0.88,
        camera_id="UNKNOWN-CAM-99",  # Unconfigured camera
        timestamp="2026-09-07T12:00:00",
    )

    # Should gracefully process without crashing even if camera is unconfigured in zones.yaml
    event = orchestrator.process_track(track)
    assert event is not None
    assert event.threat_score >= 0
    assert event.status == "ACTIVE"

    # Resolve track
    resolved_event = orchestrator.remove_track("P999")
    assert resolved_event is not None
    assert resolved_event.status == "RESOLVED"
