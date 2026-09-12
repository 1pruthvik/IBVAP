import React, { useEffect, useState, useRef } from 'react';
import {
  Shield,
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
import { saveCamera, probeStream, uploadVideoFile } from './services/api';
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
  const [showAiOverlay, setShowAiOverlay] = useState<boolean>(true);
  const [fitMode, setFitMode] = useState<'contain' | 'cover'>('contain');
  const [snapshotNotice, setSnapshotNotice] = useState<string>('');
  const [workspaceMode, setWorkspaceMode] = useState<'split' | 'video' | '3d'>('split');
  const [isTargetPanelOpen, setIsTargetPanelOpen] = useState<boolean>(false);
  const liveImgRef = useRef<HTMLImageElement>(null);
  const frozenCanvasRef = useRef<HTMLCanvasElement>(null);
  const videoContainerRef = useRef<HTMLDivElement>(null);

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

  // Periodic polling for detected targets and snapshots (fast fallback)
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
        setStreamResolution(probeRes.resolution || '1080p');
        setStatusMessage(probeRes.message || `Connected (${probeRes.resolution || 'Active'}).`);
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
      try {
        await fetch(`/api/v1/cameras/${cameraId}/resume?source=${encodeURIComponent(rtspUrl)}`, { method: 'POST' });
      } catch (err) {
        console.error('Resume request error:', err);
      }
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

  const handleRestartStream = () => {
    setIsPaused(false);
    fetch(`/api/v1/cameras/${cameraId}/restart?source=${encodeURIComponent(rtspUrl)}`, { method: 'POST' }).catch(() => {});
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
    <div className="h-screen w-screen overflow-hidden bg-black text-neutral-100 flex flex-col antialiased selection:bg-neutral-800 selection:text-white relative">
      {/* Static Lens Structure Dashboard Background */}
      <div className="absolute inset-0 pointer-events-none flex items-center justify-center overflow-hidden z-0 opacity-60">
        <div className="w-[180vmin] h-[180vmin] flex items-center justify-center">
          <img
            src={cctvLensStaticBg}
            alt="Dashboard Lens Structure"
            className="w-full h-full object-contain pointer-events-none brightness-[0.85] contrast-[1.15]"
          />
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

      {/* 1. Unified Seamless Top Bar (Brand + Global Status & View Switcher) */}
      <header className="px-6 py-3 shrink-0 flex items-center justify-between border-b border-white/[0.08] bg-black/90 backdrop-blur-md z-50">
        {/* Brand */}
        <div className="flex items-center space-x-3 shrink-0">
          <Shield className="w-5 h-5 text-white" />
          <div className="flex items-baseline space-x-2">
            <span className="font-bold tracking-wider text-white text-base">IBVAP</span>
            <span className="text-[11px] text-neutral-500 font-mono tracking-widest uppercase hidden lg:inline">
              Surveillance
            </span>
          </div>
        </div>

        {/* Right Section: Viewport Controls, Target Panel & Status */}
        <div className="flex items-center gap-3 shrink-0">
          {/* Viewport Mode Switcher */}
          <div className="flex items-center gap-0.5 text-xs text-neutral-400">
            <button
              type="button"
              onClick={() => setWorkspaceMode('split')}
              className={`h-8 px-3 rounded-full font-medium transition cursor-pointer flex items-center gap-1.5 ${
                workspaceMode === 'split'
                  ? 'bg-white text-black font-semibold shadow-sm'
                  : 'hover:text-white hover:bg-white/[0.06]'
              }`}
              title="Split Video & 3D Tactical Map"
            >
              <LayoutGrid className="w-3.5 h-3.5" />
              <span className="hidden 2xl:inline">Split View</span>
            </button>

            <button
              type="button"
              onClick={() => setWorkspaceMode('video')}
              className={`h-8 px-3 rounded-full font-medium transition cursor-pointer flex items-center gap-1.5 ${
                workspaceMode === 'video'
                  ? 'bg-white text-black font-semibold shadow-sm'
                  : 'hover:text-white hover:bg-white/[0.06]'
              }`}
              title="Full Video Viewport"
            >
              <Video className="w-3.5 h-3.5" />
              <span className="hidden 2xl:inline">Live Video</span>
            </button>

            <button
              type="button"
              onClick={() => setWorkspaceMode('3d')}
              className={`h-8 px-3 rounded-full font-medium transition cursor-pointer flex items-center gap-1.5 ${
                workspaceMode === '3d'
                  ? 'bg-white text-black font-semibold shadow-sm'
                  : 'hover:text-white hover:bg-white/[0.06]'
              }`}
              title="Full 3D Tactical Map"
            >
              <Compass className="w-3.5 h-3.5" />
              <span className="hidden 2xl:inline">3D Map</span>
            </button>
          </div>

          <div className="h-4 w-px bg-white/10 shrink-0" />

          {/* Target Intelligence Flyout Toggle Button */}
          <button
            type="button"
            onClick={() => setIsTargetPanelOpen(!isTargetPanelOpen)}
            className={`h-8 px-3 rounded-full text-xs font-medium transition cursor-pointer flex items-center gap-2 shrink-0 ${
              isTargetPanelOpen
                ? 'bg-white text-black font-semibold shadow-sm'
                : 'hover:bg-white/[0.06] text-neutral-300 hover:text-white'
            }`}
            title="Toggle Target Intelligence side panel"
          >
            <Crosshair className="w-3.5 h-3.5" />
            <span>Targets</span>
            <span
              className={`w-5 h-5 rounded-full text-[10px] font-mono font-bold flex items-center justify-center tabular-nums leading-none ${
                threatCount > 0 ? 'bg-rose-500 text-white animate-pulse' : 'bg-white/20 text-neutral-300'
              }`}
            >
              {detectedTargets.length}
            </span>
          </button>

          <div className="h-4 w-px bg-white/10 shrink-0" />

          {/* Global Security Status - Zero Layout Shift Fixed Slot */}
          <div className="w-24 flex items-center justify-start text-xs shrink-0 select-none">
            {threatCount > 0 ? (
              <div className="flex items-center gap-1.5 text-rose-400 font-semibold animate-pulse whitespace-nowrap">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                <span className="tabular-nums">{threatCount} {threatCount > 1 ? 'THREATS' : 'THREAT'}</span>
              </div>
            ) : (
              <div className="flex items-center gap-2 text-neutral-300 whitespace-nowrap">
                <span className="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.5)] shrink-0" />
                <span className="font-medium tracking-wide">SECURE</span>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Floating Middle-Top Notification Popup */}
      {connectionStatus === 'failed' && (
        <div className="fixed top-16 left-1/2 -translate-x-1/2 z-50 max-w-lg bg-black/90 backdrop-blur-xl border border-rose-500/50 text-rose-200 px-4 py-2.5 rounded-xl shadow-2xl flex items-center gap-3 text-xs animate-in fade-in slide-in-from-top-3">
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
        <div className="fixed top-16 left-1/2 -translate-x-1/2 z-50 max-w-lg bg-black/90 backdrop-blur-xl border border-white/20 text-neutral-200 px-4 py-2.5 rounded-xl shadow-2xl flex items-center gap-3 text-xs animate-in fade-in slide-in-from-top-3">
          <RefreshCw className="w-4 h-4 animate-spin text-sky-400 shrink-0" />
          <span className="truncate">Testing connection to <span className="font-mono text-white">{rtspUrl}</span>...</span>
        </div>
      )}

      {/* 2. Free-Flowing Main Workspace */}
      <main className="flex-1 relative flex min-h-0 overflow-hidden bg-transparent z-10">
        {/* Center Dynamic Surveillance & Tactical Viewports (Full Width, Zero Squeezing) */}
        <div className="flex-1 flex flex-col xl:flex-row min-h-0 overflow-hidden w-full h-full">
          {/* 1. Live Video Viewport (Visible in 'split' or 'video' mode) */}
          {(workspaceMode === 'split' || workspaceMode === 'video') && (
            <section
              ref={videoContainerRef}
              className={`flex flex-col relative overflow-hidden bg-black/40 backdrop-blur-[1px] min-h-0 ${
                workspaceMode === 'split' ? 'flex-1 border-b xl:border-b-0 xl:border-r border-white/[0.06]' : 'flex-1'
              }`}
            >
              {/* Main Video Surface */}
              <div className="relative flex-1 flex items-center justify-center overflow-hidden">
                {isConnected ? (
                  <>
                    {/* Continuous Real-time Video Stream */}
                    <img
                      ref={liveImgRef}
                      key={streamKey}
                      src={`/api/v1/cameras/${cameraId}/stream?source=${encodeURIComponent(rtspUrl)}`}
                      alt={`Live stream ${cameraId}`}
                      crossOrigin="anonymous"
                      className={`absolute inset-0 w-full h-full ${fitMode === 'cover' ? 'object-cover' : 'object-contain'} ${
                        isPaused ? 'opacity-0 pointer-events-none' : 'opacity-100'
                      } z-0`}
                    />

                    {/* Frozen Frame Canvas */}
                    <canvas
                      ref={frozenCanvasRef}
                      className={`absolute inset-0 w-full h-full ${fitMode === 'cover' ? 'object-cover' : 'object-contain'} ${
                        isPaused ? 'opacity-100 z-10' : 'opacity-0 pointer-events-none -z-10'
                      }`}
                    />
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

                {/* Top Floating Telemetry Overlay (Transparent) */}
                <div className="absolute top-5 left-6 right-6 flex items-center justify-between pointer-events-none z-20">
                  <div className="flex items-center space-x-3">
                    <span className="font-bold text-white text-sm tracking-wider font-mono drop-shadow">
                      {cameraId}
                    </span>
                    {isConnected && (
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-bold font-mono ${
                          isPaused ? 'bg-amber-950/80 text-amber-300' : 'bg-emerald-950/80 text-emerald-300'
                        }`}
                      >
                        {isPaused ? 'PAUSED' : 'LIVE'}
                      </span>
                    )}
                    {isConnected && (
                      <span className="text-xs text-neutral-400 drop-shadow font-mono hidden sm:inline">
                        {streamResolution || '1080p'} • {isPaused ? '0 FPS' : '60 FPS'}
                      </span>
                    )}
                  </div>

                  {snapshotNotice && (
                    <div className="bg-white text-black px-3 py-1 rounded text-xs font-semibold shadow-lg pointer-events-auto animate-fade-in">
                      {snapshotNotice}
                    </div>
                  )}
                </div>

                {/* Bottom Floating Controls (Stream Command Bar + Playback Controls Side-by-Side) */}
                <div className="absolute bottom-6 left-1/2 -translate-x-1/2 flex items-center gap-2.5 z-30 max-w-[95%] w-auto select-none pointer-events-auto">
                  {/* Stream Command Pill */}
                  <form
                    onSubmit={handleConnectStream}
                    className="h-9 bg-black/85 backdrop-blur-xl border border-white/10 hover:border-white/20 focus-within:border-white/30 rounded-full px-3 flex items-center gap-2.5 shadow-2xl transition"
                  >
                    {/* Camera Tag */}
                    <div className="flex items-center shrink-0">
                      <input
                        type="text"
                        value={cameraId}
                        onChange={(e) => setCameraId(e.target.value.toUpperCase())}
                        placeholder="CAM-01"
                        className="w-14 h-7 bg-transparent text-xs text-white placeholder-neutral-500 font-mono font-semibold focus:outline-none py-0 leading-none"
                      />
                    </div>

                    <div className="h-4 w-px bg-white/15 shrink-0 self-center" />

                    {/* Stream URL Input */}
                    <div className="flex-1 flex items-center min-w-[170px] sm:min-w-[220px] md:min-w-[280px]">
                      <input
                        type="text"
                        value={rtspUrl}
                        onChange={(e) => setRtspUrl(e.target.value)}
                        placeholder="RTSP URL, video file, or 0 for webcam"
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
                      title="Upload video file"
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
                        className="h-7 px-3 rounded-full bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 hover:text-rose-200 text-xs font-medium transition flex items-center justify-center gap-1.5 cursor-pointer shrink-0 self-center leading-none"
                        title="Disconnect Stream"
                      >
                        <Power className="w-3.5 h-3.5 shrink-0" />
                        <span className="leading-none">Disconnect</span>
                      </button>
                    ) : (
                      <button
                        type="submit"
                        disabled={isConnecting || isUploading || !rtspUrl.trim()}
                        className="h-7 px-3.5 rounded-full bg-white hover:bg-neutral-200 text-black text-xs font-semibold transition flex items-center justify-center gap-1.5 disabled:opacity-40 cursor-pointer shrink-0 self-center leading-none"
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

                  {/* Playback Controls Pill (Beside Stream Form when Connected) */}
                  {isConnected && (
                    <div className="h-9 bg-black/85 backdrop-blur-xl border border-white/10 rounded-full px-3.5 flex items-center space-x-3 shadow-2xl shrink-0">
                      <button
                        type="button"
                        onClick={handleTogglePause}
                        className="text-neutral-300 hover:text-white transition cursor-pointer p-1"
                        title={isPaused ? 'Play' : 'Pause'}
                      >
                        {isPaused ? <Play className="w-4 h-4 text-emerald-400" /> : <Pause className="w-4 h-4" />}
                      </button>

                      {isPaused && (
                        <button
                          type="button"
                          onClick={handleStepFrame}
                          className="text-neutral-400 hover:text-white transition cursor-pointer p-1"
                          title="Step frame"
                        >
                          <SkipForward className="w-4 h-4" />
                        </button>
                      )}

                      <button
                        type="button"
                        onClick={handleRestartStream}
                        className="text-neutral-400 hover:text-white transition cursor-pointer p-1"
                        title="Restart stream"
                      >
                        <RotateCcw className="w-4 h-4" />
                      </button>

                      <button
                        type="button"
                        onClick={handleTakeSnapshot}
                        className="text-neutral-400 hover:text-white transition cursor-pointer p-1"
                        title="Take snapshot"
                      >
                        <CameraIcon className="w-4 h-4" />
                      </button>

                      <div className="w-px h-4 bg-white/10" />

                      <button
                        type="button"
                        onClick={() => setShowAiOverlay(!showAiOverlay)}
                        className={`text-xs transition cursor-pointer p-1 flex items-center space-x-1.5 ${
                          showAiOverlay ? 'text-emerald-400 font-medium' : 'text-neutral-500 hover:text-neutral-300'
                        }`}
                        title="Toggle boxes"
                      >
                        {showAiOverlay ? <Eye className="w-4 h-4" /> : <EyeOff className="w-4 h-4" />}
                        <span className="text-xs">Boxes</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => setFitMode(fitMode === 'contain' ? 'cover' : 'contain')}
                        className="text-neutral-400 hover:text-white transition cursor-pointer p-1 text-xs font-mono"
                        title="Toggle fit/cover"
                      >
                        {fitMode === 'contain' ? 'Fit' : 'Fill'}
                      </button>

                      <button
                        type="button"
                        onClick={toggleFullscreen}
                        className="text-neutral-400 hover:text-white transition cursor-pointer p-1"
                        title="Fullscreen"
                      >
                        {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </section>
          )}

          {/* 2. Real-Time 3D Tactical Map (Visible in 'split' or '3d' mode) */}
          {(workspaceMode === 'split' || workspaceMode === '3d') && (
            <section className="flex-1 flex flex-col relative overflow-hidden bg-[#000000] min-h-0">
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

        {/* 3. Floating Flyout Side Panel: Target Intelligence (Renders Above Windows) */}
        {isTargetPanelOpen && (
          <aside className="absolute top-0 right-0 bottom-0 w-96 md:w-[420px] flex flex-col bg-black/95 backdrop-blur-2xl border-l border-white/10 shadow-2xl z-50 animate-slide-left min-h-0">
            {/* Feed Header with Close Button */}
            <div className="px-6 py-4 flex items-center justify-between border-b border-white/[0.06] shrink-0">
              <div className="flex items-center space-x-2">
                <Crosshair className="w-4 h-4 text-cyan-400" />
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
            <div className="px-6 py-3 border-b border-white/[0.06] flex items-center space-x-3 text-xs shrink-0 overflow-x-auto">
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
                      className={`p-3.5 rounded-xl transition cursor-pointer ${
                        isElevated
                          ? 'bg-rose-950/20 hover:bg-rose-950/30'
                          : 'hover:bg-white/[0.04]'
                      } ${selectedTargetId === target.track_id ? 'bg-white/[0.08]' : ''}`}
                    >
                      <div className="flex items-start space-x-3.5">
                        {/* Avatar Thumbnail */}
                        <div className="relative w-12 h-12 rounded-lg overflow-hidden shrink-0 bg-neutral-900 flex items-center justify-center">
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
            <div className="px-6 py-3.5 border-t border-white/[0.06] flex items-center justify-between text-[11px] text-neutral-500 shrink-0">
              <span>Rules Engine: Active</span>
              <span className="text-neutral-400 font-mono">
                {threatCount > 0 ? `${threatCount} Threat Alert(s)` : 'Perimeter Nominal'}
              </span>
            </div>
          </aside>
        )}
      </main>
    </div>
  );
};

