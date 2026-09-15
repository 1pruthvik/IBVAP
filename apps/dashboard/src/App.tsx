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
} from 'lucide-react';
import { ThreatEvent } from './types/threat';
import { Camera } from './types/camera';
import {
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
import { TacticalMap3D } from './components/Border3D/TacticalMap3D';
import { CameraLensIntro } from './components/CameraLensIntro';
import cctvLensStaticBg from './assets/cctv_lens_intro.jpg';

export interface DetectedTarget {
  event_id?: string;
  camera_id: string;
  track_id: string;
  object_type: string;
  bbox: [number, number, number, number];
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
  // Intro screen state
  const [showIntro, setShowIntro] = useState<boolean>(true);

  // Stream connection states
  const [cameraId, setCameraId] = useState<string>('CAM-01');
  const [cameraName, setCameraName] = useState<string>('Main Perimeter');
  const [rtspUrl, setRtspUrl] = useState<string>(() => {
    return localStorage.getItem('ibvap_video_link') || '';
  });
  const [isConnected, setIsConnected] = useState<boolean>(false);
  const [isConnecting, setIsConnecting] = useState<boolean>(false);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [connectionStatus, setConnectionStatus] = useState<'idle' | 'probing' | 'connected' | 'failed'>('idle');
  const [statusMessage, setStatusMessage] = useState<string>('');
  const [errorMessage, setErrorMessage] = useState<string>('');
  const [streamResolution, setStreamResolution] = useState<string>('');
  const [streamKey, setStreamKey] = useState<number>(Date.now());
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);

  // Playback & Video Controls State
  const [isPaused, setIsPaused] = useState<boolean>(false);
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

  // Silky smooth 60 FPS timeline interpolation without interval clashing/jitter
  useEffect(() => {
    let animId: number;
    const updateFrame = () => {
      if (isConnected && !isUserScrubbingRef.current) {
        const sync = serverSyncRef.current;
        if (isPaused) {
          setPlaybackTime(sync.serverPos);
        } else {
          const deltaSec = (performance.now() - sync.localTimestamp) / 1000;
          const projected = sync.serverPos + deltaSec * playbackSpeed;
          const maxDur = playbackDuration > 0 ? playbackDuration : 180;
          const bounded = Math.min(maxDur, Math.max(0, projected));
          setPlaybackTime(bounded);
        }
      }
      animId = requestAnimationFrame(updateFrame);
    };
    animId = requestAnimationFrame(updateFrame);
    return () => cancelAnimationFrame(animId);
  }, [isConnected, isPaused, playbackSpeed, playbackDuration]);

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

  // Initial setup: connect WebSocket
  useEffect(() => {
    wsClient.connect();
    const unsubscribe = wsClient.subscribe((event: any) => {
      if (!event || !isConnectedRef.current) return;
      if (event.camera_id || event.track_id) {
        setActiveThreat(event);
      }
      if (event.targets && Array.isArray(event.targets)) {
        setDetectedTargets(event.targets);
      } else if (event.track_id && event.threat_score !== undefined) {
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
    });

    return () => {
      unsubscribe();
    };
  }, []);

  // Periodic polling for detected targets, snapshots, and true video playback telemetry
  useEffect(() => {
    if (!isConnected) return;
    const interval = setInterval(async () => {
      try {
        const res = await fetch(`/api/v1/cameras/${cameraId}/targets?source=${encodeURIComponent(rtspUrl)}`);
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
    }, 180);

    return () => clearInterval(interval);
  }, [isConnected, cameraId, rtspUrl]);

  const probeAndConnect = async (sourceToTest: string, camId = cameraId, name = cameraName): Promise<boolean> => {
    const cleanSource = sourceToTest.trim();
    if (!cleanSource) {
      setErrorMessage('Please enter a valid video link or upload a video file.');
      setConnectionStatus('failed');
      return false;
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

        const payload: Partial<Camera> = {
          camera_id: camId.trim().toUpperCase() || 'CAM-01',
          name: name.trim() || 'Surveillance Feed',
          source: cleanSource,
          fps: 25,
          status: 'online',
        };
        saveCamera(payload).catch(console.error);
        return true;
      } else {
        setConnectionStatus('failed');
        setIsConnected(false);
        setErrorMessage(
          probeRes.error ||
            `Unable to connect to '${cleanSource}'. Please verify the stream link or file.`
        );
        setStatusMessage('');
        return false;
      }
    } catch (err: any) {
      setConnectionStatus('failed');
      setIsConnected(false);
      setErrorMessage(err?.message || `Connection error for '${cleanSource}'.`);
      setStatusMessage('');
      return false;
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
      await fetch(`/api/v1/cameras/${currentCam}/stop?source=${encodeURIComponent(currentSource)}`, {
        method: 'POST',
      });
    } catch (err) {
      // Background stop request
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setIsUploading(true);
    setStatusMessage(`Uploading '${file.name}'...`);
    setConnectionStatus('probing');
    setErrorMessage('');

    try {
      const res = await uploadVideoFile(file);
      if (res.success && res.source) {
        setRtspUrl(res.source);
        localStorage.setItem('ibvap_video_link', res.source);
        await probeAndConnect(res.source);
      } else {
        setConnectionStatus('failed');
        setErrorMessage(res.error || 'Failed to upload video file.');
      }
    } catch (err: any) {
      setConnectionStatus('failed');
      setErrorMessage(err?.message || 'Error uploading video.');
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleTogglePause = async () => {
    if (!isConnected) return;
    if (isVideoEnded) {
      handleReplay();
      return;
    }
    if (!isPaused) {
      if (liveImgRef.current && frozenCanvasRef.current) {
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
      setIsPaused(true);
      try {
        await fetch(`/api/v1/cameras/${cameraId}/pause?source=${encodeURIComponent(rtspUrl)}`, { method: 'POST' });
      } catch (err) {
        console.error('Pause request error:', err);
      }
    } else {
      setIsPaused(false);
      setStreamKey(Date.now());
      try {
        await fetch(`/api/v1/cameras/${cameraId}/resume?source=${encodeURIComponent(rtspUrl)}`, { method: 'POST' });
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
      await fetch(`/api/v1/cameras/${cameraId}/step?source=${encodeURIComponent(rtspUrl)}`, { method: 'POST' });
      const res = await fetch(`/api/v1/cameras/${cameraId}/snapshot?source=${encodeURIComponent(rtspUrl)}&t=${Date.now()}`);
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
      const res = await fetch(`/api/v1/cameras/${cameraId}/snapshot?source=${encodeURIComponent(rtspUrl)}&t=${Date.now()}`);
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
                    ? 'scale-[1.10] text-white font-semibold drop-shadow-[0_2px_8px_rgba(255,255,255,0.25)]'
                    : 'scale-100 text-neutral-400 hover:text-neutral-200 opacity-80 hover:opacity-100'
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
                    ? 'scale-[1.10] text-white font-semibold drop-shadow-[0_2px_8px_rgba(255,255,255,0.25)]'
                    : 'scale-100 text-neutral-400 hover:text-neutral-200 opacity-80 hover:opacity-100'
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
                    ? 'scale-[1.10] text-white font-semibold drop-shadow-[0_2px_8px_rgba(255,255,255,0.25)]'
                    : 'scale-100 text-neutral-400 hover:text-neutral-200 opacity-80 hover:opacity-100'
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
            className={`h-8 px-3 rounded-full text-xs font-medium transition-all duration-300 cursor-pointer flex items-center gap-2 select-none ${
              isTargetPanelOpen
                ? 'bg-transparent border border-white/25 shadow-[0_4px_16px_rgba(0,0,0,0.65),0_1px_4px_rgba(0,0,0,0.5),inset_0_1.5px_2px_rgba(255,255,255,0.35),inset_0_-1.5px_2px_rgba(0,0,0,0.4)] text-white scale-105'
                : 'text-neutral-400 hover:text-white hover:bg-white/[0.06]'
            }`}
            title="Toggle Target Intelligence side panel"
          >
            <Crosshair className="w-3.5 h-3.5 shrink-0" />
            <span>Targets</span>
            <span
              className={`min-w-[18px] h-[18px] px-1 rounded-full text-[10px] font-mono font-bold flex items-center justify-center tabular-nums leading-none shrink-0 ${
                threatCount > 0 ? 'bg-rose-500 text-white animate-pulse' : 'bg-white/15 text-neutral-300'
              }`}
            >
              {detectedTargets.length}
            </span>
          </button>

          {/* Global Security / Threat Status (Symmetrical Pill) */}
          <div className="h-8 px-3 rounded-full flex items-center gap-2 text-xs select-none">
            {threatCount > 0 ? (
              <div className="flex items-center gap-2 text-rose-400 font-semibold whitespace-nowrap">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 animate-pulse" />
                <span>{threatCount > 1 ? 'Threats' : 'Threat'}</span>
                <span className="min-w-[18px] h-[18px] px-1 rounded-full text-[10px] font-mono font-bold flex items-center justify-center tabular-nums leading-none bg-rose-500/25 text-rose-200 border border-rose-500/40 shrink-0">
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
        <div className="fixed top-20 left-1/2 -translate-x-1/2 z-50 max-w-lg glass-panel bg-rose-950/80 border-rose-500/50 text-rose-200 px-5 py-3 rounded-2xl shadow-2xl flex items-center gap-3 text-xs animate-in fade-in slide-in-from-top-3">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
          <div className="flex-1 min-w-0">
            <span className="font-semibold text-rose-300 mr-1.5">Connection Failed:</span>
            <span className="text-rose-200/90 truncate">{errorMessage}</span>
          </div>
          <button
            type="button"
            onClick={() => setConnectionStatus('idle')}
            className="p-1 rounded-md hover:bg-rose-900/40 text-rose-400 hover:text-rose-200 transition cursor-pointer shrink-0"
            title="Dismiss"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {connectionStatus === 'probing' && (
        <div className="fixed top-20 left-1/2 -translate-x-1/2 z-50 max-w-lg glass-panel px-5 py-3 rounded-2xl shadow-2xl flex items-center gap-3 text-xs animate-in fade-in slide-in-from-top-3">
          <RefreshCw className="w-4 h-4 animate-spin text-neutral-300 shrink-0" />
          <span className="truncate">Testing connection to <span className="font-mono text-white">{rtspUrl}</span>...</span>
        </div>
      )}

      {/* 2. Main Workspace: Horizontally Symmetrical Floating Glass Panels */}
      <main className="flex-1 relative flex min-h-0 overflow-hidden bg-transparent z-10 w-full">
        <div className="flex-1 flex flex-col lg:flex-row gap-3.5 min-h-0 w-full h-full">
          {/* 1. Live Video Viewport Glass Panel */}
          {(workspaceMode === 'split' || workspaceMode === 'video') && (
            <section
              ref={videoContainerRef}
              onClick={handleVideoClick}
              className={`flex flex-col relative overflow-hidden glass-panel rounded-2xl min-h-0 group ${
                workspaceMode === 'split' ? 'flex-1' : 'w-full h-full'
              } ${isConnected ? 'cursor-pointer select-none' : ''}`}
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

              {/* Edge-to-Edge Video Surface */}
              <div className="relative flex-1 w-full h-full flex items-center justify-center overflow-hidden">
                {isConnected ? (
                  <>
                    {/* Continuous Real-time Video Stream */}
                    <img
                      ref={liveImgRef}
                      key={streamKey}
                      src={`/api/v1/cameras/${cameraId}/stream?source=${encodeURIComponent(rtspUrl)}`}
                      alt={`Live stream ${cameraId}`}
                      crossOrigin="anonymous"
                      className={`absolute inset-0 w-full h-full object-contain ${
                        isPaused ? 'opacity-0 pointer-events-none' : 'opacity-100'
                      } z-0`}
                    />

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
                  /* Clean Minimal Standby Screen */
                  <div className="flex flex-col items-center justify-center text-center p-12 space-y-3 text-neutral-500">
                    <Video className="w-10 h-10 opacity-30 text-neutral-400" />
                    <p className="text-xs text-neutral-400 max-w-sm">
                      {connectionStatus === 'failed'
                        ? errorMessage
                        : 'Enter RTSP stream URL or type 0 for webcam and click Connect'}
                    </p>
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
          )}

          {/* 2. Real-Time 3D Tactical Map Glass Panel (Symmetrical to Live Video) */}
          {(workspaceMode === 'split' || workspaceMode === '3d') && (
            <section
              className={`flex flex-col relative overflow-hidden glass-panel rounded-2xl min-h-0 ${
                workspaceMode === 'split' ? 'flex-1' : 'w-full h-full'
              }`}
            >
              <TacticalMap3D
                isConnected={isConnected}
                videoSource={rtspUrl}
                targets={isConnected ? detectedTargets : []}
                activeCameraId={cameraId}
                selectedTargetId={selectedTargetId}
                onSelectTarget={(id) => setSelectedTargetId(id)}
                className="w-full h-full"
              />
            </section>
          )}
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
                className="p-1.5 rounded-lg hover:bg-white/10 text-neutral-400 hover:text-white transition cursor-pointer"
                title="Close Target Intelligence Panel"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Seamless Category Filters */}
            <div className="px-6 py-3 border-b border-white/[0.08] flex items-center space-x-3 text-xs shrink-0 overflow-x-auto">
              <button
                onClick={() => setTargetFilter('all')}
                className={`text-xs pb-1 transition cursor-pointer border-b-2 ${
                  targetFilter === 'all'
                    ? 'border-white text-white font-semibold'
                    : 'border-transparent text-neutral-500 hover:text-neutral-300'
                }`}
              >
                All ({detectedTargets.length})
              </button>
              <button
                onClick={() => setTargetFilter('threats')}
                className={`text-xs pb-1 transition cursor-pointer border-b-2 flex items-center space-x-1.5 ${
                  targetFilter === 'threats'
                    ? 'border-rose-500 text-rose-300 font-semibold'
                    : 'border-transparent text-neutral-500 hover:text-rose-400'
                }`}
              >
                <span>Threats ({threatCount})</span>
              </button>
              <button
                onClick={() => setTargetFilter('persons')}
                className={`text-xs pb-1 transition cursor-pointer border-b-2 ${
                  targetFilter === 'persons'
                    ? 'border-white text-white font-semibold'
                    : 'border-transparent text-neutral-500 hover:text-neutral-300'
                }`}
              >
                People ({personCount})
              </button>
              <button
                onClick={() => setTargetFilter('vehicles')}
                className={`text-xs pb-1 transition cursor-pointer border-b-2 ${
                  targetFilter === 'vehicles'
                    ? 'border-white text-white font-semibold'
                    : 'border-transparent text-neutral-500 hover:text-neutral-300'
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

                  return (
                    <div
                      key={target.track_id}
                      onClick={() => setSelectedTargetId(target.track_id)}
                      className={`p-3.5 rounded-xl transition cursor-pointer glass-card ${
                        isElevated
                          ? 'bg-rose-950/25 hover:bg-rose-950/40 border-rose-500/30'
                          : 'hover:bg-white/[0.08]'
                      } ${selectedTargetId === target.track_id ? 'bg-white/[0.12] border-white/25' : ''}`}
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
          {/* Camera Info Tag, Live/Recorded Status Text (No Box/Border), True FPS, URL & Upload */}
          <form
            onSubmit={handleConnectStream}
            className="flex items-center gap-3 w-full justify-between"
          >
            {/* Camera Tag */}
            <div className="flex items-center shrink-0">
              <input
                type="text"
                value={cameraId}
                onChange={(e) => setCameraId(e.target.value.toUpperCase())}
                placeholder="CAM-01"
                className="w-14 h-7 bg-transparent text-xs text-white placeholder-neutral-500 font-mono font-bold focus:outline-none py-0 leading-none"
              />
            </div>

            {/* Live / Recorded Status Tag (Text Only, No Border, No Background) & True FPS */}
            {isConnected && (
              <div className="flex items-center gap-1.5 shrink-0">
                <span
                  className={`text-[11px] font-bold font-mono tracking-wider ${
                    rtspUrl.toLowerCase().startsWith('rtsp://') ||
                    rtspUrl.toLowerCase().startsWith('rtsps://') ||
                    rtspUrl.trim() === '0' ||
                    rtspUrl.trim() === '1'
                      ? 'text-emerald-400'
                      : 'text-amber-400'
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
            <div className="flex-1 flex items-center min-w-[140px] sm:min-w-[200px] md:min-w-[320px]">
              <input
                type="text"
                value={rtspUrl}
                onChange={(e) => setRtspUrl(e.target.value)}
                placeholder="RTSP URL, video link, or 0 for webcam"
                className="w-full h-7 bg-transparent px-1 text-xs text-white placeholder-neutral-500 focus:outline-none font-mono py-0 leading-none"
              />
            </div>

            <input
              ref={fileInputRef}
              type="file"
              accept="video/mp4,video/avi,video/mkv,video/mov,video/webm"
              onChange={handleFileUpload}
              className="hidden"
            />

            {/* Upload Button */}
            <button
              type="button"
              disabled={isUploading || isConnecting}
              onClick={() => fileInputRef.current?.click()}
              className="h-7 px-2.5 rounded-full hover:bg-white/10 text-neutral-400 hover:text-white text-xs font-medium transition cursor-pointer flex items-center justify-center gap-1.5 disabled:opacity-50 shrink-0 self-center leading-none"
              title="Upload video"
            >
              {isUploading ? (
                <RefreshCw className="w-3.5 h-3.5 animate-spin shrink-0" />
              ) : (
                <Upload className="w-3.5 h-3.5 shrink-0" />
              )}
              <span className="hidden sm:inline text-[11px] leading-none">Upload</span>
            </button>

            {/* Connect / Disconnect Action Button */}
            {isConnected ? (
              <button
                type="button"
                onClick={handleDisconnectStream}
                className="h-7 px-3.5 rounded-full bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 hover:text-rose-200 border border-rose-500/30 text-xs font-medium transition flex items-center justify-center gap-1.5 cursor-pointer shrink-0 self-center leading-none"
                title="Disconnect Stream"
              >
                <Power className="w-3.5 h-3.5 shrink-0" />
                <span className="leading-none">Disconnect</span>
              </button>
            ) : (
              <button
                type="submit"
                disabled={isConnecting || isUploading || !rtspUrl.trim()}
                className="h-7 px-3.5 rounded-full bg-white hover:bg-neutral-200 text-black text-xs font-semibold transition flex items-center justify-center gap-1.5 disabled:opacity-40 cursor-pointer shrink-0 self-center leading-none shadow-md"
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
    </div>
  );
};

