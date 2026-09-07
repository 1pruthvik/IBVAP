"""Threat engine schemas conforming to IBVAP Data Contract and Section 7 specifications."""
from enum import Enum
from typing import Dict, List, Optional, Tuple, Any
from pydantic import BaseModel, Field


class SeverityLevel(str, Enum):
    """Threat severity levels."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ThreatSignal(BaseModel):
    """Individual atomic contextual signal contributing to threat score."""
    name: str = Field(..., description="Machine-readable signal key e.g. restricted_zone")
    label: str = Field(..., description="Human-readable explanation e.g. Restricted-zone entry")
    active: bool = False
    weight: int = Field(default=0, ge=0)
    description: Optional[str] = None


class ThreatEvaluationResult(BaseModel):
    """Result of threat score computation for a single observation."""
    threat_score: int = Field(..., ge=0, le=100)
    severity: SeverityLevel
    active_signals: List[ThreatSignal] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list, description="Machine-readable keys")
    human_reasons: List[str] = Field(default_factory=list, description="Human-readable explanation labels")
    confidence_quality: float = Field(default=1.0, ge=0.0, le=1.0)


class ThreatEvent(BaseModel):
    """Standard threat event schema conforming to IBVAP Data Contract."""
    event_id: str
    camera_id: str
    track_id: str
    timestamp: str
    object_type: str = "person"
    bbox: Tuple[int, int, int, int]
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence")
    tracking_confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    
    # Contextual fields
    zone: Optional[str] = None
    night: bool = False
    direction: Optional[str] = None
    dwell_seconds: Optional[float] = None
    near_fence: bool = False
    distance_to_fence: Optional[float] = None
    ttf_seconds: Optional[float] = None
    ttf_status: Optional[str] = None
    cross_camera_confidence: Optional[float] = None
    
    # Threat score & Explainability
    threat_score: int = Field(..., ge=0, le=100)
    severity: str = Field(..., description="LOW, MEDIUM, HIGH, CRITICAL")
    reasons: List[str] = Field(default_factory=list, description="Machine-readable reason keys")
    human_reasons: List[str] = Field(default_factory=list, description="Operator display reasons")
    
    # State & Lifecycle
    status: str = Field(default="ACTIVE", description="ACTIVE, UPDATED, RESOLVED")
    best_evidence_camera: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
