"""Severity classification based on configurable score thresholds."""
from typing import Dict, Optional
from .schemas import SeverityLevel


DEFAULT_THRESHOLDS = {
    "low": 25,
    "medium": 50,
    "high": 70,
    "critical": 85,
}


def classify_severity(
    score: int, thresholds: Optional[Dict[str, int]] = None
) -> SeverityLevel:
    """Classify threat score 0-100 into standard SeverityLevel enum based on thresholds.
    
    Threshold interpretation:
        score >= critical (85) -> CRITICAL
        score >= high (70)     -> HIGH
        score >= medium (50)   -> MEDIUM
        score < medium         -> LOW (or score <= low)
    """
    if hasattr(thresholds, "thresholds"):
        th = thresholds.thresholds
    else:
        th = thresholds or DEFAULT_THRESHOLDS
    crit_th = th.get("critical", 85)
    high_th = th.get("high", 70)
    med_th = th.get("medium", 50)

    if score >= crit_th:
        return SeverityLevel.CRITICAL
    elif score >= high_th:
        return SeverityLevel.HIGH
    elif score >= med_th:
        return SeverityLevel.MEDIUM
    else:
        return SeverityLevel.LOW
