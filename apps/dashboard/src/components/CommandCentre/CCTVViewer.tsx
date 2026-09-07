import React, { useEffect, useRef, useState } from 'react';
import { Camera, Maximize2, ShieldAlert, Crosshair, ArrowDown, Eye, Radio } from 'lucide-react';
import { ThreatEvent } from '../../types/threat';

interface CCTVViewerProps {
  activeCameraId: string;
  threatEvent?: ThreatEvent | null;
  onOpenDetails?: () => void;
}

export const CCTVViewer: React.FC<CCTVViewerProps> = ({
  activeCameraId,
  threatEvent,
  onOpenDetails,
}) => {
  const [liveTimestamp, setLiveTimestamp] = useState<string>('');
  const [isFullscreen, setIsFullscreen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const timer = setInterval(() => {
      setLiveTimestamp(new Date().toISOString().replace('T', ' ').slice(0, 19));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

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

  const hasActiveThreat = threatEvent && threatEvent.threat_score >= 50;

  return (
    <div
      ref={containerRef}
      className="cmd-panel relative overflow-hidden flex flex-col h-full bg-[#050811] border border-slate-800/80 rounded-lg group"
    >
      {/* CCTV Top Stream Overlay */}
      <div className="absolute top-0 left-0 right-0 p-3 bg-gradient-to-b from-black/80 via-black/40 to-transparent z-20 flex items-center justify-between text-xs font-mono">
        <div className="flex items-center space-x-2">
          <div className="flex items-center space-x-1 px-2 py-0.5 rounded bg-red-950/80 border border-red-800 text-red-400">
            <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-pulse" />
            <span className="text-[10px] font-bold tracking-widest">LIVE CCTV</span>
          </div>
          <span className="text-slate-200 font-bold tracking-wide">{activeCameraId}</span>
          <span className="text-slate-400">|</span>
          <span className="text-cyan-400">SECTOR {activeCameraId.replace('CAM-', '0')}</span>
        </div>

        <div className="flex items-center space-x-3 text-slate-400">
          <span className="text-slate-300">{liveTimestamp}</span>
          <span className="text-emerald-400 font-medium">25.0 FPS</span>
          <button
            onClick={toggleFullscreen}
            className="p-1 rounded hover:bg-slate-800 text-slate-300 hover:text-white transition"
            title="Toggle Fullscreen"
          >
            <Maximize2 className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Main Video Screen with Canvas / Realistic Surveillance Simulation */}
      <div className="relative flex-1 bg-[#060913] flex items-center justify-center overflow-hidden">
        {/* Background Grid & Perimeter Video Feed Simulation */}
        <div className="absolute inset-0 opacity-20 bg-[radial-gradient(#1e293b_1px,transparent_1px)] [background-size:16px_16px]" />
        
        {/* Synthetic CCTV Background Terrain / Road / Fence Graphic */}
        <svg className="absolute inset-0 w-full h-full" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none">
          {/* Horizon & Sky */}
          <rect x="0" y="0" width="100%" height="45%" fill="#0a101f" opacity="0.4" />
          <line x1="0" y1="45%" x2="100%" y2="45%" stroke="#1e293b" strokeWidth="1" strokeDasharray="4 4" />

          {/* Buffer Zone Polygon */}
          <polygon
            points="100,220 550,220 580,480 80,480"
            fill={hasActiveThreat ? "rgba(239, 68, 68, 0.08)" : "rgba(6, 182, 212, 0.04)"}
            stroke={hasActiveThreat ? "rgba(239, 68, 68, 0.4)" : "rgba(6, 182, 212, 0.2)"}
            strokeWidth="1"
            strokeDasharray="6 4"
          />

          {/* Virtual Fence Line at Y=75% */}
          <line
            x1="0"
            y1="75%"
            x2="100%"
            y2="75%"
            stroke="#ef4444"
            strokeWidth="2.5"
            strokeDasharray="8 4"
            opacity="0.85"
          />
        </svg>

        {/* Reticle / Technical Surveillance Overlays */}
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 pointer-events-none opacity-25">
          <Crosshair className="w-16 h-16 text-cyan-400" />
        </div>

        {/* Virtual Fence Overlay Banner */}
        <div className="absolute bottom-[23%] left-4 bg-red-950/80 border border-red-700/80 text-red-300 px-2 py-0.5 rounded text-[10px] font-mono tracking-wider flex items-center space-x-1">
          <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-ping" />
          <span>VIRTUAL FENCE LINE: SECTOR BOUNDARY</span>
        </div>

        {/* Dynamic Bounding Box Overlay for Active Track */}
        {threatEvent && (
          <div
            className={`absolute transition-all duration-300 border-2 rounded-sm ${
              threatEvent.threat_score >= 80
                ? 'border-red-500 bg-red-500/10 shadow-[0_0_15px_rgba(239,68,68,0.3)]'
                : threatEvent.threat_score >= 50
                ? 'border-amber-500 bg-amber-500/10'
                : 'border-cyan-400 bg-cyan-400/10'
            }`}
            style={{
              left: '42%',
              top: '38%',
              width: '16%',
              height: '32%',
            }}
          >
            {/* Corner Targeting Brackets */}
            <div className="absolute -top-1.5 -left-1.5 w-3 h-3 border-t-2 border-l-2 border-white" />
            <div className="absolute -top-1.5 -right-1.5 w-3 h-3 border-t-2 border-r-2 border-white" />
            <div className="absolute -bottom-1.5 -left-1.5 w-3 h-3 border-b-2 border-l-2 border-white" />
            <div className="absolute -bottom-1.5 -right-1.5 w-3 h-3 border-b-2 border-r-2 border-white" />

            {/* Entity Surveillance Tag Header */}
            <div className="absolute -top-7 left-0 whitespace-nowrap bg-slate-900/90 border border-slate-700 px-1.5 py-0.5 rounded text-[10px] font-mono flex items-center space-x-1.5 text-slate-200">
              <span className="font-bold text-cyan-400">{threatEvent.track_id}</span>
              <span className="text-slate-400">({(threatEvent.confidence * 100).toFixed(0)}%)</span>
              <span className="uppercase text-amber-300 text-[9px]">{threatEvent.object_type}</span>
            </div>

            {/* Approach Vector & Estimated Distance Badge */}
            {threatEvent.direction && (
              <div className="absolute -bottom-7 left-0 whitespace-nowrap bg-red-950/90 border border-red-800/80 px-1.5 py-0.5 rounded text-[10px] font-mono flex items-center space-x-1 text-red-300">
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
      <div className="p-2.5 bg-[#090d1a] border-t border-slate-800 flex items-center justify-between text-xs font-mono">
        <div className="flex items-center space-x-4">
          <div className="flex items-center space-x-1 text-slate-400">
            <Radio className="w-3.5 h-3.5 text-cyan-400" />
            <span>RTSP://EDGE-{activeCameraId.toLowerCase()}/STREAM1</span>
          </div>
          {threatEvent?.zone && (
            <div className="px-2 py-0.5 rounded bg-cyan-950/50 border border-cyan-800 text-cyan-300 text-[11px]">
              ZONE: {threatEvent.zone}
            </div>
          )}
        </div>

        {threatEvent && (
          <button
            onClick={onOpenDetails}
            className="flex items-center space-x-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition text-[11px]"
          >
            <Eye className="w-3.5 h-3.5 text-cyan-400" />
            <span>Inspect Threat State</span>
          </button>
        )}
      </div>
    </div>
  );
};
