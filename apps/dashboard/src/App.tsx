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
} from 'lucide-react';
import { ThreatEvent } from './types/threat';
import { Camera } from './types/camera';
import { saveCamera, probeStream, uploadVideoFile } from './services/api';
import { wsClient } from './services/websocket';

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

  // Live Threat Intelligence State
  const [activeThreat, setActiveThreat] = useState<ThreatEvent | null>(null);
  const videoContainerRef = useRef<HTMLDivElement>(null);

  // Initial setup: connect WebSocket and resume saved link if present
  useEffect(() => {
    wsClient.connect();
    const unsubscribe = wsClient.subscribe((event) => {
      if (!event || !event.camera_id) return;
      setActiveThreat(event);
    });

    const savedLink = localStorage.getItem('ibvap_video_link');
    if (savedLink && savedLink.trim()) {
      probeAndConnect(savedLink.trim());
    }

    return () => {
      unsubscribe();
    };
  }, []);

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
      const res = await fetch(`/api/v1/cameras/${cameraId}/snapshot?t=${Date.now()}`);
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

  return (
    <div className="h-screen w-screen overflow-hidden bg-black text-neutral-100 flex flex-col antialiased selection:bg-neutral-700 selection:text-white">
      {/* 1. Formal Top Navigation Bar */}
      <header className="bg-black border-b border-neutral-800 px-6 py-3 shrink-0 flex items-center justify-between sticky top-0 z-50">
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 rounded-md bg-neutral-900 border border-neutral-800 flex items-center justify-center text-neutral-200">
            <Shield className="w-4.5 h-4.5" />
          </div>
          <span className="font-bold tracking-tight text-white text-base">IBVAP</span>
        </div>
      </header>

      {/* 2. Main Workspace */}
      <main className="flex-1 p-4 max-w-7xl mx-auto w-full space-y-3 flex flex-col justify-start overflow-hidden">
        {/* Stream Configuration Form */}
        <section className="bg-[#0a0a0a] border border-neutral-800 rounded-lg p-4 space-y-2.5 shrink-0">
          <form onSubmit={handleConnectStream} className="flex flex-col md:flex-row items-stretch md:items-center gap-3">
            <div className="w-full md:w-36 shrink-0">
              <input
                type="text"
                value={cameraId}
                onChange={(e) => setCameraId(e.target.value.toUpperCase())}
                placeholder="CAM-01"
                className="w-full bg-black border border-neutral-800 rounded-md px-3 py-2 text-xs text-neutral-100 placeholder-neutral-500 focus:outline-none focus:border-neutral-600 transition"
              />
            </div>

            <div className="flex-1">
              <input
                type="text"
                value={rtspUrl}
                onChange={(e) => setRtspUrl(e.target.value)}
                placeholder="Enter Video Link"
                className="w-full bg-black border border-neutral-800 rounded-md px-3.5 py-2 text-xs text-neutral-100 placeholder-neutral-500 focus:outline-none focus:border-neutral-600 transition"
              />
            </div>

            <div className="flex items-center space-x-2">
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
                className="px-3.5 py-2 rounded-md bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white text-xs font-medium transition cursor-pointer flex items-center space-x-1.5 disabled:opacity-50 shrink-0"
                title="Upload video file"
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
                className="px-4 py-2 rounded-md bg-white hover:bg-neutral-200 text-black text-xs font-semibold transition flex items-center justify-center space-x-1.5 disabled:opacity-50 cursor-pointer shrink-0"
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
                  className="px-3 py-2 rounded-md bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white text-xs font-medium transition cursor-pointer shrink-0"
                  title="Disconnect stream"
                >
                  <Power className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </form>

          {/* Connection Status Notification */}
          {connectionStatus === 'connected' && (
            <div className="flex items-center justify-between px-3 py-2 rounded-md bg-black border border-neutral-800 text-neutral-200 text-xs">
              <div className="flex items-center space-x-2">
                <span className={`w-2 h-2 rounded-full ${isPaused ? 'bg-amber-400' : 'bg-emerald-500'}`} />
                <span className={`font-semibold ${isPaused ? 'text-amber-400' : 'text-emerald-400'}`}>
                  {isPaused ? 'Stream Paused:' : 'Connected:'}
                </span>
                <span>{statusMessage || `Receiving video stream (${streamResolution || '1080p'}).`}</span>
              </div>
              <span className="text-neutral-400 font-medium">
                {streamResolution || '1080p'} • {isPaused ? 'PAUSED' : '25 FPS'}
              </span>
            </div>
          )}

          {connectionStatus === 'probing' && (
            <div className="flex items-center space-x-2 px-3 py-2 rounded-md bg-black border border-neutral-800 text-neutral-300 text-xs">
              <RefreshCw className="w-3.5 h-3.5 animate-spin text-neutral-400" />
              <span className="font-medium">Probing stream connection:</span>
              <span className="text-neutral-400">{statusMessage || `Testing ${rtspUrl}...`}</span>
            </div>
          )}

          {connectionStatus === 'failed' && (
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 px-3 py-2 rounded-md bg-black border border-neutral-800 text-neutral-200 text-xs">
              <div className="flex items-start md:items-center space-x-2">
                <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5 md:mt-0" />
                <div>
                  <span className="font-semibold text-rose-400 mr-1.5">Connection Failed:</span>
                  <span className="text-neutral-300">{errorMessage}</span>
                </div>
              </div>
            </div>
          )}
        </section>

        {/* 3. Formal Video Display Window */}
        <section
          ref={videoContainerRef}
          className="relative bg-black border border-neutral-800 rounded-lg overflow-hidden flex flex-col flex-1 min-h-0"
        >
          {/* Top Telemetry & View Controls Header */}
          <div className="absolute top-0 left-0 right-0 px-4 py-2.5 bg-[#0a0a0a]/90 border-b border-neutral-800 z-20 flex items-center justify-between text-xs backdrop-blur-sm">
            <div className="flex items-center space-x-3">
              <span className="font-semibold text-white">{cameraId}</span>
              {isConnected && (
                <span className={`px-2 py-0.5 rounded text-[11px] font-medium border ${isPaused ? 'border-amber-700/50 bg-amber-950/40 text-amber-300' : 'border-emerald-700/50 bg-emerald-950/40 text-emerald-300'}`}>
                  {isPaused ? 'PAUSED' : 'LIVE FEED'}
                </span>
              )}
            </div>

            {/* Notification Toast */}
            {snapshotNotice && (
              <div className="flex items-center space-x-1.5 bg-neutral-100 text-black px-2.5 py-0.5 rounded text-xs font-semibold animate-pulse">
                <Check className="w-3.5 h-3.5" />
                <span>{snapshotNotice}</span>
              </div>
            )}

            {/* Header Right Controls */}
            <div className="flex items-center space-x-2 text-neutral-400">
              {isConnected && (
                <>
                  <button
                    type="button"
                    onClick={() => setShowAiOverlay(!showAiOverlay)}
                    className={`px-2.5 py-1 rounded-md border text-xs font-medium transition cursor-pointer flex items-center space-x-1.5 ${showAiOverlay ? 'bg-neutral-900 border-neutral-700 text-white' : 'bg-transparent border-neutral-800 text-neutral-500 hover:text-neutral-300'}`}
                    title="Toggle AI Target Overlays"
                  >
                    {showAiOverlay ? <Eye className="w-3.5 h-3.5 text-neutral-200" /> : <EyeOff className="w-3.5 h-3.5" />}
                    <span>Overlays</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setFitMode(fitMode === 'contain' ? 'cover' : 'contain')}
                    className="px-2.5 py-1 rounded-md bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white text-xs font-medium transition cursor-pointer flex items-center space-x-1"
                    title="Toggle Fit / Fill Viewport"
                  >
                    <Expand className="w-3.5 h-3.5" />
                    <span>{fitMode === 'contain' ? 'Fit' : 'Fill'}</span>
                  </button>
                </>
              )}

              <button
                onClick={toggleFullscreen}
                className="p-1.5 rounded-md hover:bg-neutral-800 text-neutral-400 hover:text-white transition cursor-pointer"
                title="Toggle Fullscreen"
              >
                {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
              </button>
            </div>
          </div>

          {/* Video Viewport */}
          <div className="relative flex-1 flex items-center justify-center overflow-hidden bg-black">
            {isConnected ? (
              <>
                {/* Continuous Real-time Video Stream (Active / Paused) */}
                <img
                  ref={liveImgRef}
                  key={streamKey}
                  src={`/api/v1/cameras/${cameraId}/stream?source=${encodeURIComponent(rtspUrl)}`}
                  alt={`Live stream ${cameraId}`}
                  crossOrigin="anonymous"
                  className={`absolute inset-0 w-full h-full ${fitMode === 'cover' ? 'object-cover' : 'object-contain'} ${isPaused ? 'opacity-0 pointer-events-none' : 'opacity-100'} z-0`}
                />

                {/* Frozen Frame Canvas for Instant, Rock-Solid Visual Pause */}
                <canvas
                  ref={frozenCanvasRef}
                  className={`absolute inset-0 w-full h-full ${fitMode === 'cover' ? 'object-cover' : 'object-contain'} ${isPaused ? 'opacity-100 z-10' : 'opacity-0 pointer-events-none -z-10'}`}
                />

                {/* Paused Watermark */}
                {isPaused && (
                  <div className="absolute top-12 left-4 z-20 flex items-center space-x-2 bg-black/85 border border-neutral-800 px-3 py-1.5 rounded-md text-xs font-semibold text-neutral-200 backdrop-blur-sm shadow-md">
                    <Pause className="w-3.5 h-3.5 text-amber-400" />
                    <span className="text-amber-300">PLAYBACK PAUSED</span>
                  </div>
                )}
              </>
            ) : (
              /* Standby / Diagnostic State */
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
                    : 'Enter a video link or click Upload Video to begin surveillance streaming.'}
                </p>
              </div>
            )}

            {/* Formal Target Bounding Box Overlay */}
            {activeThreat && isConnected && showAiOverlay && (
              <div
                className="absolute transition-all duration-200 border-2 border-neutral-300 bg-neutral-900/20 rounded-sm z-10"
                style={{
                  left: '42%',
                  top: '32%',
                  width: '18%',
                  height: '38%',
                }}
              >
                <div className="absolute -top-6 left-0 whitespace-nowrap bg-black border border-neutral-800 px-2 py-0.5 rounded-md text-[11px] font-medium flex items-center space-x-1.5 text-neutral-200">
                  <span className="font-semibold text-white">{activeThreat.track_id}</span>
                  <span className="text-neutral-400">({(activeThreat.confidence * 100).toFixed(0)}%)</span>
                  <span className="text-neutral-300 uppercase text-[10px]">{activeThreat.object_type}</span>
                </div>
              </div>
            )}
          </div>

          {/* Bottom Video Playback & Telemetry Controls Bar */}
          <div className="px-4 py-2.5 bg-[#0a0a0a] border-t border-neutral-800 flex flex-wrap items-center justify-between gap-3 text-xs z-20">
            {/* Primary Video Player Buttons */}
            <div className="flex items-center space-x-2">
              <button
                type="button"
                disabled={!isConnected}
                onClick={handleTogglePause}
                className="px-3 py-1.5 rounded-md bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-white font-medium transition cursor-pointer flex items-center space-x-1.5 disabled:opacity-40"
                title={isPaused ? "Resume Live Stream" : "Pause Video Stream"}
              >
                {isPaused ? (
                  <>
                    <Play className="w-3.5 h-3.5 text-white" />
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
                  className="px-3 py-1.5 rounded-md bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white font-medium transition cursor-pointer flex items-center space-x-1.5"
                  title="Step forward one frame"
                >
                  <SkipForward className="w-3.5 h-3.5" />
                  <span>Step Frame</span>
                </button>
              )}

              <button
                type="button"
                disabled={!isConnected}
                onClick={handleRestartStream}
                className="px-3 py-1.5 rounded-md bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white font-medium transition cursor-pointer flex items-center space-x-1.5 disabled:opacity-40"
                title="Restart stream from beginning"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span>Restart</span>
              </button>

              <button
                type="button"
                disabled={!isConnected}
                onClick={handleTakeSnapshot}
                className="px-3 py-1.5 rounded-md bg-neutral-900 hover:bg-neutral-800 border border-neutral-800 text-neutral-300 hover:text-white font-medium transition cursor-pointer flex items-center space-x-1.5 disabled:opacity-40"
                title="Capture high-resolution snapshot and save to disk"
              >
                <CameraIcon className="w-3.5 h-3.5" />
                <span>Snapshot</span>
              </button>
            </div>

            {/* Center Status / Source */}
            <div className="hidden md:flex items-center space-x-2 text-neutral-400 text-xs">
              <span className="text-neutral-500">Source:</span>
              <span className="text-neutral-300 font-medium truncate max-w-xs">{rtspUrl || 'No source active'}</span>
            </div>

            {/* Right Telemetry Information */}
            <div className="flex items-center space-x-4 text-xs">
              {activeThreat && isConnected && (
                <div className="flex items-center space-x-1.5 text-amber-400 font-medium">
                  <AlertCircle className="w-3.5 h-3.5" />
                  <span>Activity ({activeThreat.threat_score}/100)</span>
                </div>
              )}

              {isConnected && (
                <span className="text-neutral-400 font-medium">
                  {streamResolution || '1080p'} • {isPaused ? '0.0 FPS (FROZEN)' : '25.0 FPS'}
                </span>
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
};
