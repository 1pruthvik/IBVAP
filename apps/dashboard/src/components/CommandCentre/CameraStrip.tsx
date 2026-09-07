import React, { useState } from 'react';
import { Camera as CameraIcon, AlertTriangle, ShieldCheck, ChevronLeft, ChevronRight, Filter } from 'lucide-react';
import { Camera } from '../../types/camera';

interface CameraStripProps {
  cameras: Camera[];
  activeCameraId: string;
  onSelectCamera: (cameraId: string) => void;
}

export const CameraStrip: React.FC<CameraStripProps> = ({
  cameras,
  activeCameraId,
  onSelectCamera,
}) => {
  const [filterMode, setFilterMode] = useState<'ALL' | 'THREATS' | 'SEC1_2' | 'SEC3_4'>('ALL');
  const scrollContainerRef = React.useRef<HTMLDivElement>(null);

  const scrollLeft = () => {
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollBy({ left: -280, behavior: 'smooth' });
    }
  };

  const scrollRight = () => {
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollBy({ left: 280, behavior: 'smooth' });
    }
  };

  const filteredCameras = cameras.filter((cam) => {
    if (filterMode === 'THREATS') return (cam.threat_score ?? 0) >= 40;
    if (filterMode === 'SEC1_2') return ['Sector 1A', 'Sector 1B', 'Sector 1C', 'Sector 2A', 'Sector 2B', 'Sector 2C'].includes(cam.location);
    if (filterMode === 'SEC3_4') return ['Sector 3A', 'Sector 3B', 'Sector 3C', 'Sector 4A', 'Sector 4B', 'Sector 4C'].includes(cam.location);
    return true;
  });

  return (
    <div className="space-y-1.5">
      {/* Sector & Priority Filter Bar */}
      <div className="flex items-center justify-between text-xs font-mono px-1">
        <div className="flex items-center space-x-2">
          <span className="text-slate-400 text-[11px] flex items-center">
            <Filter className="w-3 h-3 mr-1 text-cyan-400" />
            CAMERA NETWORK ({filteredCameras.length}/{cameras.length}):
          </span>
          <div className="flex items-center space-x-1 bg-slate-900/90 border border-slate-800 p-0.5 rounded">
            {[
              { id: 'ALL', label: 'All (24)' },
              { id: 'THREATS', label: 'Threats (2)' },
              { id: 'SEC1_2', label: 'Sector 1-2' },
              { id: 'SEC3_4', label: 'Sector 3-4' },
            ].map((f) => (
              <button
                key={f.id}
                onClick={() => setFilterMode(f.id as any)}
                className={`px-2 py-0.5 rounded text-[10px] transition ${
                  filterMode === f.id
                    ? 'bg-cyan-950 text-cyan-300 border border-cyan-700/60 font-bold'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>

        {/* Scroll Controls */}
        <div className="flex items-center space-x-1">
          <button
            onClick={scrollLeft}
            className="p-1 rounded bg-slate-900 border border-slate-800 hover:bg-slate-800 text-slate-300 transition"
            title="Scroll Left"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={scrollRight}
            className="p-1 rounded bg-slate-900 border border-slate-800 hover:bg-slate-800 text-slate-300 transition"
            title="Scroll Right"
          >
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Horizontal Camera Strip */}
      <div
        ref={scrollContainerRef}
        className="flex items-center space-x-2.5 overflow-x-auto py-1 scroll-smooth"
      >
        {filteredCameras.map((cam) => {
          const isSelected = cam.camera_id === activeCameraId;
          const isThreat = (cam.threat_score ?? 0) >= 50;

          return (
            <button
              key={cam.camera_id}
              onClick={() => onSelectCamera(cam.camera_id)}
              className={`flex-shrink-0 min-w-[155px] p-2 rounded-md border text-left transition-all ${
                isSelected
                  ? 'bg-slate-800/95 border-cyan-500/60 shadow-[0_0_10px_rgba(6,182,212,0.15)] ring-1 ring-cyan-500/40'
                  : 'bg-slate-900/60 border-slate-800 hover:border-slate-700 hover:bg-slate-800/50'
              }`}
            >
              <div className="flex items-center justify-between text-xs font-mono">
                <div className="flex items-center space-x-1.5">
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${
                      cam.status === 'online' ? 'bg-emerald-500' : 'bg-red-500'
                    }`}
                  />
                  <span className={`font-bold ${isSelected ? 'text-cyan-300' : 'text-slate-200'}`}>
                    {cam.camera_id}
                  </span>
                </div>
                <span className="text-[10px] text-slate-400">{cam.fps} FPS</span>
              </div>

              <div className="mt-1 flex items-center justify-between text-[11px] font-mono">
                <span className="text-slate-400 truncate max-w-[85px]">{cam.name}</span>
                {isThreat ? (
                  <span className="px-1.5 py-0.2 rounded bg-red-950 text-red-400 text-[10px] border border-red-800/80 font-bold animate-pulse">
                    {cam.threat_score} {cam.threat_severity}
                  </span>
                ) : (
                  <span className="px-1.5 py-0.2 rounded bg-slate-800 text-slate-400 text-[10px]">
                    NORMAL
                  </span>
                )}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
