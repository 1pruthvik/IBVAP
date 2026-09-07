/**
 * Threat Event Data Contract mirroring IBVAP Backend / Section 7 Specification.
 */
export type SeverityLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export interface ThreatEvent {
  event_id: string;
  camera_id: string;
  track_id: string;
  timestamp: string;
  object_type: string;
  bbox: [number, number, number, number];
  confidence: number;
  tracking_confidence?: number;
  zone?: string | null;
  night: boolean;
  direction?: string | null;
  dwell_seconds?: number | null;
  near_fence: boolean;
  distance_to_fence?: number | null;
  ttf_seconds?: number | null;
  ttf_status?: string | null;
  cross_camera_confidence?: number | null;
  threat_score: number;
  severity: SeverityLevel;
  reasons: string[];
  human_reasons?: string[];
  status?: string;
  best_evidence_camera?: string | null;
  metadata?: Record<string, any>;
}

export interface ThreatReasonItem {
  key: string;
  label: string;
  active: boolean;
}
