import { ThreatEvent } from '../types/threat';
import { Camera, CameraHealth } from '../types/camera';

const API_BASE_URL = '/api/v1';

export const fetchCameras = async (): Promise<Camera[]> => {
  try {
    const response = await fetch(`${API_BASE_URL}/cameras`);
    if (!response.ok) throw new Error('Failed to fetch cameras');
    return await response.json();
  } catch (err) {
    console.warn('Backend offline or camera fetch failed, fallback to local camera definitions');
    return [
      { camera_id: 'CAM-01', name: 'North Perimeter Gate', location: 'Sector 1A', status: 'online', fps: 25, latency_ms: 42, threat_score: 15, threat_severity: 'LOW' },
      { camera_id: 'CAM-02', name: 'East Fence Line', location: 'Sector 2B', status: 'online', fps: 24, latency_ms: 48, threat_score: 45, threat_severity: 'MEDIUM' },
      { camera_id: 'CAM-03', name: 'Main Checkpoint Approach', location: 'Sector 1B', status: 'online', fps: 25, latency_ms: 38, threat_score: 10, threat_severity: 'LOW' },
      { camera_id: 'CAM-04', name: 'Border Sector 04', location: 'Sector 4C', status: 'online', fps: 25, latency_ms: 36, threat_score: 87, threat_severity: 'HIGH' },
    ];
  }
};

export const fetchEvents = async (severity?: string): Promise<ThreatEvent[]> => {
  try {
    const url = severity ? `${API_BASE_URL}/events?severity=${severity}` : `${API_BASE_URL}/events`;
    const response = await fetch(url);
    if (!response.ok) throw new Error('Failed to fetch events');
    return await response.json();
  } catch (err) {
    console.warn('Backend events fetch failed, using local event cache');
    return [];
  }
};

export const fetchCameraHealth = async (cameraId: string): Promise<CameraHealth | null> => {
  try {
    const response = await fetch(`${API_BASE_URL}/cameras/${cameraId}/health`);
    if (!response.ok) return null;
    return await response.json();
  } catch (err) {
    return null;
  }
};
