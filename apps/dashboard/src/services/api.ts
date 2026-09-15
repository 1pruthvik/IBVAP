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

export const saveCamera = async (cameraData: Partial<Camera>): Promise<Camera | null> => {
  try {
    const response = await fetch(`${API_BASE_URL}/cameras`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(cameraData),
    });
    if (!response.ok) {
      // Try updating if already exists
      if (cameraData.camera_id) {
        return await updateCamera(cameraData.camera_id, cameraData);
      }
      throw new Error('Failed to save camera');
    }
    return await response.json();
  } catch (err) {
    console.error('Save camera error:', err);
    return null;
  }
};

export const updateCamera = async (cameraId: string, cameraData: Partial<Camera>): Promise<Camera | null> => {
  try {
    const response = await fetch(`${API_BASE_URL}/cameras/${cameraId}`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(cameraData),
    });
    if (!response.ok) throw new Error('Failed to update camera');
    return await response.json();
  } catch (err) {
    console.error('Update camera error:', err);
    return null;
  }
};

export const deleteCamera = async (cameraId: string): Promise<boolean> => {
  try {
    const response = await fetch(`${API_BASE_URL}/cameras/${cameraId}`, {
      method: 'DELETE',
    });
    return response.ok;
  } catch (err) {
    console.error('Delete camera error:', err);
    return false;
  }
};

export const getCameraStreamUrl = (cameraId: string): string => {
  return `${API_BASE_URL}/cameras/${cameraId}/stream`;
};

export const probeStream = async (
  source: string
): Promise<{ connected: boolean; resolution?: string; message?: string; error?: string }> => {
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 12000);
    const response = await fetch(`${API_BASE_URL}/cameras/probe`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ source }),
      signal: controller.signal,
    });
    clearTimeout(timeoutId);
    return await response.json();
  } catch (err: any) {
    if (err?.name === 'AbortError') {
      return { connected: false, error: 'Connection test timed out after 12s. The video host or stream server is not responding.' };
    }
    return { connected: false, error: err.message || 'Failed to reach backend connection probe' };
  }
};

export const uploadVideoFile = async (
  file: File
): Promise<{ success: boolean; source?: string; filename?: string; message?: string; error?: string }> => {
  try {
    const formData = new FormData();
    formData.append('file', file);
    const response = await fetch(`${API_BASE_URL}/cameras/upload`, {
      method: 'POST',
      body: formData,
    });
    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || 'Upload failed');
    }
    return await response.json();
  } catch (err: any) {
    return { success: false, error: err.message || 'Failed to upload video file' };
  }
};

export const pauseCameraStream = async (cameraId: string, source?: string) => {
  const url = source
    ? `${API_BASE_URL}/cameras/${cameraId}/pause?source=${encodeURIComponent(source)}`
    : `${API_BASE_URL}/cameras/${cameraId}/pause`;
  return fetch(url, { method: 'POST' }).then((r) => r.json()).catch(() => ({}));
};

export const resumeCameraStream = async (cameraId: string, source?: string) => {
  const url = source
    ? `${API_BASE_URL}/cameras/${cameraId}/resume?source=${encodeURIComponent(source)}`
    : `${API_BASE_URL}/cameras/${cameraId}/resume`;
  return fetch(url, { method: 'POST' }).then((r) => r.json()).catch(() => ({}));
};

export const restartCameraStream = async (cameraId: string, source?: string) => {
  const url = source
    ? `${API_BASE_URL}/cameras/${cameraId}/restart?source=${encodeURIComponent(source)}`
    : `${API_BASE_URL}/cameras/${cameraId}/restart`;
  return fetch(url, { method: 'POST' }).then((r) => r.json()).catch(() => ({}));
};

export const stepCameraStream = async (cameraId: string, source?: string) => {
  const url = source
    ? `${API_BASE_URL}/cameras/${cameraId}/step?source=${encodeURIComponent(source)}`
    : `${API_BASE_URL}/cameras/${cameraId}/step`;
  return fetch(url, { method: 'POST' }).then((r) => r.json()).catch(() => ({}));
};

export const seekCameraStream = async (cameraId: string, seconds: number, source?: string) => {
  const url = source
    ? `${API_BASE_URL}/cameras/${cameraId}/seek?seconds=${seconds}&source=${encodeURIComponent(source)}`
    : `${API_BASE_URL}/cameras/${cameraId}/seek?seconds=${seconds}`;
  return fetch(url, { method: 'POST' }).then((r) => r.json()).catch(() => ({}));
};

export const setCameraSpeed = async (cameraId: string, speed: number, source?: string) => {
  const url = source
    ? `${API_BASE_URL}/cameras/${cameraId}/speed?speed=${speed}&source=${encodeURIComponent(source)}`
    : `${API_BASE_URL}/cameras/${cameraId}/speed?speed=${speed}`;
  return fetch(url, { method: 'POST' }).then((r) => r.json()).catch(() => ({}));
};


