# Testing Strategy & Scenarios

## Test Suite Execution
```bash
pytest tests/unit
pytest tests/integration
```

## Key Test Scenarios
1. **Normal Patrol in Safe Zone**: Evaluates that threat score remains `LOW` (< 25).
2. **Restricted Zone Incursion**: Evaluates score bump and transition to `MEDIUM`/`HIGH`.
3. **Multi-Signal Breach at Night**: Evaluates fusion logic producing `CRITICAL` (> 85).
4. **Camera Failure & Reconnection**: Verifies stream ingestion auto-reconnects without pipeline crash.
