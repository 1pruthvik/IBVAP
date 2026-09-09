import { ThreatEvent } from '../types/threat';
import { Camera, CameraHealth } from '../types/camera';
import { DEMO_CAMERAS } from './demoData';

const API_BASE_URL = '/api/v1';

export const fetchCameras = async (): Promise<Camera[]> => {
  try {
    const response = await fetch(`${API_BASE_URL}/cameras`);
    if (!response.ok) throw new Error('Failed to fetch cameras');
    const data = await response.json();
    return data && data.length > 0 ? data : DEMO_CAMERAS;
  } catch (err) {
    console.warn('Backend offline or camera fetch failed, fallback to local camera definitions');
    return DEMO_CAMERAS;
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
