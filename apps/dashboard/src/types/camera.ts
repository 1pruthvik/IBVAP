/**
 * Camera Telemetry and Configuration Types.
 */
export interface Camera {
  camera_id: string;
  name: string;
  location: string;
  status: 'online' | 'offline' | 'degraded';
  fps: number;
  latency_ms: number;
  threat_score?: number;
  threat_severity?: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  source?: string;
  latitude?: number;
  longitude?: number;
}

export interface CameraHealth {
  camera_id: string;
  status: string;
  fps: number;
  latency_ms: number;
  blur_score: number;
  frozen: boolean;
  dropped_frames: number;
}
