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
} from 'lucide-react';
import { ThreatEvent } from './types/threat';
import { Camera } from './types/camera';
import { saveCamera, probeStream, uploadVideoFile } from './services/api';
import { wsClient } from './services/websocket';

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
  const liveImgRef = useRef<HTMLImageElement>(null);
  const frozenCanvasRef = useRef<HTMLCanvasElement>(null);
  const videoContainerRef = useRef<HTMLDivElement>(null);

  // Target Intelligence & Live Threats State
  const [detectedTargets, setDetectedTargets] = useState<DetectedTarget[]>([]);
  const [targetFilter, setTargetFilter] = useState<'all' | 'threats' | 'persons' | 'vehicles'>('all');
  const [selectedTargetId, setSelectedTargetId] = useState<string | null>(null);
  const [activeThreat, setActiveThreat] = useState<ThreatEvent | null>(null);

  // Initial setup: connect WebSocket and resume saved link if present
  useEffect(() => {
    wsClient.connect();
    const unsubscribe = wsClient.subscribe((event: any) => {
      if (!event) return;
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

    const savedLink = localStorage.getItem('ibvap_video_link');
    if (savedLink && savedLink.trim()) {
      probeAndConnect(savedLink.trim());
    }

    return () => {
      unsubscribe();
    };
  }, []);

  // Periodic polling for detected targets and snapshots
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
    }, 1200);

    return () => clearInterval(interval);
  }, [isConnected, cameraId, rtspUrl]);

  const probeAndConnect = async (sourceToTest: string, camId = cameraId, name = cameraName) => {
    const cleanSource = sourceToTest.trim();
    if (!cleanSource) {
      setErrorMessage('Please enter a valid video link or upload a video file.');
      setConnectionStatus('failed');
      return;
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
      } else {
        setConnectionStatus('failed');
        setIsConnected(false);
        setErrorMessage(
          probeRes.error ||
            `Unable to connect to '${cleanSource}'. Please verify the stream link or file.`
        );
        setStatusMessage('');
      }
    } catch (err: any) {
      setConnectionStatus('failed');
      setIsConnected(false);
      setErrorMessage(err?.message || `Connection error for '${cleanSource}'.`);
      setStatusMessage('');
    } finally {
      setIsConnecting(false);
    }
  };

  const handleConnectStream = async (e?: React.FormEvent) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    const clean = rtspUrl.trim();
    if (!clean) {
      setErrorMessage('Please enter a video link or upload a video file.');
      setConnectionStatus('failed');
      return;
    }
    localStorage.setItem('ibvap_video_link', clean);
    await probeAndConnect(clean);
  };

  const handleDisconnectStream = () => {
    setIsConnected(false);
    setIsPaused(false);
    setConnectionStatus('idle');
    setStatusMessage('Stream disconnected.');
    setErrorMessage('');
    setActiveThreat(null);
    setDetectedTargets([]);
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
    <div className="h-screen w-screen overflow-hidden bg-black text-neutral-100 flex flex-col antialiased selection:bg-neutral-700 selection:text-white">
      {/* 1. Formal Top Navigation Bar */}
      <header className="bg-black border-b border-neutral-800 px-6 py-2.5 shrink-0 flex items-center justify-between sticky top-0 z-50">
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 rounded-md bg-neutral-900 border border-neutral-800 flex items-center justify-center text-neutral-200">
            <Shield className="w-4.5 h-4.5 text-neutral-200" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-bold tracking-tight text-white text-sm">IBVAP</span>
              <span className="text-[10px] px-1.5 py-0.2 rounded bg-neutral-900 border border-neutral-800 text-neutral-400 font-mono">
                THREAT INTELLIGENCE
              </span>
            </div>
          </div>
        </div>

        {/* Global Alert Indicator */}
        <div className="flex items-center space-x-3 text-xs">
          {threatCount > 0 ? (
            <div className="flex items-center space-x-1.5 px-3 py-1 rounded-md bg-rose-950/50 border border-rose-800/80 text-rose-300 font-medium animate-pulse">
              <AlertTriangle className="w-3.5 h-3.5 text-rose-400" />
              <span>{threatCount} ELEVATED THREAT{threatCount > 1 ? 'S' : ''} DETECTED</span>
            </div>
          ) : (
            <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded-md bg-neutral-900 border border-neutral-800 text-neutral-400">
              <span className="w-2 h-2 rounded-full bg-emerald-500" />
              <span>PERIMETER SECURE</span>
            </div>
          )}
        </div>
      </header>

      {/* 2. Main Workspace Layout */}
      <main className="flex-1 p-3.5 max-w-[1600px] mx-auto w-full flex flex-col min-h-0 space-y-3 overflow-hidden">
        {/* Stream Configuration Form */}
        <section className="bg-[#0a0a0a] border border-neutral-800 rounded-lg p-3 space-y-2 shrink-0">
          <form onSubmit={handleConnectStream} className="flex flex-col md:flex-row items-stretch md:items-center gap-2.5">
            <div className="w-full md:w-32 shrink-0">
              <input
                type="text"
                value={cameraId}
                onChange={(e) => setCameraId(e.target.value.toUpperCase())}
                placeholder="CAM-01"
                className="w-full bg-black border border-neutral-800 rounded-md px-3 py-1.5 text-xs text-neutral-100 placeholder-neutral-500 focus:outline-none focus:border-neutral-600 transition"
              />
            </div>

            <div className="flex-1">
              <input
                type="text"
                value={rtspUrl}
                onChange={(e) => setRtspUrl(e.target.value)}
                placeholder="Enter Video Link"
                className="w-full bg-black border border-neutral-800 rounded-md px-3 py-1.5 text-xs text-neutral-100 placeholder-neutral-500 focus:outline-none focus:border-neutral-600 transition font-mono text-[11px]"
              />
            </div>

            <div className="flex items-center space-x-2 shrink-0">
              <input
                ref={fileInputRef}
                type="file"
                accept="video/mp4,video/avi,video/mkv,video/mov,video/webm"
                onChange={handleFileUpload}
                className="hidden"
              />

              <button
                type="button"
                disabled={isUploading || isConnecting}
                onClick={() => fileInputRef.current?.click()}
                className="px-3 py-1.5 rounded-md bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white text-xs font-medium transition cursor-pointer flex items-center space-x-1.5 disabled:opacity-50 shrink-0"
                title="Upload surveillance video file"
              >
                {isUploading ? (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    <span>Uploading...</span>
                  </>
                ) : (
                  <>
                    <Upload className="w-3.5 h-3.5" />
                    <span>Upload Video</span>
                  </>
                )}
              </button>

              <button
                type="submit"
                disabled={isConnecting || isUploading || !rtspUrl.trim()}
                className="px-4 py-1.5 rounded-md bg-white hover:bg-neutral-200 text-black text-xs font-semibold transition flex items-center justify-center space-x-1.5 disabled:opacity-50 cursor-pointer shrink-0"
              >
                {isConnecting ? (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    <span>Connecting...</span>
                  </>
                ) : (
                  <>
                    <Radio className="w-3.5 h-3.5" />
                    <span>Connect</span>
                  </>
                )}
              </button>

              {isConnected && (
                <button
                  type="button"
                  onClick={handleDisconnectStream}
                  className="px-2.5 py-1.5 rounded-md bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-400 hover:text-rose-400 text-xs font-medium transition cursor-pointer shrink-0"
                  title="Disconnect stream"
                >
                  <Power className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </form>

          {/* Connection / Status Alerts */}
          {connectionStatus === 'connected' && (
            <div className="flex items-center justify-between px-3 py-1.5 rounded-md bg-black border border-neutral-800 text-neutral-200 text-xs">
              <div className="flex items-center space-x-2">
                <span className={`w-2 h-2 rounded-full ${isPaused ? 'bg-amber-400' : 'bg-emerald-500'}`} />
                <span className={`font-semibold ${isPaused ? 'text-amber-400' : 'text-emerald-400'}`}>
                  {isPaused ? 'Stream Paused:' : 'Active Surveillance Feed:'}
                </span>
                <span className="text-neutral-300">{statusMessage || `Receiving AI analyzed video stream (${streamResolution || '1080p'}).`}</span>
              </div>
              <div className="flex items-center space-x-3 text-[11px] text-neutral-400 font-medium">
                <span className="text-emerald-400 flex items-center space-x-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                  <span>AI Models Active</span>
                </span>
                <span>{streamResolution || '1080p'} • {isPaused ? 'PAUSED' : '25 FPS'}</span>
              </div>
            </div>
          )}

          {connectionStatus === 'probing' && (
            <div className="flex items-center space-x-2 px-3 py-1.5 rounded-md bg-black border border-neutral-800 text-neutral-300 text-xs">
              <RefreshCw className="w-3.5 h-3.5 animate-spin text-neutral-400" />
              <span className="font-medium">Probing stream connection:</span>
              <span className="text-neutral-400 font-mono text-[11px]">{statusMessage || `Testing ${rtspUrl}...`}</span>
            </div>
          )}

          {connectionStatus === 'failed' && (
            <div className="flex items-start space-x-2 px-3 py-1.5 rounded-md bg-black border border-neutral-800 text-neutral-200 text-xs">
              <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <div>
                <span className="font-semibold text-rose-400 mr-1.5">Connection Failed:</span>
                <span className="text-neutral-300">{errorMessage}</span>
              </div>
            </div>
          )}
        </section>

        {/* 3. Primary Workspace Split: Video Player + Target Intelligence Panel */}
        <div className="flex-1 flex flex-col lg:flex-row gap-3 min-h-0 overflow-hidden">
          {/* Left Column: Video Viewport & Controls */}
          <section
            ref={videoContainerRef}
            className="flex-1 flex flex-col bg-black border border-neutral-800 rounded-lg overflow-hidden min-h-0 relative"
          >
            {/* Top Telemetry Header */}
            <div className="px-4 py-2 bg-[#0a0a0a]/95 border-b border-neutral-800 z-20 flex items-center justify-between text-xs backdrop-blur-sm shrink-0">
              <div className="flex items-center space-x-3">
                <span className="font-semibold text-white tracking-wide">{cameraId}</span>
                {isConnected && (
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${
                      isPaused
                        ? 'border-amber-700/50 bg-amber-950/40 text-amber-300'
                        : 'border-emerald-700/50 bg-emerald-950/40 text-emerald-300'
                    }`}
                  >
                    {isPaused ? 'PAUSED' : 'LIVE AI FEED'}
                  </span>
                )}
                {/* Visual Legend */}
                {isConnected && (
                  <div className="hidden sm:flex items-center space-x-3 text-[11px] text-neutral-400 border-l border-neutral-800 pl-3">
                    <span className="flex items-center space-x-1">
                      <span className="w-2 h-2 rounded bg-emerald-500 inline-block" />
                      <span>Nominal (&lt;50)</span>
                    </span>
                    <span className="flex items-center space-x-1">
                      <span className="w-2 h-2 rounded bg-rose-500 inline-block" />
                      <span>Elevated Threat (&ge;50)</span>
                    </span>
                  </div>
                )}
              </div>

              {/* Toast */}
              {snapshotNotice && (
                <div className="flex items-center space-x-1.5 bg-neutral-100 text-black px-2.5 py-0.5 rounded text-xs font-semibold animate-pulse">
                  <Check className="w-3.5 h-3.5" />
                  <span>{snapshotNotice}</span>
                </div>
              )}

              {/* Viewport Control Buttons */}
              <div className="flex items-center space-x-1.5 text-neutral-400">
                {isConnected && (
                  <>
                    <button
                      type="button"
                      onClick={() => setShowAiOverlay(!showAiOverlay)}
                      className={`px-2 py-1 rounded border text-xs font-medium transition cursor-pointer flex items-center space-x-1 ${
                        showAiOverlay
                          ? 'bg-neutral-900 border-neutral-700 text-white'
                          : 'bg-transparent border-neutral-800 text-neutral-500 hover:text-neutral-300'
                      }`}
                      title="Toggle AI Target Bounding Boxes"
                    >
                      {showAiOverlay ? <Eye className="w-3.5 h-3.5 text-emerald-400" /> : <EyeOff className="w-3.5 h-3.5" />}
                      <span>Boxes</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => setFitMode(fitMode === 'contain' ? 'cover' : 'contain')}
                      className="px-2 py-1 rounded bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white text-xs font-medium transition cursor-pointer flex items-center space-x-1"
                      title="Toggle Fit / Fill Viewport"
                    >
                      <Expand className="w-3.5 h-3.5" />
                      <span>{fitMode === 'contain' ? 'Fit' : 'Fill'}</span>
                    </button>
                  </>
                )}

                <button
                  onClick={toggleFullscreen}
                  className="p-1 rounded hover:bg-neutral-800 text-neutral-400 hover:text-white transition cursor-pointer"
                  title="Toggle Fullscreen"
                >
                  {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
                </button>
              </div>
            </div>

            {/* Video Canvas / Stream Viewport */}
            <div className="relative flex-1 flex items-center justify-center overflow-hidden bg-black min-h-0">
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

                  {/* Frozen Frame Canvas for Instant Visual Freeze */}
                  <canvas
                    ref={frozenCanvasRef}
                    className={`absolute inset-0 w-full h-full ${fitMode === 'cover' ? 'object-cover' : 'object-contain'} ${
                      isPaused ? 'opacity-100 z-10' : 'opacity-0 pointer-events-none -z-10'
                    }`}
                  />

                  {/* Paused Watermark */}
                  {isPaused && (
                    <div className="absolute top-4 left-4 z-20 flex items-center space-x-2 bg-black/90 border border-neutral-800 px-3 py-1.5 rounded-md text-xs font-semibold text-neutral-200 backdrop-blur-sm shadow-md">
                      <Pause className="w-3.5 h-3.5 text-amber-400" />
                      <span className="text-amber-300">PLAYBACK PAUSED</span>
                    </div>
                  )}
                </>
              ) : (
                /* Standby Diagnostic State */
                <div className="flex flex-col items-center justify-center text-center p-8 space-y-2 z-10 max-w-md">
                  <div className="w-12 h-12 rounded-lg bg-[#0a0a0a] border border-neutral-800 flex items-center justify-center text-neutral-400">
                    {connectionStatus === 'failed' ? (
                      <AlertCircle className="w-6 h-6 text-rose-400" />
                    ) : connectionStatus === 'probing' ? (
                      <RefreshCw className="w-6 h-6 text-neutral-300 animate-spin" />
                    ) : (
                      <Video className="w-6 h-6 opacity-60" />
                    )}
                  </div>
                  <h3 className="text-sm font-semibold text-white">
                    {connectionStatus === 'failed'
                      ? 'Stream Connection Failed'
                      : connectionStatus === 'probing'
                      ? 'Connecting to Video Feed...'
                      : 'No Active Stream'}
                  </h3>
                  <p className="text-xs text-neutral-400">
                    {connectionStatus === 'failed'
                      ? errorMessage
                      : connectionStatus === 'probing'
                      ? statusMessage || 'Testing video link...'
                      : 'Enter a video link or click Upload Video to begin surveillance streaming with AI model analysis.'}
                  </p>
                </div>
              )}
            </div>

            {/* Bottom Playback & Telemetry Controls Bar */}
            <div className="px-4 py-2 bg-[#0a0a0a] border-t border-neutral-800 flex flex-wrap items-center justify-between gap-2 text-xs z-20 shrink-0">
              {/* Primary Buttons */}
              <div className="flex items-center space-x-2">
                <button
                  type="button"
                  disabled={!isConnected}
                  onClick={handleTogglePause}
                  className="px-3 py-1 rounded bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-white font-medium transition cursor-pointer flex items-center space-x-1.5 disabled:opacity-40"
                  title={isPaused ? 'Resume Stream' : 'Pause Video Stream'}
                >
                  {isPaused ? (
                    <>
                      <Play className="w-3.5 h-3.5 text-emerald-400" />
                      <span>Play</span>
                    </>
                  ) : (
                    <>
                      <Pause className="w-3.5 h-3.5 text-neutral-300" />
                      <span>Pause</span>
                    </>
                  )}
                </button>

                {isPaused && (
                  <button
                    type="button"
                    onClick={handleStepFrame}
                    className="px-3 py-1 rounded bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white font-medium transition cursor-pointer flex items-center space-x-1.5"
                    title="Step forward one frame"
                  >
                    <SkipForward className="w-3.5 h-3.5" />
                    <span>Step</span>
                  </button>
                )}

                <button
                  type="button"
                  disabled={!isConnected}
                  onClick={handleRestartStream}
                  className="px-3 py-1 rounded bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white font-medium transition cursor-pointer flex items-center space-x-1.5 disabled:opacity-40"
                  title="Restart stream from beginning"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  <span>Restart</span>
                </button>

                <button
                  type="button"
                  disabled={!isConnected}
                  onClick={handleTakeSnapshot}
                  className="px-3 py-1 rounded bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white font-medium transition cursor-pointer flex items-center space-x-1.5 disabled:opacity-40"
                  title="Capture snapshot and save to disk"
                >
                  <CameraIcon className="w-3.5 h-3.5" />
                  <span>Snapshot</span>
                </button>
              </div>

              {/* Center Source */}
              <div className="hidden xl:flex items-center space-x-1.5 text-neutral-400 text-xs">
                <span className="text-neutral-500">Source:</span>
                <span className="text-neutral-300 font-mono text-[11px] truncate max-w-xs">{rtspUrl || 'No source active'}</span>
              </div>

              {/* Right Metrics */}
              <div className="flex items-center space-x-3 text-xs">
                {isConnected && (
                  <span className="text-neutral-400 font-medium">
                    {streamResolution || '1080p'} • {isPaused ? '0.0 FPS (FROZEN)' : '25.0 FPS'}
                  </span>
                )}
              </div>
            </div>
          </section>

          {/* Right Column: Target Intelligence Side Panel */}
          <aside className="w-full lg:w-96 flex flex-col bg-[#0a0a0a] border border-neutral-800 rounded-lg overflow-hidden min-h-0 shrink-0">
            {/* Side Panel Header */}
            <div className="px-4 py-3 bg-black border-b border-neutral-800 flex items-center justify-between shrink-0">
              <div className="flex items-center space-x-2">
                <Crosshair className="w-4 h-4 text-neutral-300" />
                <span className="font-semibold text-white text-xs tracking-wide">TARGET INTELLIGENCE</span>
              </div>
              <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-neutral-900 border border-neutral-800 text-neutral-300">
                {detectedTargets.length} ACTIVE
              </span>
            </div>

            {/* Filter Tabs */}
            <div className="px-3 py-2 bg-[#0d0d0d] border-b border-neutral-800 flex items-center space-x-1 text-xs shrink-0 overflow-x-auto">
              <button
                onClick={() => setTargetFilter('all')}
                className={`px-2.5 py-1 rounded text-[11px] font-medium transition cursor-pointer ${
                  targetFilter === 'all'
                    ? 'bg-neutral-800 text-white font-semibold'
                    : 'text-neutral-400 hover:text-neutral-200'
                }`}
              >
                All ({detectedTargets.length})
              </button>
              <button
                onClick={() => setTargetFilter('threats')}
                className={`px-2.5 py-1 rounded text-[11px] font-medium transition cursor-pointer flex items-center space-x-1 ${
                  targetFilter === 'threats'
                    ? 'bg-rose-950/80 border border-rose-800 text-rose-300 font-semibold'
                    : 'text-neutral-400 hover:text-rose-300'
                }`}
              >
                <Flame className="w-3 h-3 text-rose-400" />
                <span>Threats ({threatCount})</span>
              </button>
              <button
                onClick={() => setTargetFilter('persons')}
                className={`px-2.5 py-1 rounded text-[11px] font-medium transition cursor-pointer ${
                  targetFilter === 'persons'
                    ? 'bg-neutral-800 text-white font-semibold'
                    : 'text-neutral-400 hover:text-neutral-200'
                }`}
              >
                People ({personCount})
              </button>
              <button
                onClick={() => setTargetFilter('vehicles')}
                className={`px-2.5 py-1 rounded text-[11px] font-medium transition cursor-pointer ${
                  targetFilter === 'vehicles'
                    ? 'bg-neutral-800 text-white font-semibold'
                    : 'text-neutral-400 hover:text-neutral-200'
                }`}
              >
                Vehicles ({vehicleCount})
              </button>
            </div>

            {/* Target Cards List Container */}
            <div className="flex-1 p-3 space-y-2.5 overflow-y-auto min-h-0 scrollbar-thin scrollbar-thumb-neutral-800 scrollbar-track-black">
              {filteredTargets.length > 0 ? (
                filteredTargets.map((target) => {
                  const isElevated = target.threat_score >= 50;
                  const isPerson = target.object_type.toLowerCase() === 'person';

                  return (
                    <div
                      key={target.track_id}
                      onClick={() => setSelectedTargetId(target.track_id)}
                      className={`p-3 rounded-lg border transition cursor-pointer ${
                        isElevated
                          ? 'bg-rose-950/20 border-rose-800/80 hover:border-rose-600'
                          : 'bg-black border-neutral-800 hover:border-neutral-700'
                      } ${selectedTargetId === target.track_id ? 'ring-1 ring-white/50' : ''}`}
                    >
                      <div className="flex items-start space-x-3">
                        {/* Target Snapshot Thumbnail */}
                        <div className="relative w-16 h-16 rounded bg-neutral-900 border border-neutral-800 overflow-hidden shrink-0 flex items-center justify-center">
                          {target.thumbnail ? (
                            <img
                              src={target.thumbnail}
                              alt={target.track_id}
                              className="w-full h-full object-cover"
                            />
                          ) : (
                            <div className="text-neutral-600 flex items-center justify-center">
                              {isPerson ? <User className="w-6 h-6" /> : <Car className="w-6 h-6" />}
                            </div>
                          )}

                          {/* Class Icon Badge */}
                          <div
                            className={`absolute bottom-0.5 right-0.5 p-0.5 rounded ${
                              isElevated ? 'bg-rose-600 text-white' : 'bg-emerald-600 text-white'
                            }`}
                          >
                            {isPerson ? <User className="w-2.5 h-2.5" /> : <Car className="w-2.5 h-2.5" />}
                          </div>
                        </div>

                        {/* Target Information & Scores */}
                        <div className="flex-1 min-w-0 space-y-1">
                          {/* Header: ID + Threat Badge */}
                          <div className="flex items-center justify-between">
                            <div className="flex items-center space-x-1.5">
                              <span className="font-bold text-white text-xs font-mono">{target.track_id}</span>
                              <span className="text-[10px] text-neutral-400 uppercase">{target.object_type}</span>
                            </div>

                            <span
                              className={`px-1.5 py-0.5 rounded text-[10px] font-bold font-mono ${
                                isElevated
                                  ? 'bg-rose-950 text-rose-300 border border-rose-800'
                                  : 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                              }`}
                            >
                              {target.threat_score} PTS
                            </span>
                          </div>

                          {/* Threat Score Progress Meter */}
                          <div className="space-y-0.5">
                            <div className="w-full bg-neutral-900 rounded-full h-1.5 overflow-hidden">
                              <div
                                className={`h-full transition-all duration-300 ${
                                  isElevated ? 'bg-rose-500' : 'bg-emerald-500'
                                }`}
                                style={{ width: `${Math.min(100, Math.max(5, target.threat_score))}%` }}
                              />
                            </div>
                          </div>

                          {/* Rule & Behavior Tags */}
                          <div className="flex flex-wrap gap-1 pt-1">
                            {target.human_reasons && target.human_reasons.length > 0 ? (
                              target.human_reasons.map((r, i) => (
                                <span
                                  key={i}
                                  className={`text-[9px] px-1.5 py-0.2 rounded font-medium ${
                                    isElevated
                                      ? 'bg-rose-900/40 text-rose-200 border border-rose-800/40'
                                      : 'bg-neutral-900 text-neutral-300 border border-neutral-800'
                                  }`}
                                >
                                  {r}
                                </span>
                              ))
                            ) : (
                              <span className="text-[9px] px-1.5 py-0.2 rounded bg-neutral-900 text-neutral-400 border border-neutral-800">
                                Nominal Tracking
                              </span>
                            )}
                          </div>

                          {/* Telemetry Footer: Dwell, Zone, Confidence */}
                          <div className="flex items-center justify-between text-[10px] text-neutral-500 pt-0.5 font-mono">
                            <span>Dwell: {target.dwell_seconds || 0}s</span>
                            <span>Conf: {((target.confidence || 0.9) * 100).toFixed(0)}%</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })
              ) : (
                /* Scanning Empty State */
                <div className="h-full flex flex-col items-center justify-center text-center p-6 space-y-3 text-neutral-500">
                  <div className="relative w-12 h-12 flex items-center justify-center">
                    <div className="absolute inset-0 rounded-full bg-neutral-900 border border-neutral-800 animate-ping opacity-30" />
                    <Crosshair className="w-6 h-6 text-neutral-500" />
                  </div>
                  <div className="space-y-1">
                    <p className="text-xs font-semibold text-neutral-300">
                      {isConnected ? 'Scanning Feed for Targets' : 'No Active Surveillance Feed'}
                    </p>
                    <p className="text-[11px] text-neutral-500 max-w-xs">
                      {isConnected
                        ? 'Models are evaluating people and vehicles as per defined threat rules.'
                        : 'Connect video link to start detection, tracking, and threat scoring.'}
                    </p>
                  </div>
                </div>
              )}
            </div>

            {/* Side Panel Footer Stats */}
            <div className="px-4 py-2.5 bg-black border-t border-neutral-800 flex items-center justify-between text-[11px] text-neutral-400 shrink-0">
              <span className="flex items-center space-x-1.5">
                <Activity className="w-3.5 h-3.5 text-neutral-500" />
                <span>Rules Engine: Active</span>
              </span>
              <span className="font-mono text-neutral-300">
                {threatCount > 0 ? `${threatCount} Threat Alert(s)` : 'All Nominal'}
              </span>
            </div>
          </aside>
        </div>
      </main>
    </div>
  );
};

