import React, { useEffect, useRef, useState } from 'react';
import { Maximize2, Crosshair, ArrowDown, Eye, Radio, Settings, Video, Camera as CameraIcon, RefreshCw } from 'lucide-react';
import { ThreatEvent } from '../../types/threat';
import { Camera } from '../../types/camera';
import { ConfigureStreamModal } from './ConfigureStreamModal';
import { getCameraStreamUrl } from '../../services/api';

interface CCTVViewerProps {
  activeCameraId: string;
  threatEvent?: ThreatEvent | null;
  onOpenDetails?: () => void;
  cameras?: Camera[];
  onStreamConfigured?: (cam: Camera) => void;
}

export const CCTVViewer: React.FC<CCTVViewerProps> = ({
  activeCameraId,
  threatEvent,
  onOpenDetails,
  cameras = [],
  onStreamConfigured,
}) => {
  const [liveTimestamp, setLiveTimestamp] = useState<string>('');
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [isConfigModalOpen, setIsConfigModalOpen] = useState(false);
  const [streamError, setStreamError] = useState(false);
  const [streamKey, setStreamKey] = useState(Date.now());
  const containerRef = useRef<HTMLDivElement>(null);

  const activeCam = cameras.find((c) => c.camera_id === activeCameraId);

  useEffect(() => {
    const updateTs = () => {
      const now = new Date();
      setLiveTimestamp(now.toISOString().replace('T', ' ').slice(0, 19));
    };
    updateTs();
    const timer = setInterval(updateTs, 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    setStreamError(false);
    setStreamKey(Date.now());
  }, [activeCameraId]);

  const toggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      containerRef.current.requestFullscreen().catch(() => {});
      setIsFullscreen(true);
    } else {
      document.exitFullscreen().catch(() => {});
      setIsFullscreen(false);
    }
  };

  const handleStreamConfigured = (cam: Camera) => {
    setStreamError(false);
    setStreamKey(Date.now());
    if (onStreamConfigured) onStreamConfigured(cam);
  };

  const isHighThreat = threatEvent && threatEvent.threat_score >= 70;
  const isMediumThreat = threatEvent && threatEvent.threat_score >= 40 && threatEvent.threat_score < 70;

  return (
    <div
      ref={containerRef}
      className="cmd-panel relative overflow-hidden flex flex-col h-full bg-[#050811] border border-slate-800/90 rounded-md group"
    >
      {/* CCTV Top Stream Overlay */}
      <div className="absolute top-0 left-0 right-0 px-3 py-2 bg-gradient-to-b from-black/90 via-black/50 to-transparent z-20 flex items-center justify-between text-xs font-mono">
        <div className="flex items-center space-x-2">
          <div className="flex items-center space-x-1 px-2 py-0.5 rounded bg-red-950/80 border border-red-800 text-red-400">
            <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-pulse" />
            <span className="text-[10px] font-bold tracking-widest">LIVE CCTV</span>
          </div>
          <span className="text-slate-100 font-bold tracking-wide">{activeCameraId}</span>
          <span className="text-slate-500">|</span>
          <span className="text-cyan-400 font-medium">
            {activeCam?.name || `SECTOR ${activeCameraId.replace('CAM-', '')}`}
          </span>
        </div>

        <div className="flex items-center space-x-2 text-slate-400">
          <span className="text-slate-300 text-[11px]">{liveTimestamp}</span>
          <span className="text-emerald-400 font-bold text-[11px]">
            {activeCam?.fps || 25}.0 FPS
          </span>

          {/* Direct Input Stream Button */}
          <button
            onClick={() => setIsConfigModalOpen(true)}
            className="flex items-center space-x-1 px-2 py-0.5 rounded bg-cyan-950/90 hover:bg-cyan-900/90 border border-cyan-500/60 text-cyan-300 hover:text-white transition shadow-[0_0_8px_rgba(6,182,212,0.3)] text-[11px] font-semibold"
            title="Configure RTSP Stream or Webcam for this Camera"
          >
            <Radio className="w-3 h-3 text-cyan-400" />
            <span>Input RTSP</span>
          </button>

          <button
            onClick={toggleFullscreen}
            className="p-1 rounded hover:bg-slate-800/80 text-slate-300 hover:text-white transition"
            title="Toggle Fullscreen"
          >
            <Maximize2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Main Video Screen with Live MJPEG Stream & Tactical Overlays */}
      <div className="relative flex-1 bg-[#050811] flex items-center justify-center overflow-hidden min-h-[220px]">
        {/* Live Video Stream from Backend */}
        {!streamError ? (
          <img
            key={streamKey}
            src={`http://localhost:8000/api/v1/cameras/${activeCameraId}/stream`}
            alt={`Live Feed ${activeCameraId}`}
            className="absolute inset-0 w-full h-full object-cover z-0"
            onError={() => setStreamError(true)}
          />
        ) : (
          /* Tactical Standby Surveillance Canvas if Stream Offline */
          <svg className="absolute inset-0 w-full h-full" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none">
            <defs>
              <linearGradient id="cctvSkyGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stopColor="#080e1e" stopOpacity="0.8" />
                <stop offset="100%" stopColor="#050811" stopOpacity="0.4" />
              </linearGradient>
              <pattern id="tacticalGridCCTV" width="20" height="20" patternUnits="userSpaceOnUse">
                <path d="M 20 0 L 0 0 0 20" fill="none" stroke="rgba(30, 41, 59, 0.35)" strokeWidth="0.75" />
              </pattern>
            </defs>
            <rect x="0" y="0" width="100%" height="45%" fill="url(#cctvSkyGrad)" />
            <line x1="0" y1="45%" x2="100%" y2="45%" stroke="#1e293b" strokeWidth="1" strokeDasharray="4 4" />
            <rect x="0" y="45%" width="100%" height="55%" fill="url(#tacticalGridCCTV)" opacity="0.6" />
            <polygon
              points="120,210 600,210 660,460 60,460"
              fill={isHighThreat ? "rgba(239, 68, 68, 0.06)" : isMediumThreat ? "rgba(245, 158, 11, 0.05)" : "rgba(6, 182, 212, 0.03)"}
              stroke={isHighThreat ? "rgba(239, 68, 68, 0.45)" : isMediumThreat ? "rgba(245, 158, 11, 0.35)" : "rgba(6, 182, 212, 0.2)"}
              strokeWidth="1"
              strokeDasharray="6 4"
            />
            <line
              x1="0"
              y1="75%"
              x2="100%"
              y2="75%"
              stroke="#ef4444"
              strokeWidth="2"
              strokeDasharray="8 4"
              opacity="0.9"
            />
          </svg>
        )}

        {/* Reticle / Technical Surveillance Overlays */}
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 pointer-events-none opacity-20 z-10">
          <Crosshair className="w-14 h-14 text-cyan-400" />
        </div>

        {/* Virtual Fence Overlay Banner */}
        <div className="absolute bottom-[23%] left-3 bg-red-950/80 border border-red-800/80 text-red-300 px-2 py-0.5 rounded text-[10px] font-mono tracking-wider flex items-center space-x-1 z-10">
          <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-ping" />
          <span>VIRTUAL FENCE LINE: SECTOR BOUNDARY</span>
        </div>

        {/* Dynamic Bounding Box Overlay for Active Track */}
        {threatEvent && (
          <div
            className={`absolute transition-all duration-300 border-2 rounded-sm z-10 ${
              isHighThreat
                ? 'border-red-500 bg-red-500/10 shadow-[0_0_15px_rgba(239,68,68,0.3)]'
                : isMediumThreat
                ? 'border-amber-500 bg-amber-500/10 shadow-[0_0_10px_rgba(245,158,11,0.2)]'
                : 'border-cyan-400 bg-cyan-400/10'
            }`}
            style={{
              left: '42%',
              top: '36%',
              width: '16%',
              height: '34%',
            }}
          >
            {/* Precision Corner Brackets */}
            <div className="absolute -top-1 -left-1 w-2.5 h-2.5 border-t-2 border-l-2 border-white" />
            <div className="absolute -top-1 -right-1 w-2.5 h-2.5 border-t-2 border-r-2 border-white" />
            <div className="absolute -bottom-1 -left-1 w-2.5 h-2.5 border-b-2 border-l-2 border-white" />
            <div className="absolute -bottom-1 -right-1 w-2.5 h-2.5 border-b-2 border-r-2 border-white" />

            {/* Entity Surveillance Tag Header */}
            <div className="absolute -top-6 left-0 whitespace-nowrap bg-slate-950/90 border border-slate-700 px-1.5 py-0.5 rounded text-[10px] font-mono flex items-center space-x-1.5 text-slate-200">
              <span className="font-bold text-cyan-400">{threatEvent.track_id}</span>
              <span className="text-slate-400">({(threatEvent.confidence * 100).toFixed(0)}%)</span>
              <span className="uppercase text-amber-300 text-[9px] font-semibold">{threatEvent.object_type}</span>
            </div>

            {/* Approach Vector & Estimated Distance Badge */}
            {threatEvent.direction && (
              <div className="absolute -bottom-6 left-0 whitespace-nowrap bg-red-950/90 border border-red-800/80 px-1.5 py-0.5 rounded text-[10px] font-mono flex items-center space-x-1 text-red-300">
                <ArrowDown className="w-3 h-3 animate-bounce text-red-400" />
                <span className="font-semibold">{threatEvent.direction.replace('_', ' ')}</span>
                {threatEvent.distance_to_fence && (
                  <span className="text-slate-300 ml-1">[{threatEvent.distance_to_fence}m]</span>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* CCTV Bottom Telemetry Bar */}
      <div className="px-3 py-1.5 bg-[#070b16] border-t border-slate-800/90 flex items-center justify-between text-xs font-mono z-10">
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-1.5 text-slate-400 text-[11px]">
            <Radio className="w-3.5 h-3.5 text-cyan-400" />
            <span className="truncate max-w-[260px]">
              {activeCam?.source ? activeCam.source : `RTSP://EDGE-${activeCameraId.toLowerCase()}/LIVE`}
            </span>
          </div>
          {threatEvent?.zone && (
            <div className="px-2 py-0.5 rounded bg-cyan-950/50 border border-cyan-800 text-cyan-300 text-[10px] font-semibold">
              ZONE: {threatEvent.zone}
            </div>
          )}
        </div>

        <div className="flex items-center space-x-2">
          <button
            onClick={() => setIsConfigModalOpen(true)}
            className="flex items-center space-x-1 px-2 py-0.5 rounded bg-slate-800/80 hover:bg-slate-700 text-cyan-300 border border-slate-700 transition text-[11px] font-medium"
          >
            <Settings className="w-3.5 h-3.5 text-cyan-400" />
            <span>Configure Stream</span>
          </button>

          {threatEvent && (
            <button
              onClick={onOpenDetails}
              className="flex items-center space-x-1 px-2 py-0.5 rounded bg-slate-800/90 hover:bg-slate-700 text-slate-200 border border-slate-700 transition text-[11px] font-medium"
            >
              <Eye className="w-3.5 h-3.5 text-cyan-400" />
              <span>Inspect State</span>
            </button>
          )}
        </div>
      </div>

      {/* Stream Configuration Modal */}
      <ConfigureStreamModal
        isOpen={isConfigModalOpen}
        onClose={() => setIsConfigModalOpen(false)}
        initialCamera={activeCam}
        existingCameras={cameras}
        onStreamConfigured={handleStreamConfigured}
      />
    </div>
  );
};

