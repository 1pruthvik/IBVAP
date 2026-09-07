# IBVAP Testing & Verification Guide

## Test Suite Execution
Execute the entire test suite using `pytest`:

```bash
# Run all unit and integration tests
python -m pytest -v

# Run only unit tests
python -m pytest -v tests/unit

# Run only integration tests
python -m pytest -v tests/integration
```

## Unit Test Coverage
| Module | Test File | Verified Scenarios |
|---|---|---|
| **Geometry** | `tests/unit/test_geometry.py` | Bottom-center ground contact, ray-casting point-in-polygon, point-to-segment distance, line intersection. |
| **Movement** | `tests/unit/test_movement.py` | Sliding window eviction, velocity estimation, stationary vs moving, fence direction, loitering/dwell calculation. |
| **Time-To-Fence** | `tests/unit/test_ttf.py` | Valid approach TTF, stationary target handling, moving away handling, insufficient history handling, moving average smoothing. |
| **Context Engine** | `tests/unit/test_context.py` | Integrated spatial-temporal pipeline, operational hours with midnight crossover. |
| **Threat Engine** | `tests/unit/test_threat_engine.py` | Baseline threat, fused multi-signal critical score, rule weight normalization. |
| **Explainability** | `tests/unit/test_reasoning.py` | Machine-to-human reason mappings, score bounds [0, 100], severity classification. |
| **Cross-Camera** | `tests/unit/test_cross_camera.py` | Camera topology graph, transition time window bounds, cosine similarity, multi-camera correlation. |
| **Best Evidence** | `tests/unit/test_evidence.py` | Quality factors comparison (area, sharpness, confidence, margin), multi-camera ranker. |

## Integration Test Scenarios
- **Benign Walk (`test_baseline_benign_scenario`)**: Verifies baseline person generates `LOW` severity and no false alarm.
- **Restricted Zone Entry (`test_restricted_zone_daytime`)**: Verifies daytime zone intrusion generates `MEDIUM`/`HIGH` score with explainable reasoning.
- **Full SIH Critical Demonstration (`test_full_critical_threat_fusion_demonstration`)**: Verifies complete multi-signal fusion (Restricted zone + Night + Moving toward fence + Loitering + Proximity + Cross-camera corroboration + TTF + Best evidence ranking) produces `CRITICAL` score (85-100) with full explainability.
- **Graceful Degradation (`test_track_resolution_and_graceful_degradation`)**: Verifies pipeline execution under missing camera configs, unconfigured topology, and track lifecycle resolution.
