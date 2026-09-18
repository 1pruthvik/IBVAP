import React, { useEffect, useState, useRef } from 'react';
import {
  Video,
  Maximize2,
  Minimize2,
  AlertCircle,
  RefreshCw,
  Power,
  Radio,
  Upload,
  Play,
  Pause,
  RotateCcw,
  Camera as CameraIcon,
  Eye,
  EyeOff,
  SkipForward,
  Expand,
  Check,
  User,
  Car,
  Users,
  AlertTriangle,
  Activity,
  Layers,
  Clock,
  Crosshair,
  Flame,
  Compass,
  Box,
  LayoutGrid,
  X,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Plus,
  Trash2,
  Pencil,
  Grid2X2,
  Grid3X3,
  Square,
  Settings,
} from 'lucide-react';
import { ThreatEvent } from './types/threat';
import { Camera } from './types/camera';
import {
  fetchCameras,
  saveCamera,
  probeStream,
  uploadVideoFile,
  pauseCameraStream,
  resumeCameraStream,
  restartCameraStream,
  stepCameraStream,
  seekCameraStream,
  setCameraSpeed,
} from './services/api';
import { wsClient } from './services/websocket';
import { CameraLensIntro } from './components/CameraLensIntro';
import cctvLensStaticBg from './assets/cctv_lens_intro.jpg';
import { TacticalMap3D } from './components/Border3D/TacticalMap3D';

export interface CameraItem {
  id: string;
  name: string;
  url: string;
}

export const DEFAULT_CAMERAS: CameraItem[] = [
  {
    id: 'CAM-01',
    name: 'WhatsApp Video 2026-09-17 at 21.26.31',
    url: 'data/videos/WhatsApp_Video_2026-09-17_at_21.26.31.mp4',
  },
  {
    id: 'CAM-02',
    name: 'WhatsApp Video 2026-09-17 at 21.26.30 (1)',
    url: 'data/videos/WhatsApp_Video_2026-09-17_at_21.26.30__1_.mp4',
  },
  {
    id: 'CAM-03',
    name: 'Sector 3 - Patrol Sentry',
    url: 'data/videos/cam03_patrol.mp4',
  },
  {
    id: 'CAM-04',
    name: 'Sector 4 - Thermal Turret',
    url: 'data/videos/cam04_thermal.mp4',
  },
];

export interface DetectedTarget {
  event_id?: string;
  camera_id: string;
  track_id: string;
  object_type: string;
  bbox: [number, number, number, number];
  frame_size?: [number, number];
  normalized_bbox?: [number, number, number, number];
  confidence: number;
  threat_score: number;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL' | string;
  reasons: string[];
  human_reasons?: string[];
  zone?: string;
  dwell_seconds?: number;
  direction?: string;
  near_fence?: boolean;
  thumbnail?: string;
  timestamp: string;
  status: 'ALERT' | 'NORMAL' | string;
}

export const App: React.FC = () => {
  // Intro screen state: persistent dismissal so refresh does not block user
  const [showIntro, setShowIntro] = useState<boolean>(() => {
    return localStorage.getItem('ibvap_intro_dismissed') !== 'true';
  });

  // Camera list state (persisted in localStorage)
  const [cameras, setCameras] = useState<CameraItem[]>(() => {
    try {
      const saved = localStorage.getItem('ibvap_cameras_list');
      if (saved) {
        const parsed = JSON.parse(saved);
        if (Array.isArray(parsed) && parsed.length > 0) return parsed;
      }
    } catch (e) {}
    return DEFAULT_CAMERAS;
  });

  // Active camera state
  const [cameraId, setCameraId] = useState<string>(() => {
    return DEFAULT_CAMERAS[0]?.id || 'CAM-01';
  });
  const [cameraName, setCameraName] = useState<string>(() => {
    return DEFAULT_CAMERAS[0]?.name || 'Sector 1 - Perimeter 4K';
  });
  const [rtspUrl, setRtspUrl] = useState<string>(() => {
    return localStorage.getItem('ibvap_video_link') || DEFAULT_CAMERAS[0]?.url || 'data/videos/6187935-uhd_3840_2160_30fps.mp4';
  });

  // Camera Dropdown & Add/Edit Modal states
  const [isCameraMenuOpen, setIsCameraMenuOpen] = useState<boolean>(false);
  const [isAddCameraModalOpen, setIsAddCameraModalOpen] = useState<boolean>(false);
  const [newCamId, setNewCamId] = useState<string>('');
  const [newCamName, setNewCamName] = useState<string>('');
  const [newCamUrl, setNewCamUrl] = useState<string>('');
  const [addCamError, setAddCamError] = useState<string>('');

  // Camera Edit Modal states
  const [isEditCameraModalOpen, setIsEditCameraModalOpen] = useState<boolean>(false);
  const [editingCameraOriginalId, setEditingCameraOriginalId] = useState<string>('');
  const [editCamId, setEditCamId] = useState<string>('');
  const [editCamName, setEditCamName] = useState<string>('');
  const [editCamUrl, setEditCamUrl] = useState<string>('');
  const [editCamError, setEditCamError] = useState<string>('');

  // Camera View (Grid Layout: 1, 2, 3, 4) & Pagination states
  const [gridCount, setGridCount] = useState<number>(1);
  const [cameraPageIndex, setCameraPageIndex] = useState<number>(0);
  const [isViewMenuOpen, setIsViewMenuOpen] = useState<boolean>(false);

  // Live Connection states: default to connected=true so surveillance feeds play instantly
  const [isConnected, setIsConnected] = useState<boolean>(true);
  const [isConnecting, setIsConnecting] = useState<boolean>(false);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [uploadingCamId, setUploadingCamId] = useState<string | null>(null);
  const [streamErrors, setStreamErrors] = useState<Record<string, boolean>>({});
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isModalUploading, setIsModalUploading] = useState<boolean>(false);
  const [uploadPercent, setUploadPercent] = useState<number>(0);
  const [uploadingFilename, setUploadingFilename] = useState<string>('');
  const addCamFileInputRef = useRef<HTMLInputElement>(null);
  const editCamFileInputRef = useRef<HTMLInputElement>(null);
  const [connectionStatus, setConnectionStatus] = useState<'idle' | 'probing' | 'connected' | 'failed'>('connected');
  const [statusMessage, setStatusMessage] = useState<string>('');
  const [errorMessage, setErrorMessage] = useState<string>('');
  const [streamResolution, setStreamResolution] = useState<string>('');
  const [streamKey, setStreamKey] = useState<number>(Date.now());
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);

  // Auto-synchronize cameras with backend registered sources on mount
  useEffect(() => {
    fetchCameras()
      .then((backendCams) => {
        if (backendCams && backendCams.length > 0) {
          setCameras((prev) => {
            const map = new Map<string, CameraItem>();
            prev.forEach((c) => map.set(c.id, c));
            backendCams.forEach((bc) => {
              const existing = map.get(bc.camera_id);
              // Clean out broken/legacy default paths or replace with backend source
              const isBroken = !existing || !existing.url || existing.url === 'data/videos/test_thermal_06.mp4' || existing.url === '0';
              if (isBroken || (bc.source && bc.source !== existing?.url && !existing?.url?.includes('WhatsApp'))) {
                map.set(bc.camera_id, {
                  id: bc.camera_id,
                  name: bc.name || existing?.name || `Sector ${bc.camera_id}`,
                  url: bc.source || 'data/videos/cam03_patrol.mp4',
                });
              }
            });
            const list = Array.from(map.values());
            localStorage.setItem('ibvap_cameras_list', JSON.stringify(list));
            return list;
          });
        }
      })
      .catch(() => {});
  }, []);

  // Generate view options: 1, 2, 3, 4, ... up to total cameras
  const viewOptions = React.useMemo(() => {
    const total = Math.max(1, cameras.length);
    const opts = new Set<number>([1]);
    for (let i = 2; i <= Math.min(8, total); i++) {
      opts.add(i);
    }
    return Array.from(opts).sort((a, b) => a - b);
  }, [cameras.length]);


  const effectiveGrid = viewOptions.includes(gridCount)
    ? gridCount
    : (viewOptions[viewOptions.length - 1] || 1);
  const totalPages = Math.max(1, Math.ceil(cameras.length / effectiveGrid));
  const activePage = Math.min(cameraPageIndex, totalPages - 1);
  const pageCameras = cameras.slice(activePage * effectiveGrid, (activePage + 1) * effectiveGrid);

  const handleSelectCamera = (cam: CameraItem) => {
    setCameraId(cam.id);
    setCameraName(cam.name);
    setRtspUrl(cam.url);
    setIsPaused(false);
    setPausedCameras((prev) => ({ ...prev, [cam.id]: false }));
    localStorage.setItem('ibvap_video_link', cam.url);
    setIsCameraMenuOpen(false);
    setStreamKey(Date.now());
    setIsConnected(true);
    setDetectedTargets([]);
    probeAndConnect(cam.url, cam.id, cam.name);
  };

  const handleOpenAddCamera = () => {
    let nextNum = cameras.length + 1;
    let candidateId = `CAM-${nextNum.toString().padStart(2, '0')}`;
    while (cameras.some((c) => c.id.toUpperCase() === candidateId.toUpperCase())) {
      nextNum += 1;
      candidateId = `CAM-${nextNum.toString().padStart(2, '0')}`;
    }
    setNewCamId(candidateId);
    setNewCamName('');
    setNewCamUrl('');
    setAddCamError('');
    setUploadPercent(0);
    setIsCameraMenuOpen(false);
    setIsAddCameraModalOpen(true);
  };

  const handleAddCamera = (e: React.FormEvent) => {
    e.preventDefault();
    let id = newCamId.trim().toUpperCase();
    if (!id) {
      let nextNum = cameras.length + 1;
      let candidateId = `CAM-${nextNum.toString().padStart(2, '0')}`;
      while (cameras.some((c) => c.id.toUpperCase() === candidateId.toUpperCase())) {
        nextNum += 1;
        candidateId = `CAM-${nextNum.toString().padStart(2, '0')}`;
      }
      id = candidateId;
    }
    const name = newCamName.trim() || id;
    const url = newCamUrl.trim();

    if (!url) {
      setAddCamError('Stream URL or Video file is required.');
      return;
    }

    // If camera ID already exists, update that camera instead of erroring
    const existingIndex = cameras.findIndex((c) => c.id.toLowerCase() === id.toLowerCase());
    let updated: CameraItem[];
    if (existingIndex >= 0) {
      updated = cameras.map((c, idx) => (idx === existingIndex ? { id, name, url } : c));
    } else {
      updated = [...cameras, { id, name, url }];
    }
    setCameras(updated);
    localStorage.setItem('ibvap_cameras_list', JSON.stringify(updated));

    // Automatically select the camera, connect stream, switch to 1-camera view, and persist
    setCameraId(id);
    setCameraName(name);
    setRtspUrl(url);
    setGridCount(1);
    setIsPaused(false);
    setStreamKey(Date.now());
    setIsConnected(true);
    setStreamErrors((prev) => ({ ...prev, [id]: false }));
    setPausedCameras((prev) => ({ ...prev, [id]: false }));
    localStorage.setItem('ibvap_video_link', url);
    probeAndConnect(url, id, name);
    saveCamera({ camera_id: id, name, source: url, status: 'online' }).catch(console.error);

    // Reset and close modal
    setNewCamId('');
    setNewCamName('');
    setNewCamUrl('');
    setAddCamError('');
    setIsAddCameraModalOpen(false);
    setIsCameraMenuOpen(false);
    setStatusMessage(`Connected and streaming ${name} (${id})!`);
    setTimeout(() => setStatusMessage(''), 4000);
  };

  const handleModalUpload = async (e: React.ChangeEvent<HTMLInputElement>, isEdit: boolean) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setIsModalUploading(true);
    setUploadPercent(0);
    setUploadingFilename(file.name);
    if (isEdit) setEditCamError('');
    else setAddCamError('');

    try {
      const res = await uploadVideoFile(file, (pct) => setUploadPercent(pct));
      if (res.success && res.source) {
        const cleanName = file.name.replace(/\.[^/.]+$/, '').trim() || 'Uploaded Camera Video';
        if (isEdit) {
          const targetId = (editCamId.trim().toUpperCase() || editingCameraOriginalId || cameraId).trim();
          setEditCamUrl(res.source);
          setEditCamName(cleanName);

          const updated = cameras.map((c) =>
            c.id === editingCameraOriginalId ? { id: targetId, name: cleanName, url: res.source! } : c
          );
          setCameras(updated);
          localStorage.setItem('ibvap_cameras_list', JSON.stringify(updated));

          setCameraId(targetId);
          setCameraName(cleanName);
          setRtspUrl(res.source);
          setIsPaused(false);
          setIsConnected(true);
          setStreamKey(Date.now());
          setStreamErrors((prev) => ({ ...prev, [targetId]: false }));
          setPausedCameras((prev) => ({ ...prev, [targetId]: false }));
          localStorage.setItem('ibvap_video_link', res.source);
          probeAndConnect(res.source, targetId, cleanName);
          saveCamera({ camera_id: targetId, name: cleanName, source: res.source, status: 'online' }).catch(console.error);

          setIsEditCameraModalOpen(false);
          setEditingCameraOriginalId('');
          setEditCamError('');
          setStatusMessage(`Updated and streaming '${cleanName}' on ${targetId}!`);
          setTimeout(() => setStatusMessage(''), 4000);
        } else {
          // Add Camera: Auto-generate ID or use entered ID, add to camera list, and immediately start live stream!
          let id = newCamId.trim().toUpperCase();
          if (!id) {
            let nextNum = cameras.length + 1;
            let candidateId = `CAM-${nextNum.toString().padStart(2, '0')}`;
            while (cameras.some((c) => c.id.toUpperCase() === candidateId.toUpperCase())) {
              nextNum += 1;
              candidateId = `CAM-${nextNum.toString().padStart(2, '0')}`;
            }
            id = candidateId;
          }
          const name = newCamName.trim() || cleanName;
          const url = res.source;

          const existingIndex = cameras.findIndex((c) => c.id.toLowerCase() === id.toLowerCase());
          let updated: CameraItem[];
          if (existingIndex >= 0) {
            updated = cameras.map((c, idx) => (idx === existingIndex ? { id, name, url } : c));
          } else {
            updated = [...cameras, { id, name, url }];
          }
          setCameras(updated);
          localStorage.setItem('ibvap_cameras_list', JSON.stringify(updated));

          // Immediately select and switch to 1-camera view so the new stream is front and center!
          setCameraId(id);
          setCameraName(name);
          setRtspUrl(url);
          setGridCount(1);
          setIsConnected(true);
          setIsPaused(false);
          setStreamKey(Date.now());
          setStreamErrors((prev) => ({ ...prev, [id]: false }));
          setPausedCameras((prev) => ({ ...prev, [id]: false }));
          localStorage.setItem('ibvap_video_link', url);
          probeAndConnect(url, id, name);
          saveCamera({ camera_id: id, name, source: url, status: 'online' }).catch(console.error);

          // Close modal immediately so user sees live stream
          setNewCamId('');
          setNewCamName('');
          setNewCamUrl('');
          setAddCamError('');
          setIsAddCameraModalOpen(false);
          setIsCameraMenuOpen(false);
          setStatusMessage(`Uploaded and streaming '${cleanName}' on ${id}!`);
          setTimeout(() => setStatusMessage(''), 4000);
        }
      } else {
        const err = res.error || 'Failed to upload video file.';
        if (isEdit) setEditCamError(err);
        else setAddCamError(err);
      }
    } catch (err: any) {
      const errMsg = err?.message || 'Error uploading video.';
      if (isEdit) setEditCamError(errMsg);
      else setAddCamError(errMsg);
    } finally {
      setIsModalUploading(false);
      setUploadPercent(0);
      setUploadingFilename('');
      if (isEdit && editCamFileInputRef.current) editCamFileInputRef.current.value = '';
      if (!isEdit && addCamFileInputRef.current) addCamFileInputRef.current.value = '';
    }
  };

  const handleOpenEditCamera = (cam: CameraItem, e: React.MouseEvent) => {
    e.stopPropagation();
    setEditingCameraOriginalId(cam.id);
    setEditCamId(cam.id);
    setEditCamName(cam.name);
    setEditCamUrl(cam.url);
    setEditCamError('');
    setIsCameraMenuOpen(false);
    setIsEditCameraModalOpen(true);
  };

  const handleSaveEditCamera = (e: React.FormEvent) => {
    e.preventDefault();
    const id = editCamId.trim().toUpperCase();
    const name = editCamName.trim() || id;
    const url = editCamUrl.trim();

    if (!id || !url) {
      setEditCamError('Camera ID and Stream URL are required.');
      return;
    }

    // Validate uniqueness of ID excluding the camera currently being edited
    const isIdTaken = cameras.some(
      (c) =>
        c.id !== editingCameraOriginalId &&
        c.id.toLowerCase() === id.toLowerCase()
    );
    if (isIdTaken) {
      setEditCamError(`Camera ID '${id}' is already in use by another camera.`);
      return;
    }

    const updated = cameras.map((c) =>
      c.id === editingCameraOriginalId ? { id, name, url } : c
    );
    setCameras(updated);
    localStorage.setItem('ibvap_cameras_list', JSON.stringify(updated));

    if (cameraId === editingCameraOriginalId) {
      setCameraId(id);
      setCameraName(name);
      setRtspUrl(url);
      setIsPaused(false);
      setStreamKey(Date.now());
      localStorage.setItem('ibvap_video_link', url);
      probeAndConnect(url, id, name);
    } else {
      setStreamKey(Date.now());
      saveCamera({ camera_id: id, name, source: url, status: 'online' }).catch(console.error);
    }

    setIsEditCameraModalOpen(false);
    setEditingCameraOriginalId('');
    setEditCamError('');
  };


  const handleDeleteCamera = (idToDelete: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (cameras.length <= 1) return;
    const updated = cameras.filter((c) => c.id !== idToDelete);
    setCameras(updated);
    localStorage.setItem('ibvap_cameras_list', JSON.stringify(updated));

    if (cameraId === idToDelete && updated.length > 0) {
      setCameraId(updated[0].id);
      setCameraName(updated[0].name);
      setRtspUrl(updated[0].url);
      localStorage.setItem('ibvap_video_link', updated[0].url);
    }
  };

  // Playback & Video Controls State
  const [isPaused, setIsPaused] = useState<boolean>(false);
  const [pausedCameras, setPausedCameras] = useState<Record<string, boolean>>({});
  const [isVideoEnded, setIsVideoEnded] = useState<boolean>(false);
  const [showAiOverlay, setShowAiOverlay] = useState<boolean>(true);
  const [fitMode, setFitMode] = useState<'contain' | 'cover'>('contain');
  const [snapshotNotice, setSnapshotNotice] = useState<string>('');
  const [workspaceMode, setWorkspaceMode] = useState<'split' | 'video' | '3d'>('split');
  const [isTargetPanelOpen, setIsTargetPanelOpen] = useState<boolean>(false);
  const [playbackTime, setPlaybackTime] = useState<number>(0);
  const [playbackDuration, setPlaybackDuration] = useState<number>(180);
  const [playbackSpeed, setPlaybackSpeed] = useState<number>(1.0);
  const [streamFps, setStreamFps] = useState<number>(30);
  const isUserScrubbingRef = useRef<boolean>(false);
  const serverSyncRef = useRef<{ serverPos: number; localTimestamp: number }>({
    serverPos: 0,
    localTimestamp: performance.now(),
  });
  const liveImgRef = useRef<HTMLImageElement>(null);
  const frozenCanvasRef = useRef<HTMLCanvasElement>(null);
  const videoContainerRef = useRef<HTMLDivElement>(null);

  // Format time utility helper
  const formatTime = (secs: number): string => {
    const s = Math.floor(secs % 60);
    const m = Math.floor((secs / 60) % 60);
    const h = Math.floor(secs / 3600);
    if (h > 0) {
      return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
    }
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  // Target Intelligence & Live Threats State
  const [detectedTargets, setDetectedTargets] = useState<DetectedTarget[]>([]);
  const [targetFilter, setTargetFilter] = useState<'all' | 'threats' | 'persons' | 'vehicles'>('all');
  const [selectedTargetId, setSelectedTargetId] = useState<string | null>(null);
  const [activeThreat, setActiveThreat] = useState<ThreatEvent | null>(null);

  const isConnectedRef = useRef<boolean>(isConnected);
  useEffect(() => {
    isConnectedRef.current = isConnected;
    if (!isConnected) {
      setDetectedTargets([]);
      setActiveThreat(null);
    }
  }, [isConnected]);

  const cameraIdRef = useRef<string>(cameraId);
  useEffect(() => {
    cameraIdRef.current = cameraId;
  }, [cameraId]);

  // Global Spacebar shortcut for Play / Pause
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (
        e.code === 'Space' &&
        document.activeElement?.tagName !== 'INPUT' &&
        document.activeElement?.tagName !== 'TEXTAREA' &&
        document.activeElement?.tagName !== 'SELECT' &&
        !isAddCameraModalOpen &&
        !isEditCameraModalOpen
      ) {
        e.preventDefault();
        handleTogglePause();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isConnected, cameraId, rtspUrl, isPaused, pausedCameras, isAddCameraModalOpen, isEditCameraModalOpen]);

  // Close open popovers when clicking outside
  useEffect(() => {
    const handleGlobalClick = () => {
      setIsCameraMenuOpen(false);
      setIsViewMenuOpen(false);
    };
    window.addEventListener('click', handleGlobalClick);
    return () => window.removeEventListener('click', handleGlobalClick);
  }, []);

  // Initial setup: connect WebSocket
  useEffect(() => {
    wsClient.connect();
    let lastTargetsUpdate = 0;
    const unsubscribe = wsClient.subscribe((event: any) => {
      if (!event || !isConnectedRef.current) return;
      if (event.camera_id || event.track_id) {
        setActiveThreat(event);
      }
      const now = performance.now();
      if (event.targets && Array.isArray(event.targets)) {
        // Only accept targets for the currently active camera to prevent race conditions across cameras
        const isForActiveCam = !event.camera_id || event.camera_id.trim().toUpperCase() === cameraIdRef.current.trim().toUpperCase();
        if (isForActiveCam && now - lastTargetsUpdate > 50) {
          lastTargetsUpdate = now;
          setDetectedTargets(event.targets);
        }
      } else if (event.track_id && event.threat_score !== undefined) {
        const isForActiveCam = !event.camera_id || event.camera_id.trim().toUpperCase() === cameraIdRef.current.trim().toUpperCase();
        if (isForActiveCam && now - lastTargetsUpdate > 50) {
          lastTargetsUpdate = now;
          setDetectedTargets((prev) => {
            const idx = prev.findIndex((t) => t.track_id === event.track_id);
            if (idx >= 0) {
              const updated = [...prev];
              updated[idx] = { ...updated[idx], ...event };
              return updated;
            }
            return [event, ...prev.slice(0, 19)];
          });
        }
      }
    });

    return () => {
      unsubscribe();
    };
  }, []);

  // Periodic polling for detected targets, snapshots, and true video playback telemetry (Lightweight 500ms pacing)
  useEffect(() => {
    if (!isConnected) return;
    const interval = setInterval(async () => {
      try {
        const res = await fetch(`/api/v1/cameras/${encodeURIComponent(cameraId)}/targets?source=${encodeURIComponent(rtspUrl)}`);
        if (res.ok) {
          const data = await res.json();
          if (data && Array.isArray(data.targets)) {
            setDetectedTargets(data.targets);
          }
          if (data && data.telemetry) {
            const t = data.telemetry;
            if (!isUserScrubbingRef.current && typeof t.current_time === 'number') {
              serverSyncRef.current = {
                serverPos: t.current_time,
                localTimestamp: performance.now(),
              };
              setPlaybackTime(t.current_time);
            }
            if (t.duration && t.duration > 0) {
              setPlaybackDuration(t.duration);
            }
            if (t.fps && t.fps > 0) {
              setStreamFps(Math.round(t.fps));
            }
            if (t.is_ended === true) {
              setIsVideoEnded(true);
            } else if (t.is_ended === false) {
              setIsVideoEnded(false);
            }
          }
        }
      } catch (err) {
        // Silent background poll error
      }
    }, 500);

    return () => clearInterval(interval);
  }, [isConnected, cameraId, rtspUrl]);

  const probeAndConnect = async (sourceToTest: string, camId = cameraId, name = cameraName): Promise<{ success: boolean; error?: string }> => {
    const cleanSource = sourceToTest.trim();
    if (!cleanSource) {
      const err = 'Please enter a valid video link or upload a video file.';
      setErrorMessage(err);
      setConnectionStatus('failed');
      return { success: false, error: err };
    }

    setIsConnecting(true);
    setConnectionStatus('probing');
    setStatusMessage(`Testing connection to '${cleanSource}'...`);
    setErrorMessage('');

    try {
      const probeRes = await probeStream(cleanSource);
      if (probeRes.connected) {
        setConnectionStatus('connected');
        setIsConnected(true);
        setIsPaused(false);
        setIsVideoEnded(false);
        const cleanRes = probeRes.resolution && !/video\s*file/i.test(probeRes.resolution) ? probeRes.resolution : '1080p';
        setStreamResolution(cleanRes);
        setStatusMessage(probeRes.message || `Connected (${cleanRes}).`);
        setErrorMessage('');
        setStreamKey(Date.now());
        localStorage.setItem('ibvap_video_link', cleanSource);

        setCameras((prev) => {
          const updated = prev.map((c) =>
            c.id === camId ? { ...c, url: cleanSource, name: name.trim() || c.name } : c
          );
          localStorage.setItem('ibvap_cameras_list', JSON.stringify(updated));
          return updated;
        });

        const payload: Partial<Camera> = {
          camera_id: camId.trim().toUpperCase() || 'CAM-01',
          name: name.trim() || 'Surveillance Feed',
          source: cleanSource,
          fps: 25,
          status: 'online',
        };
        saveCamera(payload).catch(console.error);
        return { success: true };
      } else {
        // Fallback: Proceed to stream directly even if fast network probe was inconclusive
        setConnectionStatus('connected');
        setIsConnected(true);
        setIsPaused(false);
        setIsVideoEnded(false);
        setStreamResolution('1080p');
        setStatusMessage(probeRes.message || `Connected to '${cleanSource}'.`);
        setErrorMessage('');
        setStreamKey(Date.now());
        localStorage.setItem('ibvap_video_link', cleanSource);

        const payload: Partial<Camera> = {
          camera_id: camId.trim().toUpperCase() || 'CAM-01',
          name: name.trim() || 'Surveillance Feed',
          source: cleanSource,
          fps: 25,
          status: 'online',
        };
        saveCamera(payload).catch(console.error);
        return { success: true };
      }
    } catch (err: any) {
      // Direct stream fallback
      setConnectionStatus('connected');
      setIsConnected(true);
      setIsPaused(false);
      setStreamResolution('1080p');
      setStreamKey(Date.now());
      return { success: true };
    } finally {
      setIsConnecting(false);
    }
  };

  const handleConnectStream = async (e?: React.FormEvent) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    let clean = rtspUrl.trim();
    if (!clean) {
      setErrorMessage('Please enter a video link, RTSP stream URL, or upload a video file.');
      setConnectionStatus('failed');
      return;
    }
    // Auto-fix inverted slashes or typos like rtsp//:, rtsp:/, etc.
    if (!/^\d+$/.test(clean)) {
      clean = clean
        .replace(/^rtsp[\/:]+/i, 'rtsp://')
        .replace(/^rtsps[\/:]+/i, 'rtsps://')
        .replace(/^http[\/:]+/i, 'http://')
        .replace(/^https[\/:]+/i, 'https://');
      setRtspUrl(clean);
    }
    localStorage.setItem('ibvap_video_link', clean);
    await probeAndConnect(clean);
  };

  const handleDisconnectStream = async (e?: React.MouseEvent) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    const currentSource = rtspUrl.trim();
    const currentCam = cameraId.trim().toUpperCase() || 'CAM-01';

    setIsConnected(false);
    setIsPaused(false);
    setConnectionStatus('idle');
    setStatusMessage('Stream disconnected.');
    setErrorMessage('');
    setActiveThreat(null);
    setDetectedTargets([]);
    localStorage.removeItem('ibvap_video_link');

    if (liveImgRef.current) {
      liveImgRef.current.src = '';
    }

    try {
      await fetch(`/api/v1/cameras/${encodeURIComponent(currentCam)}/stop?source=${encodeURIComponent(currentSource)}`, {
        method: 'POST',
      });
    } catch (err) {
      // Background stop request
    }
  };

  const handleUploadForSpecificCamera = async (targetCamId: string, file: File) => {
    if (!file) return;

    setUploadingCamId(targetCamId);
    setUploadingFilename(file.name);
    setUploadPercent(0);
    setStatusMessage(`Uploading '${file.name}' for ${targetCamId} (0%)...`);
    setStreamErrors((prev) => ({ ...prev, [targetCamId]: false }));

    try {
      const res = await uploadVideoFile(file, (pct) => {
        setUploadPercent(pct);
        setStatusMessage(`Uploading '${file.name}' for ${targetCamId} (${pct}%)...`);
      });
      if (res.success && res.source) {
        setUploadPercent(100);
        const cleanName = file.name.replace(/\.[^/.]+$/, '').trim() || `Video ${targetCamId}`;

        setCameras((prev) => {
          const exists = prev.some((c) => c.id.toUpperCase() === targetCamId.toUpperCase());
          const updated = exists
            ? prev.map((c) => (c.id.toUpperCase() === targetCamId.toUpperCase() ? { ...c, url: res.source!, name: cleanName } : c))
            : [...prev, { id: targetCamId, name: cleanName, url: res.source! }];
          localStorage.setItem('ibvap_cameras_list', JSON.stringify(updated));
          return updated;
        });

        // Always activate this camera so the user immediately sees their upload
        setCameraId(targetCamId);
        setCameraName(cleanName);
        setRtspUrl(res.source);
        localStorage.setItem('ibvap_video_link', res.source);

        saveCamera({
          camera_id: targetCamId,
          name: cleanName,
          source: res.source,
          fps: 25,
          status: 'online',
        }).catch(console.error);

        setStreamKey(Date.now());
        setIsConnected(true);
        setIsPaused(false);
        setPausedCameras((prev) => ({ ...prev, [targetCamId]: false }));
        setStreamErrors((prev) => ({ ...prev, [targetCamId]: false }));
        await probeAndConnect(res.source, targetCamId, cleanName);
        setStatusMessage(`Successfully connected video for ${targetCamId}!`);
        setTimeout(() => setStatusMessage(''), 3500);
      } else {
        alert(res.error || `Failed to upload video for ${targetCamId}`);
      }
    } catch (err: any) {
      alert(err?.message || `Error uploading video for ${targetCamId}`);
    } finally {
      setUploadingCamId(null);
      setUploadingFilename('');
      setUploadPercent(0);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setIsUploading(true);
    await handleUploadForSpecificCamera(cameraId, file);
    setIsUploading(false);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleTogglePause = async (targetCamId = cameraId, targetCamUrl = rtspUrl) => {
    if (!isConnected) return;
    if (isVideoEnded) {
      handleReplay();
      return;
    }
    const currentlyPaused = pausedCameras[targetCamId] !== undefined ? pausedCameras[targetCamId] : (targetCamId === cameraId ? isPaused : false);
    if (!currentlyPaused) {
      if (targetCamId === cameraId && liveImgRef.current && frozenCanvasRef.current) {
        const img = liveImgRef.current;
        const canvas = frozenCanvasRef.current;
        const width = img.naturalWidth || img.clientWidth || 640;
        const height = img.naturalHeight || img.clientHeight || 480;
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        if (ctx) {
          try {
            ctx.drawImage(img, 0, 0, width, height);
          } catch (e) {
            console.warn('Canvas snapshot warning:', e);
          }
        }
      }
      setPausedCameras((prev) => ({ ...prev, [targetCamId]: true }));
      if (targetCamId === cameraId) {
        setIsPaused(true);
      }
      try {
        await fetch(`/api/v1/cameras/${encodeURIComponent(targetCamId)}/pause?source=${encodeURIComponent(targetCamUrl)}`, { method: 'POST' });
      } catch (err) {
        console.error('Pause request error:', err);
      }
    } else {
      setPausedCameras((prev) => ({ ...prev, [targetCamId]: false }));
      if (targetCamId === cameraId) {
        setIsPaused(false);
      }
      setStreamKey(Date.now());
      try {
        await fetch(`/api/v1/cameras/${encodeURIComponent(targetCamId)}/resume?source=${encodeURIComponent(targetCamUrl)}`, { method: 'POST' });
      } catch (err) {
        console.error('Resume request error:', err);
      }
    }
  };

  const handleReplay = async () => {
    setIsVideoEnded(false);
    setIsPaused(false);
    setPlaybackTime(0);
    serverSyncRef.current = {
      serverPos: 0,
      localTimestamp: performance.now(),
    };
    await restartCameraStream(cameraId, rtspUrl);
    setStreamKey(Date.now());
  };

  const handleVideoClick = (e: React.MouseEvent) => {
    if ((e.target as HTMLElement).closest('button')) {
      return;
    }
    if (!isConnected) return;
    if (isVideoEnded) {
      handleReplay();
    } else {
      handleTogglePause();
    }
  };

  const handleStepFrame = async () => {
    if (!isConnected) return;
    try {
      await fetch(`/api/v1/cameras/${encodeURIComponent(cameraId)}/step?source=${encodeURIComponent(rtspUrl)}`, { method: 'POST' });
      const res = await fetch(`/api/v1/cameras/${encodeURIComponent(cameraId)}/snapshot?source=${encodeURIComponent(rtspUrl)}&t=${Date.now()}`);
      if (res.ok) {
        const blob = await res.blob();
        const img = new Image();
        img.onload = () => {
          if (frozenCanvasRef.current) {
            const canvas = frozenCanvasRef.current;
            canvas.width = img.width || 640;
            canvas.height = img.height || 480;
            const ctx = canvas.getContext('2d');
            if (ctx) ctx.drawImage(img, 0, 0);
          }
        };
        img.src = URL.createObjectURL(blob);
      }
    } catch (e) {
      console.error('Step frame error:', e);
    }
  };

  const handleTakeSnapshot = async () => {
    if (!isConnected) return;
    try {
      setSnapshotNotice('Capturing...');
      const res = await fetch(`/api/v1/cameras/${encodeURIComponent(cameraId)}/snapshot?source=${encodeURIComponent(rtspUrl)}&t=${Date.now()}`);
      if (!res.ok) throw new Error('Snapshot failed');
      const blob = await res.blob();
      const downloadUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = downloadUrl;
      a.download = `IBVAP_${cameraId}_${Date.now()}.jpg`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(downloadUrl);
      setSnapshotNotice('Snapshot Saved');
      setTimeout(() => setSnapshotNotice(''), 3000);
    } catch (err) {
      setSnapshotNotice('Capture Failed');
      setTimeout(() => setSnapshotNotice(''), 3000);
    }
  };

  const handleSeek = (newTime: number) => {
    const clamped = Math.max(0, Math.min(playbackDuration, newTime));
    serverSyncRef.current = {
      serverPos: clamped,
      localTimestamp: performance.now(),
    };
    setPlaybackTime(clamped);
    seekCameraStream(cameraId, clamped, rtspUrl);
  };

  const handleSpeedToggle = () => {
    const nextSpeed = playbackSpeed === 1.0 ? 1.5 : playbackSpeed === 1.5 ? 2.0 : playbackSpeed === 2.0 ? 0.5 : 1.0;
    setPlaybackSpeed(nextSpeed);
    setCameraSpeed(cameraId, nextSpeed, rtspUrl);
  };

  const handleRestartStream = () => {
    setIsVideoEnded(false);
    setPlaybackTime(0);
    setIsPaused(false);
    serverSyncRef.current = {
      serverPos: 0,
      localTimestamp: performance.now(),
    };
    restartCameraStream(cameraId, rtspUrl);
    setStreamKey(Date.now());
  };

  const toggleFullscreen = () => {
    if (!videoContainerRef.current) return;
    if (!document.fullscreenElement) {
      videoContainerRef.current.requestFullscreen().catch(() => {});
      setIsFullscreen(true);
    } else {
      document.exitFullscreen().catch(() => {});
      setIsFullscreen(false);
    }
  };

  // Filtered target list
  const filteredTargets = detectedTargets.filter((t) => {
    if (targetFilter === 'threats') return t.threat_score >= 50;
    if (targetFilter === 'persons') return t.object_type.toLowerCase() === 'person';
    if (targetFilter === 'vehicles') return t.object_type.toLowerCase() !== 'person';
    return true;
  });

  const threatCount = detectedTargets.filter((t) => t.threat_score >= 50).length;
  const personCount = detectedTargets.filter((t) => t.object_type.toLowerCase() === 'person').length;
  const vehicleCount = detectedTargets.filter((t) => t.object_type.toLowerCase() !== 'person').length;

  return (
    <div className="h-screen w-screen overflow-hidden bg-black text-neutral-100 flex flex-col p-3.5 gap-3.5 antialiased selection:bg-neutral-800 selection:text-white relative">
      {/* Static Lens Structure Dashboard Background with Soft Depth Blur */}
      <div className="absolute inset-0 pointer-events-none flex items-center justify-center overflow-hidden z-0 opacity-70">
        <div className="w-[180vmin] h-[180vmin] flex items-center justify-center relative">
          <img
            src={cctvLensStaticBg}
            alt="Dashboard Lens Structure"
            className="w-full h-full object-contain pointer-events-none brightness-[0.8] contrast-[1.2] blur-[4px] scale-105"
          />
          <div className="absolute inset-0 bg-radial from-transparent via-black/30 to-black/85 pointer-events-none" />
        </div>
      </div>

      {/* 8K Camera Lens Intro Overlay */}
      {showIntro && (
        <CameraLensIntro
          onConnect={async (source) => {
            setRtspUrl(source);
            return await probeAndConnect(source);
          }}
          onFileUpload={uploadVideoFile}
          initialSource={rtspUrl}
          onFinishIntro={() => setShowIntro(false)}
        />
      )}

      {/* 1. Top Navbar: Completely Transparent (No Background, No Shadow) */}
      <header className="relative h-12 px-4 bg-transparent flex items-center justify-between z-40 shrink-0 select-none">
        {/* Brand Left: Minimal Camera Lens Logo (No Background Box, Monochrome) */}
        <div className="flex items-center space-x-2.5 shrink-0 z-10">
          <svg viewBox="0 0 24 24" fill="none" className="w-5 h-5 text-white/90 hover:text-white transition-colors" xmlns="http://www.w3.org/2000/svg">
            {/* Outer CCTV Housing Rim */}
            <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="1.2" strokeOpacity="0.9" />
            {/* Stepped Bezel Ring */}
            <circle cx="12" cy="12" r="8" stroke="currentColor" strokeWidth="0.8" strokeOpacity="0.4" strokeDasharray="1.5 1.5" />
            {/* IR LED Array (8 minimalist dots) */}
            <circle cx="12" cy="4.8" r="0.6" fill="currentColor" fillOpacity="0.8" />
            <circle cx="17.1" cy="6.9" r="0.6" fill="currentColor" fillOpacity="0.8" />
            <circle cx="19.2" cy="12" r="0.6" fill="currentColor" fillOpacity="0.8" />
            <circle cx="17.1" cy="17.1" r="0.6" fill="currentColor" fillOpacity="0.8" />
            <circle cx="12" cy="19.2" r="0.6" fill="currentColor" fillOpacity="0.8" />
            <circle cx="6.9" cy="17.1" r="0.6" fill="currentColor" fillOpacity="0.8" />
            <circle cx="4.8" cy="12" r="0.6" fill="currentColor" fillOpacity="0.8" />
            <circle cx="6.9" cy="6.9" r="0.6" fill="currentColor" fillOpacity="0.8" />
            {/* Optical Barrel Rings */}
            <circle cx="12" cy="12" r="5.2" stroke="currentColor" strokeWidth="1.1" strokeOpacity="0.9" />
            <circle cx="12" cy="12" r="3.2" stroke="currentColor" strokeWidth="0.8" strokeOpacity="0.5" />
            {/* Center Core Sensor */}
            <circle cx="12" cy="12" r="1.5" fill="currentColor" />
          </svg>
          <span className="font-bold tracking-wider text-white text-base font-mono">IBVAP</span>
        </div>

        {/* Center: Viewport Mode Switcher (Dead-Centered at exact 50% navbar width) */}
        <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 z-10 pointer-events-auto">
          <div className="relative inline-grid grid-cols-3 w-[360px] sm:w-[400px] h-10 bg-transparent select-none">
            {/* Moving Perfectly Rounded Transparent Lens Indicator */}
            <div
              className="absolute inset-y-0 w-1/3 p-0.5 transition-transform duration-500 ease-[cubic-bezier(0.23,1,0.32,1)] pointer-events-none"
              style={{
                transform:
                  workspaceMode === 'split'
                    ? 'translateX(0%)'
                    : workspaceMode === 'video'
                    ? 'translateX(100%)'
                    : 'translateX(200%)',
              }}
            >
              {/* Perfectly Rounded 100% Transparent Crystal Lens (Zero Blur, Completely Transparent) */}
              <div className="relative w-full h-full rounded-full bg-transparent border border-white/20 shadow-[0_4px_16px_rgba(0,0,0,0.65),0_1px_4px_rgba(0,0,0,0.5),inset_0_1.5px_2px_rgba(255,255,255,0.35),inset_0_-1.5px_2px_rgba(0,0,0,0.4)] overflow-hidden">
                {/* Soft Top Specular Arc Highlight */}
                <div className="absolute top-0 inset-x-4 h-[1px] bg-gradient-to-r from-transparent via-white/50 to-transparent pointer-events-none" />
                {/* Subtle Bottom Ambient Catchlight */}
                <div className="absolute bottom-0 inset-x-5 h-[1px] bg-gradient-to-r from-transparent via-white/15 to-transparent pointer-events-none" />
              </div>
            </div>

            <button
              type="button"
              onClick={() => setWorkspaceMode('split')}
              className="relative z-10 w-full h-full rounded-full text-xs transition-colors duration-300 cursor-pointer flex items-center justify-center p-0 select-none"
              title="Split Video & 3D Tactical Map"
            >
              <div
                className={`flex items-center justify-center gap-2 transition-all duration-300 ease-out origin-center ${
                  workspaceMode === 'split'
                    ? 'scale-[1.10] text-white font-bold drop-shadow-[0_0_10px_rgba(255,255,255,0.6)]'
                    : 'scale-100 text-neutral-400 hover:text-white hover:font-bold hover:scale-110 hover:drop-shadow-[0_0_8px_rgba(255,255,255,0.75)] opacity-80 hover:opacity-100'
                }`}
              >
                <LayoutGrid className="w-3.5 h-3.5 shrink-0" />
                <span className="whitespace-nowrap">Split View</span>
              </div>
            </button>

            <button
              type="button"
              onClick={() => setWorkspaceMode('video')}
              className="relative z-10 w-full h-full rounded-full text-xs transition-colors duration-300 cursor-pointer flex items-center justify-center p-0 select-none"
              title="Full Video Viewport"
            >
              <div
                className={`flex items-center justify-center gap-2 transition-all duration-300 ease-out origin-center ${
                  workspaceMode === 'video'
                    ? 'scale-[1.10] text-white font-bold drop-shadow-[0_0_10px_rgba(255,255,255,0.6)]'
                    : 'scale-100 text-neutral-400 hover:text-white hover:font-bold hover:scale-110 hover:drop-shadow-[0_0_8px_rgba(255,255,255,0.75)] opacity-80 hover:opacity-100'
                }`}
              >
                <Video className="w-3.5 h-3.5 shrink-0" />
                <span className="whitespace-nowrap">Live Video</span>
              </div>
            </button>

            <button
              type="button"
              onClick={() => setWorkspaceMode('3d')}
              className="relative z-10 w-full h-full rounded-full text-xs transition-colors duration-300 cursor-pointer flex items-center justify-center p-0 select-none"
              title="Full 3D Tactical Map"
            >
              <div
                className={`flex items-center justify-center gap-2 transition-all duration-300 ease-out origin-center ${
                  workspaceMode === '3d'
                    ? 'scale-[1.10] text-white font-bold drop-shadow-[0_0_10px_rgba(255,255,255,0.6)]'
                    : 'scale-100 text-neutral-400 hover:text-white hover:font-bold hover:scale-110 hover:drop-shadow-[0_0_8px_rgba(255,255,255,0.75)] opacity-80 hover:opacity-100'
                }`}
              >
                <Compass className="w-3.5 h-3.5 shrink-0" />
                <span className="whitespace-nowrap">3D Map</span>
              </div>
            </button>
          </div>
        </div>

        {/* Right Section: Symmetrical Targets & Security Status (Reserved Right Space Prevents Moving) */}
        <div className="flex items-center justify-start gap-2 shrink-0 z-10 min-w-[210px] sm:min-w-[230px]">
          {/* Target Intelligence Toggle Button (Symmetrical Pill) */}
          <button
            type="button"
            onClick={() => setIsTargetPanelOpen(!isTargetPanelOpen)}
            className={`h-8 px-4 rounded-full text-xs transition-all duration-200 cursor-pointer flex items-center justify-center gap-2 select-none ${
              isTargetPanelOpen
                ? 'glass-active-capsule text-white font-bold scale-105 drop-shadow-[0_0_8px_rgba(255,255,255,0.6)]'
                : 'bg-transparent border border-transparent text-neutral-400 hover:text-white hover:font-bold hover:scale-105 hover:drop-shadow-[0_0_8px_rgba(255,255,255,0.7)]'
            }`}
            title="Toggle Target Intelligence side panel"
          >
            <Crosshair className="w-3.5 h-3.5 shrink-0" />
            <span>Targets</span>
            <span
              className={`min-w-[18px] h-[18px] px-1.5 rounded-full text-[10px] font-mono font-bold flex items-center justify-center tabular-nums leading-none shrink-0 ${
                threatCount > 0 ? 'bg-rose-500 text-white animate-pulse' : 'bg-white/15 text-neutral-300'
              }`}
            >
              {detectedTargets.length}
            </span>
          </button>

          {/* Global Security / Threat Status (Symmetrical Pill) */}
          <div className="h-8 px-4 rounded-full flex items-center justify-center gap-2 text-xs select-none">
            {threatCount > 0 ? (
              <div className="flex items-center gap-2 text-rose-400 font-semibold whitespace-nowrap">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 animate-pulse" />
                <span>{threatCount > 1 ? 'Threats' : 'Threat'}</span>
                <span className="min-w-[18px] h-[18px] px-1.5 rounded-full text-[10px] font-mono font-bold flex items-center justify-center tabular-nums leading-none bg-rose-500/25 text-rose-200 border border-rose-500/40 shrink-0">
                  {threatCount}
                </span>
              </div>
            ) : (
              <div className="flex items-center gap-2 text-neutral-300 whitespace-nowrap">
                <span className="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)] shrink-0" />
                <span className="font-medium text-neutral-300">Secure</span>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Floating Notification Popup */}
      {connectionStatus === 'failed' && (
        <div className="fixed top-20 left-1/2 -translate-x-1/2 z-50 w-[92vw] max-w-lg glass-panel bg-rose-950/90 border-rose-500/50 text-rose-200 px-4 py-3 rounded-2xl shadow-2xl flex items-start gap-3 text-xs animate-in fade-in slide-in-from-top-3 backdrop-blur-xl">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
          <div className="flex-1 min-w-0 pr-1">
            <span className="font-semibold text-rose-300 mr-1.5">Connection Failed:</span>
            <span className="text-rose-200/90 break-words leading-relaxed">{errorMessage}</span>
          </div>
          <button
            type="button"
            onClick={() => setConnectionStatus('idle')}
            className="p-1 rounded-md hover:bg-rose-900/40 text-rose-400 hover:text-rose-200 transition cursor-pointer shrink-0 -mr-1"
            title="Dismiss"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {connectionStatus === 'probing' && (
        <div className="fixed top-20 left-1/2 -translate-x-1/2 z-50 w-[92vw] max-w-lg glass-panel px-4 py-3 rounded-2xl shadow-2xl flex items-center gap-3 text-xs animate-in fade-in slide-in-from-top-3 backdrop-blur-xl">
          <RefreshCw className="w-4 h-4 animate-spin text-neutral-300 shrink-0" />
          <span className="truncate">Testing connection to <span className="font-mono text-white">{rtspUrl}</span>...</span>
        </div>
      )}

      {/* 2. Main Workspace: Split / Video / 3D Tactical Viewports */}
      <main className="flex-1 relative flex min-h-0 overflow-hidden bg-transparent z-10 w-full">
        {/* Workspace Panels Container: Split or Single Viewport */}
        <div className="flex-1 flex flex-col lg:flex-row min-h-0 w-full h-full gap-3.5">
          {/* 1. Live Video Viewport Panel */}
          <div
            className={`flex-1 flex-col min-h-0 h-full overflow-hidden transition-all duration-300 ${
              workspaceMode === '3d' ? 'hidden' : 'flex'
            }`}
          >
            {/* Live Video Viewport Glass Panel */}
            <section
            ref={videoContainerRef}
            onClick={effectiveGrid === 1 ? handleVideoClick : undefined}
            className={`w-full h-full flex flex-col relative overflow-hidden glass-panel rounded-2xl min-h-0 group ${
              isConnected && effectiveGrid === 1 ? 'cursor-pointer select-none' : ''
            }`}
          >
              {/* Maximise / Minimise Button on Video Top Right Corner */}
              {isConnected && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    toggleFullscreen();
                  }}
                  className="absolute top-3.5 right-3.5 z-30 p-2 bg-transparent text-white/80 hover:text-white hover:scale-115 transition-all duration-200 cursor-pointer drop-shadow-[0_2px_8px_rgba(0,0,0,0.9)]"
                  title={isFullscreen ? 'Minimise video (Exit Fullscreen)' : 'Maximise video (Fullscreen)'}
                >
                  {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
                </button>
              )}

              {/* Netflix-Style Carousel: Left Hover Arrow (Borderless, Transparent, Tall Chevron) */}
              {totalPages > 1 && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    const newPage = (activePage - 1 + totalPages) % totalPages;
                    setCameraPageIndex(newPage);
                    if (effectiveGrid === 1 && cameras[newPage]) {
                      handleSelectCamera(cameras[newPage]);
                    }
                  }}
                  className="absolute left-1 top-1/2 -translate-y-1/2 z-30 p-2 bg-transparent text-white/35 hover:text-white hover:scale-125 transition-all duration-300 cursor-pointer opacity-0 group-hover:opacity-100 flex items-center justify-center border-none focus:outline-none drop-shadow-[0_2px_10px_rgba(0,0,0,0.95)]"
                  title="Previous Camera"
                >
                  <ChevronLeft className="w-9 h-18 stroke-[1.5]" />
                </button>
              )}

              {/* Netflix-Style Carousel: Right Hover Arrow (Borderless, Transparent, Tall Chevron) */}
              {totalPages > 1 && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    const newPage = (activePage + 1) % totalPages;
                    setCameraPageIndex(newPage);
                    if (effectiveGrid === 1 && cameras[newPage]) {
                      handleSelectCamera(cameras[newPage]);
                    }
                  }}
                  className="absolute right-1 top-1/2 -translate-y-1/2 z-30 p-2 bg-transparent text-white/35 hover:text-white hover:scale-125 transition-all duration-300 cursor-pointer opacity-0 group-hover:opacity-100 flex items-center justify-center border-none focus:outline-none drop-shadow-[0_2px_10px_rgba(0,0,0,0.95)]"
                  title="Next Camera"
                >
                  <ChevronRight className="w-9 h-18 stroke-[1.5]" />
                </button>
              )}

              {/* Netflix-Style Carousel: Bottom Page Indicator Dots */}
              {totalPages > 1 && (
                <div className="absolute bottom-3 left-1/2 -translate-x-1/2 z-30 opacity-0 group-hover:opacity-100 transition-opacity duration-300 pointer-events-auto flex items-center gap-1.5 px-3 py-1 rounded-full bg-black/75 border border-white/20 backdrop-blur-md shadow-lg">
                  <span className="text-[10px] font-mono text-neutral-300 mr-1">
                    {activePage + 1}/{totalPages}
                  </span>
                  {Array.from({ length: totalPages }).map((_, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setCameraPageIndex(idx);
                        if (effectiveGrid === 1 && cameras[idx]) {
                          handleSelectCamera(cameras[idx]);
                        }
                      }}
                      className={`h-1.5 rounded-full transition-all duration-300 cursor-pointer ${
                        idx === activePage ? 'w-5 bg-white' : 'w-1.5 bg-white/40 hover:bg-white/70'
                      }`}
                      title={`Go to page ${idx + 1}`}
                    />
                  ))}
                </div>
              )}

              {/* Edge-to-Edge Video Surface */}
              <div className="relative flex-1 w-full h-full flex items-center justify-center overflow-hidden">
                {effectiveGrid === 1 ? (
                  /* Single Camera View */
                  isConnected ? (
                    <>
                      {/* Live Video Stream Image */}
                      <img
                        ref={liveImgRef}
                        key={`${cameraId}-${streamKey}`}
                        src={`/api/v1/cameras/${encodeURIComponent(cameraId)}/stream?source=${encodeURIComponent(rtspUrl)}`}
                        alt={`Live stream ${cameraId}`}
                        onError={() => {
                          if (!rtspUrl.trim()) {
                            setStreamErrors((prev) => ({ ...prev, [cameraId]: true }));
                          }
                        }}
                        onLoad={() => setStreamErrors((prev) => ({ ...prev, [cameraId]: false }))}
                        className={`absolute inset-0 w-full h-full object-contain ${
                          isPaused || (!rtspUrl.trim() && streamErrors[cameraId]) ? 'opacity-0 pointer-events-none' : 'opacity-100'
                        } z-0`}
                      />

                      {/* Uploading In-Progress Overlay */}
                      {uploadingCamId === cameraId && (
                        <div className="absolute inset-0 z-30 bg-black/85 backdrop-blur-md flex flex-col items-center justify-center gap-3 text-white animate-fade-in p-6">
                          <RefreshCw className="w-9 h-9 animate-spin text-emerald-400" />
                          <div className="flex flex-col items-center gap-0.5 text-center">
                            <span className="text-sm font-mono font-bold tracking-wider text-emerald-300">
                              UPLOADING VIDEO {uploadPercent > 0 ? `${uploadPercent}%` : ''}
                            </span>
                            <span className="text-xs text-neutral-300 font-mono truncate max-w-xs">{uploadingFilename || cameraId}</span>
                          </div>
                          {/* Animated Progress Bar */}
                          <div className="w-60 max-w-full h-2 bg-neutral-800/90 rounded-full overflow-hidden border border-white/20 shadow-inner">
                            <div
                              className="h-full bg-gradient-to-r from-emerald-500 via-teal-400 to-sky-400 transition-all duration-150 ease-out rounded-full shadow-[0_0_10px_rgba(52,211,153,0.9)]"
                              style={{ width: `${Math.max(4, uploadPercent)}%` }}
                            />
                          </div>
                          <span className="text-[11px] text-neutral-400 font-mono">{uploadPercent}% completed</span>
                        </div>
                      )}

                      {/* Standby / Offline Fallback only if NO video source configured */}
                      {!rtspUrl.trim() && uploadingCamId !== cameraId && (
                        <div className="absolute inset-0 z-10 bg-neutral-950/95 flex flex-col items-center justify-center p-6 text-center space-y-3">
                          <Video className="w-10 h-10 text-neutral-600 opacity-60" />
                          <div className="space-y-1">
                            <p className="text-sm font-mono font-bold text-neutral-200">Camera Feed Offline</p>
                            <p className="text-xs text-neutral-400 font-mono">Upload surveillance video or connect RTSP URL for {cameraId}</p>
                          </div>
                          <div className="flex items-center gap-2.5 pt-1">
                            <label
                              onClick={(e) => e.stopPropagation()}
                              className="px-4 py-2 rounded-full bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-mono font-bold transition-all duration-200 cursor-pointer flex items-center gap-2 shadow-lg shadow-emerald-950/50 hover:scale-105"
                              title={`Upload video for ${cameraId}`}
                            >
                              <Upload className="w-4 h-4" />
                              <span>Upload Video</span>
                              <input
                                type="file"
                                accept="video/*,.mp4,.avi,.mkv,.mov,.webm,.m4v,.flv,.wmv,.ts"
                                className="hidden"
                                onChange={(e) => {
                                  const file = e.target.files?.[0];
                                  if (file) handleUploadForSpecificCamera(cameraId, file);
                                  e.target.value = '';
                                }}
                              />
                            </label>
                            <button
                              type="button"
                              onClick={(e) => {
                                const cam = cameras.find((c) => c.id === cameraId) || { id: cameraId, name: cameraName, url: rtspUrl };
                                handleOpenEditCamera(cam, e);
                              }}
                              className="px-4 py-2 rounded-full bg-neutral-800 hover:bg-neutral-700 text-neutral-200 text-xs font-mono transition-all duration-200 cursor-pointer flex items-center gap-2 border border-white/10"
                            >
                              <Settings className="w-4 h-4" />
                              <span>Config RTSP</span>
                            </button>
                          </div>
                        </div>
                      )}

                      {/* Frozen Frame Canvas */}
                      <canvas
                        ref={frozenCanvasRef}
                        className={`absolute inset-0 w-full h-full object-contain ${
                          isPaused ? 'opacity-100 z-10' : 'opacity-0 pointer-events-none -z-10'
                        }`}
                      />

                      {/* Center Hover Controls: Pause / Play on Hover & Replay when Video is over */}
                      <div className="absolute inset-0 flex items-center justify-center pointer-events-none z-20">
                        {isVideoEnded ? (
                          /* Video Ended Replay Button (No Background) */
                          <div className="pointer-events-auto flex flex-col items-center gap-1 select-none animate-fade-in">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleReplay();
                              }}
                              className="group/replay flex items-center justify-center p-2 text-white hover:text-emerald-400 transition-all duration-300 hover:scale-125 cursor-pointer drop-shadow-[0_2px_10px_rgba(0,0,0,0.9)]"
                              title="Replay Video"
                            >
                              <RotateCcw className="w-9 h-9 group-hover/replay:rotate-[-45deg] transition-transform duration-300" />
                            </button>
                            <span className="text-[11px] font-mono font-bold text-white tracking-widest uppercase drop-shadow-[0_2px_6px_rgba(0,0,0,0.95)]">
                              REPLAY
                            </span>
                          </div>
                        ) : (
                          /* Center Hover Pause / Play Glass Pill */
                          <div
                            className={`w-14 h-14 rounded-full flex items-center justify-center glass-pill bg-black/50 border border-white/25 text-white transition-all duration-300 backdrop-blur-md shadow-2xl ${
                              isPaused
                                ? 'opacity-100 scale-100'
                                : 'opacity-0 group-hover:opacity-100 scale-95 group-hover:scale-100'
                            }`}
                          >
                            {isPaused ? (
                              <Play className="w-6 h-6 text-emerald-400 fill-emerald-400 translate-x-0.5" />
                            ) : (
                              <Pause className="w-6 h-6 text-white" />
                            )}
                          </div>
                        )}
                      </div>
                    </>
                  ) : (
                    /* Clean Standby Screen with Direct Upload Video Action */
                    <div className="flex flex-col items-center justify-center text-center p-12 space-y-4 text-neutral-400 select-none">
                      <Video className="w-12 h-12 opacity-35 text-neutral-300" />
                      <div className="space-y-1">
                        <p className="text-sm font-mono font-bold text-neutral-200">Camera Feed Offline</p>
                        <p className="text-xs text-neutral-400 max-w-sm">
                          {connectionStatus === 'failed' && errorMessage
                            ? errorMessage
                            : 'Upload a surveillance video file or enter an RTSP stream URL below.'}
                        </p>
                      </div>
                      <label
                        className="px-5 py-2.5 rounded-full bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-mono font-bold transition-all duration-200 cursor-pointer flex items-center gap-2 shadow-lg shadow-emerald-950/50 hover:scale-105"
                        title={`Upload video for ${cameraId}`}
                      >
                        <Upload className="w-4 h-4" />
                        <span>Upload Video</span>
                        <input
                          type="file"
                          accept="video/*,.mp4,.avi,.mkv,.mov,.webm,.m4v,.flv,.wmv,.ts"
                          className="hidden"
                          onChange={(e) => {
                            const file = e.target.files?.[0];
                            if (file) handleUploadForSpecificCamera(cameraId, file);
                            e.target.value = '';
                          }}
                        />
                      </label>
                    </div>
                  )
                ) : (
                  /* Multi-Camera Grid View */
                  <div
                    className={`w-full h-full p-2.5 grid gap-2.5 ${
                      effectiveGrid === 2
                        ? 'grid-cols-1 md:grid-cols-2 grid-rows-1'
                        : effectiveGrid === 3
                        ? 'grid-cols-1 sm:grid-cols-2 md:grid-cols-3 grid-rows-1'
                        : effectiveGrid === 4
                        ? 'grid-cols-2 grid-rows-2'
                        : effectiveGrid <= 6
                        ? 'grid-cols-3 grid-rows-2'
                        : 'grid-cols-4 grid-rows-2'
                    }`}
                  >

                    {pageCameras.map((cam) => {
                      const isSelected = cam.id === cameraId;
                      const isCamPaused = pausedCameras[cam.id] || false;
                      const isCamUploading = uploadingCamId === cam.id;
                      const hasStreamError = streamErrors[cam.id] || false;

                      return (
                        <div
                          key={cam.id}
                          onClick={(e) => {
                            e.stopPropagation();
                            handleSelectCamera(cam);
                          }}
                          onDoubleClick={(e) => {
                            e.stopPropagation();
                            handleSelectCamera(cam);
                            setGridCount(1);
                          }}
                          className={`relative overflow-hidden rounded-xl bg-neutral-950/90 border transition-all duration-200 cursor-pointer flex items-center justify-center group/cam ${
                            isSelected
                              ? 'border-emerald-500/90 ring-1 ring-emerald-500/50 shadow-lg shadow-emerald-950/50'
                              : 'border-white/10 hover:border-white/30'
                          }`}
                        >
                          {/* Stream Image */}
                          <img
                            key={`${cam.id}-${streamKey}`}
                            src={`/api/v1/cameras/${encodeURIComponent(cam.id)}/stream?source=${encodeURIComponent(cam.url)}`}
                            alt={cam.name}
                            onError={() => {
                              if (!cam.url?.trim()) {
                                setStreamErrors((prev) => ({ ...prev, [cam.id]: true }));
                              }
                            }}
                            onLoad={() => setStreamErrors((prev) => ({ ...prev, [cam.id]: false }))}
                            className={`w-full h-full object-contain transition-opacity duration-200 ${
                              !cam.url?.trim() && hasStreamError ? 'opacity-0' : 'opacity-100'
                            }`}
                          />

                          {/* Uploading In-Progress Overlay */}
                          {isCamUploading && (
                            <div className="absolute inset-0 z-30 bg-black/85 backdrop-blur-md flex flex-col items-center justify-center gap-2 text-white animate-fade-in p-3 text-center">
                              <RefreshCw className="w-7 h-7 animate-spin text-emerald-400" />
                              <span className="text-xs font-mono font-bold text-emerald-300">
                                UPLOADING {uploadPercent > 0 ? `${uploadPercent}%` : ''}
                              </span>
                              {/* Mini Progress Bar */}
                              <div className="w-32 max-w-[80%] h-1.5 bg-neutral-800 rounded-full overflow-hidden border border-white/10">
                                <div
                                  className="h-full bg-gradient-to-r from-emerald-500 to-sky-400 transition-all duration-150 ease-out rounded-full shadow-[0_0_8px_rgba(52,211,153,0.8)]"
                                  style={{ width: `${Math.max(5, uploadPercent)}%` }}
                                />
                              </div>
                              <span className="text-[10px] text-neutral-400 font-mono truncate max-w-[140px]">{uploadingFilename || cam.id}</span>
                            </div>
                          )}

                          {/* Standby / Offline Fallback Screen only if NO stream source */}
                          {!cam.url?.trim() && !isCamUploading && (
                            <div className="absolute inset-0 z-10 bg-neutral-950/95 flex flex-col items-center justify-center p-4 text-center space-y-2.5">
                              <Video className="w-8 h-8 text-neutral-600 opacity-60" />
                              <div className="space-y-0.5">
                                <p className="text-xs font-mono font-semibold text-neutral-200">No Stream Connected</p>
                                <p className="text-[10px] text-neutral-500 font-mono">Upload surveillance video or connect RTSP</p>
                              </div>
                              <div className="flex items-center gap-2 pt-1">
                                <label
                                  onClick={(e) => e.stopPropagation()}
                                  className="px-3.5 py-1.5 rounded-full bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-mono font-bold transition-all duration-200 cursor-pointer flex items-center gap-1.5 shadow-lg shadow-emerald-950/50 hover:scale-105"
                                  title={`Upload video for ${cam.id}`}
                                >
                                  <Upload className="w-3.5 h-3.5" />
                                  <span>Upload Video</span>
                                  <input
                                    type="file"
                                    accept="video/*,.mp4,.avi,.mkv,.mov,.webm,.m4v,.flv,.wmv,.ts"
                                    className="hidden"
                                    onChange={(e) => {
                                      const file = e.target.files?.[0];
                                      if (file) handleUploadForSpecificCamera(cam.id, file);
                                      e.target.value = '';
                                    }}
                                  />
                                </label>
                                <button
                                  type="button"
                                  onClick={(e) => handleOpenEditCamera(cam, e)}
                                  className="px-3 py-1.5 rounded-full bg-neutral-800 hover:bg-neutral-700 text-neutral-200 text-xs font-mono transition-all duration-200 cursor-pointer flex items-center gap-1.5 border border-white/10"
                                  title={`Enter RTSP or device URL for ${cam.id}`}
                                >
                                  <Settings className="w-3.5 h-3.5" />
                                  <span>Config</span>
                                </button>
                              </div>
                            </div>
                          )}

                          {/* Hover Play / Pause Button in Grid Tile */}
                          {isConnected && !hasStreamError && !isCamUploading && (
                            <div className="absolute inset-0 flex items-center justify-center pointer-events-none z-20">
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleTogglePause(cam.id, cam.url);
                                }}
                                className={`pointer-events-auto p-2.5 rounded-full glass-pill bg-black/60 border border-white/25 text-white transition-all duration-200 cursor-pointer hover:scale-110 drop-shadow-xl ${
                                  isCamPaused
                                    ? 'opacity-100 scale-100'
                                    : 'opacity-0 group-hover/cam:opacity-100 scale-95 group-hover/cam:scale-100'
                                }`}
                                title={isCamPaused ? `Play ${cam.id}` : `Pause ${cam.id}`}
                              >
                                {isCamPaused ? (
                                  <Play className="w-5 h-5 text-emerald-400 fill-emerald-400 translate-x-0.5" />
                                ) : (
                                  <Pause className="w-5 h-5 text-white" />
                                )}
                              </button>
                            </div>
                          )}

                          {/* Camera Info & Status Overlay Tag (Top-Left) */}
                          <div className="absolute top-2.5 left-2.5 z-20 flex items-center gap-2 drop-shadow-[0_2px_4px_rgba(0,0,0,0.95)] select-none pointer-events-none">
                            <span className="text-[11px] font-mono font-bold text-white">{cam.id}</span>
                            <span className="text-[10px] text-neutral-300 truncate max-w-[120px]">{cam.name}</span>
                            <div className="flex items-center gap-1 ml-0.5">
                              <div className={`w-1.5 h-1.5 rounded-full ${isConnected && !isCamPaused && !hasStreamError ? 'bg-emerald-400 animate-pulse' : isCamPaused ? 'bg-amber-400' : 'bg-neutral-500'}`} />
                              <span className={`text-[10px] font-mono font-bold ${isSelected ? 'text-emerald-400' : 'text-neutral-400'}`}>
                                {isSelected ? (isCamPaused ? 'PAUSED' : (hasStreamError ? 'STANDBY' : 'ACTIVE')) : (isCamPaused ? 'PAUSED' : (hasStreamError ? 'OFFLINE' : 'FEED'))}
                              </span>
                            </div>
                          </div>

                          {/* Top-Right Quick Actions: 1-Click Upload Video & Settings for THIS Camera */}
                          <div className="absolute top-2.5 right-2.5 z-20 flex items-center gap-1.5 opacity-90 sm:opacity-0 group-hover/cam:opacity-100 transition-opacity duration-200">
                            {/* Upload Video Button for THIS Specific Camera */}
                            <label
                              onClick={(e) => e.stopPropagation()}
                              className="h-7 px-2.5 rounded-full glass-pill bg-black/75 hover:bg-emerald-600 border border-white/25 text-neutral-200 hover:text-white transition-all duration-200 cursor-pointer flex items-center gap-1 text-[11px] font-mono shadow-xl hover:scale-105 select-none"
                              title={`Upload video for ${cam.id}`}
                            >
                              <Upload className="w-3.5 h-3.5 text-emerald-400 group-hover/cam:text-white" />
                              <span className="hidden md:inline font-semibold">Upload</span>
                              <input
                                type="file"
                                accept="video/*,.mp4,.avi,.mkv,.mov,.webm,.m4v,.flv,.wmv,.ts"
                                className="hidden"
                                onChange={(e) => {
                                  const file = e.target.files?.[0];
                                  if (file) handleUploadForSpecificCamera(cam.id, file);
                                  e.target.value = '';
                                }}
                              />
                            </label>

                            {/* Configure Stream Settings Button */}
                            <button
                              type="button"
                              onClick={(e) => handleOpenEditCamera(cam, e)}
                              className="p-1.5 rounded-full glass-pill bg-black/75 hover:bg-neutral-800 border border-white/25 text-neutral-300 hover:text-white transition-all duration-200 cursor-pointer flex items-center justify-center shadow-xl hover:scale-105"
                              title={`Configure RTSP or Device for ${cam.id}`}
                            >
                              <Settings className="w-3.5 h-3.5" />
                            </button>

                            {/* Expand to Single Camera View */}
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleSelectCamera(cam);
                                setGridCount(1);
                              }}
                              className="p-1.5 rounded-full glass-pill bg-black/75 hover:bg-neutral-800 border border-white/25 text-neutral-300 hover:text-white transition-all duration-200 cursor-pointer flex items-center justify-center shadow-xl hover:scale-105"
                              title={`Expand ${cam.id}`}
                            >
                              <Maximize2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* Snapshot Notice (Toast) */}
                {snapshotNotice && (
                  <div className="absolute top-5 right-5 z-20 glass-pill bg-white text-black px-3.5 py-1.5 rounded-full text-xs font-semibold shadow-xl pointer-events-auto animate-fade-in">
                    {snapshotNotice}
                  </div>
                )}
              </div>
            </section>
          </div>

          {/* 2. Tactical 3D Digital Twin Map Glass Panel */}
          <div
            className={`flex-1 flex-col min-h-0 h-full overflow-hidden glass-panel rounded-2xl relative transition-all duration-300 ${
              workspaceMode === 'video' ? 'hidden' : 'flex'
            }`}
          >
            {/* Top Tactical Status Bar over 3D Map */}
            <div className="absolute top-4 left-4 z-20 flex items-center gap-2 pointer-events-none select-none">
              <div className="glass-pill bg-black/60 border border-white/20 px-3 py-1.5 rounded-full flex items-center gap-2 backdrop-blur-md shadow-lg">
                <div className="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)] animate-pulse" />
                <span className="text-[11px] font-mono font-bold tracking-wider text-white">3D TACTICAL TWIN</span>
                <span className="text-[10px] font-mono text-neutral-400">|</span>
                <span className="text-[10px] font-mono text-sky-400 font-semibold">{cameraId}</span>
                {detectedTargets.length > 0 && (
                  <>
                    <span className="text-[10px] font-mono text-neutral-400">|</span>
                    <span className="text-[10px] font-mono text-neutral-300">{detectedTargets.length} ACTIVE TRACKS</span>
                  </>
                )}
              </div>
            </div>

            {/* 3D Tactical Map Component */}
            <TacticalMap3D
              targets={detectedTargets}
              cameras={cameras}
              activeCameraId={cameraId}
              isConnected={isConnected}
              videoSource={rtspUrl}
              onSelectTarget={(trackId) => setSelectedTargetId(trackId)}
              selectedTargetId={selectedTargetId}
              onSelectCamera={(camId) => {
                const cam = cameras.find((c) => c.id === camId);
                if (cam) handleSelectCamera(cam);
              }}
              className="w-full h-full"
            />
          </div>
        </div>

        {/* 3. Floating Flyout Side Drawer: Target Intelligence */}
        {isTargetPanelOpen && (
          <aside className="absolute top-0 right-0 bottom-0 w-96 md:w-[420px] rounded-2xl glass-panel bg-black/80 backdrop-blur-3xl border border-white/15 shadow-[0_25px_60px_rgba(0,0,0,0.85)] z-50 flex flex-col overflow-hidden animate-slide-left min-h-0">
            {/* Feed Header with Close Button */}
            <div className="px-6 py-4 flex items-center justify-between border-b border-white/[0.08] shrink-0">
              <div className="flex items-center space-x-2">
                <Crosshair className="w-4 h-4 text-white" />
                <span className="font-semibold text-white text-xs tracking-wider uppercase">Target Intelligence</span>
                <span className="text-[11px] font-mono text-neutral-400">({detectedTargets.length} active)</span>
              </div>

              <button
                type="button"
                onClick={() => setIsTargetPanelOpen(false)}
                className="p-1.5 rounded-full bg-transparent text-neutral-400 hover:text-white hover:scale-115 hover:drop-shadow-[0_0_8px_rgba(255,255,255,0.7)] transition-all duration-200 cursor-pointer"
                title="Close Target Intelligence Panel"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Seamless Category Filters */}
            <div className="px-6 py-3 border-b border-white/[0.08] flex items-center space-x-4 text-xs shrink-0 overflow-x-auto">
              <button
                onClick={() => setTargetFilter('all')}
                className={`text-xs pb-1 transition-all duration-200 cursor-pointer border-b-2 hover:scale-105 select-none ${
                  targetFilter === 'all'
                    ? 'border-white text-white font-bold drop-shadow-[0_0_6px_rgba(255,255,255,0.6)]'
                    : 'border-transparent text-neutral-400 hover:text-white hover:font-bold hover:drop-shadow-[0_0_6px_rgba(255,255,255,0.5)]'
                }`}
              >
                All ({detectedTargets.length})
              </button>
              <button
                onClick={() => setTargetFilter('threats')}
                className={`text-xs pb-1 transition-all duration-200 cursor-pointer border-b-2 flex items-center space-x-1.5 hover:scale-105 select-none ${
                  targetFilter === 'threats'
                    ? 'border-rose-500 text-rose-300 font-bold drop-shadow-[0_0_8px_rgba(244,63,94,0.7)]'
                    : 'border-transparent text-neutral-400 hover:text-rose-300 hover:font-bold hover:drop-shadow-[0_0_6px_rgba(244,63,94,0.6)]'
                }`}
              >
                <span>Threats ({threatCount})</span>
              </button>
              <button
                onClick={() => setTargetFilter('persons')}
                className={`text-xs pb-1 transition-all duration-200 cursor-pointer border-b-2 hover:scale-105 select-none ${
                  targetFilter === 'persons'
                    ? 'border-white text-white font-bold drop-shadow-[0_0_6px_rgba(255,255,255,0.6)]'
                    : 'border-transparent text-neutral-400 hover:text-white hover:font-bold hover:drop-shadow-[0_0_6px_rgba(255,255,255,0.5)]'
                }`}
              >
                People ({personCount})
              </button>
              <button
                onClick={() => setTargetFilter('vehicles')}
                className={`text-xs pb-1 transition-all duration-200 cursor-pointer border-b-2 hover:scale-105 select-none ${
                  targetFilter === 'vehicles'
                    ? 'border-white text-white font-bold drop-shadow-[0_0_6px_rgba(255,255,255,0.6)]'
                    : 'border-transparent text-neutral-400 hover:text-white hover:font-bold hover:drop-shadow-[0_0_6px_rgba(255,255,255,0.5)]'
                }`}
              >
                Vehicles ({vehicleCount})
              </button>
            </div>

            {/* Continuous Target List Feed */}
            <div className="flex-1 px-5 py-3 space-y-3 overflow-y-auto min-h-0">
              {filteredTargets.length > 0 ? (
                filteredTargets.map((target) => {
                  const isElevated = target.threat_score >= 50;
                  const isPerson = target.object_type.toLowerCase() === 'person';
                  const isSelected = selectedTargetId === target.track_id;

                  return (
                    <div
                      key={target.track_id}
                      onClick={() => setSelectedTargetId(target.track_id)}
                      className={`p-3.5 rounded-xl transition-all duration-200 cursor-pointer ${
                        isSelected
                          ? 'glass-active-capsule text-white border-white/30 scale-[1.01]'
                          : isElevated
                          ? 'bg-rose-950/20 border border-rose-500/30 hover:border-rose-500/50 hover:scale-[1.01]'
                          : 'glass-card hover:scale-[1.01] hover:border-white/20'
                      }`}
                    >
                      <div className="flex items-start space-x-3.5">
                        {/* Avatar Thumbnail */}
                        <div className="relative w-12 h-12 rounded-lg overflow-hidden shrink-0 bg-neutral-900 flex items-center justify-center border border-white/10">
                          {target.thumbnail ? (
                            <img
                              src={target.thumbnail}
                              alt={target.track_id}
                              className="w-full h-full object-cover"
                            />
                          ) : (
                            <div className="text-neutral-600">
                              {isPerson ? <User className="w-5 h-5" /> : <Car className="w-5 h-5" />}
                            </div>
                          )}
                        </div>

                        {/* Info & Telemetry */}
                        <div className="flex-1 min-w-0 space-y-1.5">
                          <div className="flex items-center justify-between">
                            <div className="flex items-center space-x-2">
                              <span className="font-bold text-white text-xs font-mono">{target.track_id}</span>
                              <span className="text-[10px] text-neutral-400 uppercase tracking-wider">{target.object_type}</span>
                            </div>

                            <span
                              className={`text-xs font-bold font-mono ${
                                isElevated ? 'text-rose-400' : 'text-emerald-400'
                              }`}
                            >
                              {target.threat_score} PTS
                            </span>
                          </div>

                          {/* Behavior Reason Pills */}
                          <div className="flex flex-wrap gap-1.5">
                            {target.human_reasons && target.human_reasons.length > 0 ? (
                              target.human_reasons.map((r, i) => (
                                <span
                                  key={i}
                                  className={`text-[10px] ${
                                    isElevated ? 'text-rose-300' : 'text-neutral-400'
                                  }`}
                                >
                                  • {r}
                                </span>
                              ))
                            ) : (
                              <span className="text-[10px] text-neutral-500">Nominal tracking</span>
                            )}
                          </div>

                          {/* Dwell / Conf */}
                          <div className="flex items-center space-x-3 text-[10px] text-neutral-500 font-mono pt-0.5">
                            <span>{target.dwell_seconds || 0}s dwell</span>
                            <span>{((target.confidence || 0.9) * 100).toFixed(0)}% conf</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })
              ) : (
                /* Clean Minimal Empty Feed */
                <div className="h-full flex flex-col items-center justify-center text-center p-8 space-y-2.5 text-neutral-500">
                  <Crosshair className="w-7 h-7 opacity-30 text-neutral-400" />
                  <p className="text-xs text-neutral-400">
                    {isConnected ? 'Monitoring perimeter feed for targets...' : 'No active surveillance stream'}
                  </p>
                </div>
              )}
            </div>

            {/* Simple Bottom Telemetry Info */}
            <div className="px-6 py-3.5 border-t border-white/[0.08] flex items-center justify-between text-[11px] text-neutral-500 shrink-0">
              <span>Rules Engine: Active</span>
              <span className="text-neutral-400 font-mono">
                {threatCount > 0 ? `${threatCount} Threat Alert(s)` : 'Perimeter Nominal'}
              </span>
            </div>
          </aside>
        )}
      </main>

      {/* 3. Global Floating Footer: Completely Transparent (No Background, No Border) */}
      <footer className="h-10 px-4 bg-transparent z-30 shrink-0 flex items-center justify-center max-w-full select-none pointer-events-auto">
        <div className="bg-transparent px-2 py-1 flex items-center w-full max-w-4xl border-none">
          {/* Camera Dropdown, Camera View Selector, Live/Recorded Status, URL & Connect */}
          <form
            onSubmit={handleConnectStream}
            className="flex items-center gap-2.5 w-full justify-between"
          >
            {/* Camera Dropdown Selector (Symmetrical Capsule) */}
            <div className="relative shrink-0">
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setIsCameraMenuOpen((prev) => !prev);
                  setIsViewMenuOpen(false);
                }}
                className={`h-8 px-4 rounded-full text-xs font-mono transition-all duration-200 cursor-pointer flex items-center justify-center gap-2 focus:outline-none select-none ${
                  isCameraMenuOpen
                    ? 'glass-active-capsule text-white font-bold scale-105 drop-shadow-[0_0_8px_rgba(255,255,255,0.6)]'
                    : 'bg-transparent border border-transparent text-neutral-300 hover:text-white hover:font-bold hover:scale-105 hover:drop-shadow-[0_0_8px_rgba(255,255,255,0.7)]'
                }`}
                title="Select or Manage Cameras"
              >
                <span>{cameraId}</span>
                <ChevronDown className="w-3.5 h-3.5 text-neutral-400" />
              </button>

              {/* Dropdown Menu Popover */}
              {isCameraMenuOpen && (
                <div
                  onClick={(e) => e.stopPropagation()}
                  className="absolute bottom-10 left-0 z-50 w-64 glass-panel bg-neutral-950/95 border border-white/20 rounded-2xl shadow-2xl p-2 animate-in fade-in slide-in-from-bottom-2 backdrop-blur-2xl"
                >
                  <div className="max-h-52 overflow-y-auto space-y-1 my-0.5 pr-0.5 custom-scrollbar">
                    {cameras.map((cam) => {
                      const isSelected = cam.id === cameraId;
                      return (
                        <div
                          key={cam.id}
                          onClick={() => handleSelectCamera(cam)}
                          className={`group/item flex items-center justify-between px-3.5 py-1.5 rounded-full text-xs cursor-pointer transition-all duration-200 ${
                            isSelected
                              ? 'glass-active-capsule text-white font-bold'
                              : 'bg-transparent border border-transparent text-neutral-300 hover:text-white hover:font-bold hover:scale-102 hover:drop-shadow-[0_0_6px_rgba(255,255,255,0.6)]'
                          }`}
                        >
                          <div className="flex items-center gap-2 min-w-0 pr-2">
                            <span className="font-mono font-bold text-white text-[11px] shrink-0">{cam.id}</span>
                            <span className="truncate text-[11px] text-neutral-300">{cam.name}</span>
                          </div>

                          <div className="flex items-center gap-1.5 shrink-0">
                            {isSelected && <Check className="w-3.5 h-3.5 text-emerald-400 mr-0.5" />}
                            <button
                              type="button"
                              onClick={(e) => handleOpenEditCamera(cam, e)}
                              className="p-1 rounded-full opacity-0 group-hover/item:opacity-100 bg-transparent text-neutral-400 hover:text-white hover:scale-115 hover:drop-shadow-[0_0_6px_rgba(255,255,255,0.6)] transition cursor-pointer"
                              title="Edit Camera Details"
                            >
                              <Pencil className="w-3 h-3" />
                            </button>
                            {cameras.length > 1 && (
                              <button
                                type="button"
                                onClick={(e) => handleDeleteCamera(cam.id, e)}
                                className="p-1 rounded-full opacity-0 group-hover/item:opacity-100 bg-transparent text-neutral-400 hover:text-rose-300 hover:scale-115 hover:drop-shadow-[0_0_6px_rgba(244,63,94,0.7)] transition cursor-pointer"
                                title="Remove Camera"
                              >
                                <Trash2 className="w-3 h-3" />
                              </button>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  <div className="border-t border-white/10 pt-2 mt-1.5 flex items-center justify-between px-2.5">
                    <span className="text-[10px] font-mono text-neutral-400">
                      {cameras.length} {cameras.length === 1 ? 'Camera' : 'Cameras'} Total
                    </span>
                    <button
                      type="button"
                      onClick={handleOpenAddCamera}
                      className="flex items-center justify-center gap-1 h-7 px-3.5 rounded-full bg-transparent border border-transparent text-neutral-300 hover:text-white hover:font-bold hover:scale-105 hover:drop-shadow-[0_0_8px_rgba(255,255,255,0.7)] text-xs font-medium transition-all duration-200 cursor-pointer"
                    >
                      <Plus className="w-3.5 h-3.5" />
                      <span>Add</span>
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Camera View Layout Selector Button (Symmetrical Capsule) */}
            <div className="relative shrink-0">
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setIsViewMenuOpen((prev) => !prev);
                  setIsCameraMenuOpen(false);
                }}
                className={`h-8 px-4 rounded-full text-xs font-mono transition-all duration-200 cursor-pointer flex items-center justify-center gap-2 focus:outline-none select-none ${
                  isViewMenuOpen
                    ? 'glass-active-capsule text-white font-bold scale-105 drop-shadow-[0_0_8px_rgba(255,255,255,0.6)]'
                    : 'bg-transparent border border-transparent text-neutral-300 hover:text-white hover:font-bold hover:scale-105 hover:drop-shadow-[0_0_8px_rgba(255,255,255,0.7)]'
                }`}
                title="Toggle Camera View Count"
              >
                <LayoutGrid className="w-3.5 h-3.5 text-neutral-400" />
                <span className="text-[11px] font-mono">{effectiveGrid} {effectiveGrid === 1 ? 'View' : 'Views'}</span>
                <ChevronDown className="w-3 h-3 text-neutral-400" />
              </button>

              {/* View Layout Popover (Borderless, No Heading, Active Options Only) */}
              {isViewMenuOpen && (
                <div
                  onClick={(e) => e.stopPropagation()}
                  className="absolute bottom-10 left-0 z-50 w-44 glass-panel bg-neutral-950/95 border border-white/20 rounded-2xl shadow-2xl p-2 animate-in fade-in slide-in-from-bottom-2 backdrop-blur-2xl"
                >
                  <div className="space-y-1">
                    {viewOptions.map((count) => {
                      const isSelected = effectiveGrid === count;
                      return (
                        <button
                          key={count}
                          type="button"
                          onClick={() => {
                            setGridCount(count);
                            setCameraPageIndex(0);
                            setIsViewMenuOpen(false);
                            setIsPaused(false);
                            setPausedCameras({});
                            setStreamKey(Date.now());
                            for (const c of cameras) {
                              fetch(`/api/v1/cameras/${encodeURIComponent(c.id)}/resume?source=${encodeURIComponent(c.url)}`, { method: 'POST' }).catch(() => {});
                            }
                          }}
                          className={`w-full flex items-center justify-between px-3.5 py-1.5 rounded-full text-xs transition-all duration-200 cursor-pointer ${
                            isSelected
                              ? 'glass-active-capsule text-white font-bold'
                              : 'bg-transparent border border-transparent text-neutral-300 hover:text-white hover:font-bold hover:scale-102 hover:drop-shadow-[0_0_6px_rgba(255,255,255,0.6)]'
                          }`}
                        >
                          <div className="flex items-center gap-2">
                            {count === 1 && <Square className="w-3.5 h-3.5 text-neutral-400" />}
                            {count === 2 && <LayoutGrid className="w-3.5 h-3.5 text-neutral-400" />}
                            {count >= 3 && <Grid2X2 className="w-3.5 h-3.5 text-neutral-400" />}
                            <span>{count} {count === 1 ? 'Camera' : 'Cameras'}</span>
                          </div>
                          {isSelected && <Check className="w-3.5 h-3.5 text-emerald-400" />}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>

            {/* Live / Recorded Status Tag & True FPS */}
            {isConnected && (
              <div className="hidden sm:flex items-center justify-center gap-2 shrink-0 px-3 select-none">
                <span
                  className={`text-[11px] font-bold font-mono tracking-wider ${
                    rtspUrl.toLowerCase().startsWith('rtsp://') ||
                    rtspUrl.toLowerCase().startsWith('rtsps://') ||
                    rtspUrl.trim() === '0' ||
                    rtspUrl.trim() === '1'
                      ? 'text-emerald-400 drop-shadow-[0_0_6px_rgba(52,211,153,0.5)]'
                      : 'text-amber-400 drop-shadow-[0_0_6px_rgba(251,191,36,0.5)]'
                  }`}
                >
                  {rtspUrl.toLowerCase().startsWith('rtsp://') ||
                  rtspUrl.toLowerCase().startsWith('rtsps://') ||
                  rtspUrl.trim() === '0' ||
                  rtspUrl.trim() === '1'
                    ? 'LIVE'
                    : 'RECORDED'}
                </span>
                <span className="text-[11px] text-neutral-400 font-mono">
                  • {isPaused ? '0 FPS' : `${streamFps} FPS`}
                </span>
              </div>
            )}

            <div className="h-4 w-px bg-white/15 shrink-0 self-center" />

            {/* Stream URL Input */}
            <div className="flex-1 flex items-center min-w-[120px] sm:min-w-[180px] md:min-w-[280px]">
              <input
                type="text"
                value={rtspUrl}
                onChange={(e) => setRtspUrl(e.target.value)}
                placeholder="Enter stream URL or video path"
                className="w-full h-8 bg-transparent px-3 text-xs text-white placeholder-neutral-500 focus:outline-none font-mono py-0 leading-none"
              />
            </div>

            <input
              ref={fileInputRef}
              type="file"
              accept="video/*,.mp4,.avi,.mkv,.mov,.webm,.m4v,.flv,.wmv,.ts"
              onChange={handleFileUpload}
              className="hidden"
            />

            {/* Upload Button (Symmetrical Capsule) */}
            <button
              type="button"
              disabled={isUploading || isConnecting}
              onClick={() => {
                if (fileInputRef.current) fileInputRef.current.value = '';
                fileInputRef.current?.click();
              }}
              className="h-8 px-4 rounded-full bg-transparent border-none text-neutral-300 hover:text-white hover:font-bold hover:scale-105 hover:drop-shadow-[0_0_8px_rgba(255,255,255,0.7)] text-xs font-medium transition-all duration-200 cursor-pointer flex items-center justify-center gap-2 disabled:opacity-50 shrink-0 self-center leading-none select-none"
              title="Upload video"
            >
              {isUploading ? (
                <RefreshCw className="w-3.5 h-3.5 animate-spin shrink-0" />
              ) : (
                <Upload className="w-3.5 h-3.5 shrink-0" />
              )}
              <span className="hidden sm:inline text-[11px] leading-none">
                {isUploading ? (uploadPercent > 0 ? `Uploading ${uploadPercent}%` : 'Uploading...') : 'Upload'}
              </span>
            </button>

            {/* Connect / Disconnect Action Button (Transparent with Red Glow on Disconnect) */}
            {isConnected ? (
              <button
                type="button"
                onClick={handleDisconnectStream}
                className="h-8 px-4 rounded-full bg-transparent border-none text-rose-400 hover:text-rose-200 hover:font-bold hover:scale-105 hover:drop-shadow-[0_0_10px_rgba(244,63,94,0.9)] text-xs font-semibold transition-all duration-200 flex items-center justify-center gap-2 cursor-pointer shrink-0 self-center leading-none select-none"
                title="Disconnect Stream"
              >
                <Power className="w-3.5 h-3.5 shrink-0" />
                <span className="leading-none">Disconnect</span>
              </button>
            ) : (
              <button
                type="submit"
                disabled={isConnecting || isUploading || !rtspUrl.trim()}
                className="h-8 px-4 rounded-full bg-white hover:bg-neutral-100 text-black text-xs font-bold hover:scale-105 hover:drop-shadow-[0_0_10px_rgba(255,255,255,0.8)] transition-all duration-200 flex items-center justify-center gap-2 disabled:opacity-40 cursor-pointer shrink-0 self-center leading-none shadow-md select-none"
              >
                {isConnecting ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin text-black shrink-0" />
                ) : (
                  <Radio className="w-3.5 h-3.5 text-black shrink-0" />
                )}
                <span className="leading-none">Connect</span>
              </button>
            )}
          </form>
        </div>
      </footer>

      {/* Add Camera Modal with Strict Unique Validation */}
      {isAddCameraModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md animate-in fade-in"
          onClick={() => setIsAddCameraModalOpen(false)}
        >
          <div
            className="w-full max-w-md glass-panel bg-neutral-950/95 border border-white/20 rounded-2xl shadow-2xl p-6 relative animate-in zoom-in-95 backdrop-blur-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div className="flex items-center gap-2">
                <CameraIcon className="w-4 h-4 text-white" />
                <h3 className="text-sm font-semibold text-white">Add New Camera</h3>
              </div>
              <button
                type="button"
                onClick={() => setIsAddCameraModalOpen(false)}
                className="p-1 rounded-lg text-neutral-400 hover:text-white hover:bg-white/10 transition cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleAddCamera} className="space-y-4 pt-4">
              {addCamError && (
                <div className="p-3 rounded-xl bg-rose-950/80 border border-rose-500/50 text-rose-200 text-xs flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  <span className="leading-relaxed break-words">{addCamError}</span>
                </div>
              )}

              <div>
                <label className="block text-[11px] font-mono uppercase text-neutral-400 mb-1">
                  Camera ID (Auto-Generated or Custom)
                </label>
                <input
                  type="text"
                  placeholder="Enter camera ID"
                  value={newCamId}
                  onChange={(e) => {
                    setNewCamId(e.target.value.toUpperCase());
                    setAddCamError('');
                  }}
                  className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-white text-xs font-mono focus:outline-none focus:border-white/40"
                />
              </div>

              <div>
                <label className="block text-[11px] font-mono uppercase text-neutral-400 mb-1">
                  Camera Name (Unique)
                </label>
                <input
                  type="text"
                  placeholder="Enter camera name"
                  value={newCamName}
                  onChange={(e) => {
                    setNewCamName(e.target.value);
                    setAddCamError('');
                  }}
                  className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-white text-xs focus:outline-none focus:border-white/40"
                />
              </div>

              <div>
                <label className="block text-[11px] font-mono uppercase text-neutral-400 mb-1">
                  Stream URL / Video Path <span className="text-rose-400">*</span> (Unique)
                </label>
                <div className="relative flex items-center">
                  <input
                    type="text"
                    required
                    placeholder="Enter stream URL or video path"
                    value={newCamUrl}
                    onChange={(e) => {
                      setNewCamUrl(e.target.value);
                      setAddCamError('');
                    }}
                    className="w-full pl-3 pr-28 py-2 rounded-xl bg-white/5 border border-white/15 text-white text-xs font-mono focus:outline-none focus:border-white/40"
                  />
                  <input
                    ref={addCamFileInputRef}
                    type="file"
                    accept="video/*,.mp4,.avi,.mkv,.mov,.webm,.m4v,.flv,.wmv,.ts"
                    onChange={(e) => handleModalUpload(e, false)}
                    className="hidden"
                  />
                  <button
                    type="button"
                    disabled={isModalUploading}
                    onClick={() => {
                      if (addCamFileInputRef.current) addCamFileInputRef.current.value = '';
                      addCamFileInputRef.current?.click();
                    }}
                    className="absolute right-1.5 px-2.5 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-neutral-200 hover:text-white text-[11px] font-medium transition cursor-pointer flex items-center gap-1.5 shrink-0 disabled:opacity-50"
                    title="Upload video from disk"
                  >
                    {isModalUploading ? (
                      <RefreshCw className="w-3 h-3 animate-spin text-neutral-200" />
                    ) : (
                      <Upload className="w-3 h-3 text-neutral-200" />
                    )}
                    <span>{isModalUploading ? (uploadPercent > 0 ? `${uploadPercent}%` : 'Uploading...') : 'Upload'}</span>
                  </button>
                </div>
                {/* Modal Upload Progress Bar */}
                {isModalUploading && (
                  <div className="mt-2.5 w-full bg-black/60 border border-white/15 p-2.5 rounded-xl space-y-1.5 backdrop-blur-sm animate-fade-in select-none">
                    <div className="flex items-center justify-between text-[11px] font-mono font-bold text-emerald-300">
                      <span className="truncate max-w-[180px]">Uploading: {uploadingFilename || 'video'}</span>
                      <span>{uploadPercent}%</span>
                    </div>
                    <div className="w-full h-1.5 bg-neutral-800 rounded-full overflow-hidden border border-white/10">
                      <div
                        className="h-full bg-gradient-to-r from-emerald-500 to-sky-400 transition-all duration-150 ease-out rounded-full shadow-[0_0_8px_rgba(52,211,153,0.8)]"
                        style={{ width: `${Math.max(3, uploadPercent)}%` }}
                      />
                    </div>
                  </div>
                )}
                {newCamUrl && !isModalUploading && (
                  <div className="mt-2 flex items-center gap-1.5 text-[11px] font-mono text-emerald-400 bg-emerald-950/40 border border-emerald-500/30 rounded-lg px-2.5 py-1.5">
                    <Check className="w-3.5 h-3.5 shrink-0 text-emerald-400" />
                    <span className="truncate">Ready: {newCamUrl}</span>
                  </div>
                )}
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => setIsAddCameraModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-neutral-400 hover:text-white text-xs font-medium transition cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-white hover:bg-neutral-200 text-black text-xs font-semibold transition cursor-pointer shadow-lg"
                >
                  Add Camera
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Camera Modal with Strict Unique Validation */}
      {isEditCameraModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md animate-in fade-in"
          onClick={() => setIsEditCameraModalOpen(false)}
        >
          <div
            className="w-full max-w-md glass-panel bg-neutral-950/95 border border-white/20 rounded-2xl shadow-2xl p-6 relative animate-in zoom-in-95 backdrop-blur-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <div className="flex items-center gap-2">
                <Pencil className="w-4 h-4 text-white" />
                <h3 className="text-sm font-semibold text-white">Edit Camera Details</h3>
              </div>
              <button
                type="button"
                onClick={() => setIsEditCameraModalOpen(false)}
                className="p-1 rounded-lg text-neutral-400 hover:text-white hover:bg-white/10 transition cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveEditCamera} className="space-y-4 pt-4">
              {editCamError && (
                <div className="p-3 rounded-xl bg-rose-950/80 border border-rose-500/50 text-rose-200 text-xs flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  <span className="leading-relaxed break-words">{editCamError}</span>
                </div>
              )}

              <div>
                <label className="block text-[11px] font-mono uppercase text-neutral-400 mb-1">
                  Camera ID <span className="text-rose-400">*</span> (Unique)
                </label>
                <input
                  type="text"
                  required
                  placeholder="Enter camera ID"
                  value={editCamId}
                  onChange={(e) => {
                    setEditCamId(e.target.value.toUpperCase());
                    setEditCamError('');
                  }}
                  className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-white text-xs font-mono focus:outline-none focus:border-white/40"
                />
              </div>

              <div>
                <label className="block text-[11px] font-mono uppercase text-neutral-400 mb-1">
                  Camera Name
                </label>
                <input
                  type="text"
                  placeholder="Enter camera name"
                  value={editCamName}
                  onChange={(e) => {
                    setEditCamName(e.target.value);
                    setEditCamError('');
                  }}
                  className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-white text-xs focus:outline-none focus:border-white/40"
                />
              </div>

              <div>
                <label className="block text-[11px] font-mono uppercase text-neutral-400 mb-1">
                  Stream URL / Video Path <span className="text-rose-400">*</span>
                </label>
                <div className="relative flex items-center">
                  <input
                    type="text"
                    required
                    placeholder="Enter stream URL or video path"
                    value={editCamUrl}
                    onChange={(e) => {
                      setEditCamUrl(e.target.value);
                      setEditCamError('');
                    }}
                    className="w-full pl-3 pr-28 py-2 rounded-xl bg-white/5 border border-white/15 text-white text-xs font-mono focus:outline-none focus:border-white/40"
                  />
                  <input
                    ref={editCamFileInputRef}
                    type="file"
                    accept="video/*,.mp4,.avi,.mkv,.mov,.webm,.m4v,.flv,.wmv,.ts"
                    onChange={(e) => handleModalUpload(e, true)}
                    className="hidden"
                  />
                  <button
                    type="button"
                    disabled={isModalUploading}
                    onClick={() => {
                      if (editCamFileInputRef.current) editCamFileInputRef.current.value = '';
                      editCamFileInputRef.current?.click();
                    }}
                    className="absolute right-1.5 px-2.5 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-neutral-200 hover:text-white text-[11px] font-medium transition cursor-pointer flex items-center gap-1.5 shrink-0 disabled:opacity-50"
                    title="Upload video from disk"
                  >
                    {isModalUploading ? (
                      <RefreshCw className="w-3 h-3 animate-spin text-neutral-200" />
                    ) : (
                      <Upload className="w-3 h-3 text-neutral-200" />
                    )}
                    <span>{isModalUploading ? (uploadPercent > 0 ? `${uploadPercent}%` : 'Uploading...') : 'Upload'}</span>
                  </button>
                </div>
                {/* Modal Upload Progress Bar */}
                {isModalUploading && (
                  <div className="mt-2.5 w-full bg-black/60 border border-white/15 p-2.5 rounded-xl space-y-1.5 backdrop-blur-sm animate-fade-in select-none">
                    <div className="flex items-center justify-between text-[11px] font-mono font-bold text-emerald-300">
                      <span className="truncate max-w-[180px]">Uploading: {uploadingFilename || 'video'}</span>
                      <span>{uploadPercent}%</span>
                    </div>
                    <div className="w-full h-1.5 bg-neutral-800 rounded-full overflow-hidden border border-white/10">
                      <div
                        className="h-full bg-gradient-to-r from-emerald-500 to-sky-400 transition-all duration-150 ease-out rounded-full shadow-[0_0_8px_rgba(52,211,153,0.8)]"
                        style={{ width: `${Math.max(3, uploadPercent)}%` }}
                      />
                    </div>
                  </div>
                )}
                {editCamUrl && !isModalUploading && (
                  <div className="mt-2 flex items-center gap-1.5 text-[11px] font-mono text-emerald-400 bg-emerald-950/40 border border-emerald-500/30 rounded-lg px-2.5 py-1.5">
                    <Check className="w-3.5 h-3.5 shrink-0 text-emerald-400" />
                    <span className="truncate">Ready: {editCamUrl}</span>
                  </div>
                )}
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => setIsEditCameraModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-neutral-400 hover:text-white text-xs font-medium transition cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-white hover:bg-neutral-200 text-black text-xs font-semibold transition cursor-pointer shadow-lg"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};

