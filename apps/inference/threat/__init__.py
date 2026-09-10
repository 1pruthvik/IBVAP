"""Threat Fusion & Reasoning Engine module for IBVAP."""
from .schemas import (
    SeverityLevel,
    ThreatSignal,
    ThreatEvaluationResult,
    ThreatEvent,
)
from .rules import ThreatRulesConfig
from .scoring import ThreatScorer
from .severity import classify_severity
from .reasoning import get_reason_label, build_explanation_list, REASON_LABELS
from .threat_engine import ThreatFusionEngine

__all__ = [
    "ThreatFusionEngine",
    "ThreatScorer",
    "ThreatRulesConfig",
    "ThreatEvent",
    "ThreatEvaluationResult",
    "ThreatSignal",
    "SeverityLevel",
    "classify_severity",
    "get_reason_label",
    "build_explanation_list",
    "REASON_LABELS",
]
