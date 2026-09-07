"""Schemas for Best-Evidence Selection and Quality Evaluation."""
from typing import Dict, List, Optional, Tuple, Any
import numpy as np
from pydantic import BaseModel, Field


class EvidenceQualityMetrics(BaseModel):
    """Detailed quality components for an evidence candidate."""
    bbox_area_score: float = Field(default=0.0, ge=0.0, le=1.0)
    sharpness_score: float = Field(default=0.5, ge=0.0, le=1.0)
    detection_conf_score: float = Field(default=0.0, ge=0.0, le=1.0)
    aspect_ratio_score: float = Field(default=0.5, ge=0.0, le=1.0)
    edge_margin_score: float = Field(default=1.0, ge=0.0, le=1.0)
    overall_quality: float = Field(default=0.0, ge=0.0, le=1.0)


class EvidenceCandidate(BaseModel):
    """Evidence submission from a camera observing an event."""
    camera_id: str
    track_id: str
    timestamp: str
    bbox: Tuple[int, int, int, int]
    detection_confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    tracking_confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    frame_width: int = 1920
    frame_height: int = 1080
    sharpness_variance: Optional[float] = None
    crop_path: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class EvidenceRankingResult(BaseModel):
    """Result of multi-camera evidence evaluation."""
    best_camera_id: str
    best_track_id: str
    best_evidence_score: float = Field(..., ge=0.0, le=1.0)
    selection_reasons: List[str] = Field(default_factory=list)
    human_explanation: str = ""
    candidate_rankings: List[Dict[str, Any]] = Field(default_factory=list)
