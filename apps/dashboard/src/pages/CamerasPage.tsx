import React, { useState } from 'react';
import { Video, Plus, Settings, Radio, ExternalLink } from 'lucide-react';
import { Camera } from '../types/camera';
import { ConfigureStreamModal } from '../components/CommandCentre/ConfigureStreamModal';

interface CamerasPageProps {
  cameras: Camera[];
  onSelectCamera: (cameraId: string) => void;
  onStreamConfigured?: (cam: Camera) => void;
}

export const CamerasPage: React.FC<CamerasPageProps> = ({ cameras, onSelectCamera, onStreamConfigured }) => {
  const [selectedCam, setSelectedCam] = useState<Camera | null>(null);
  const [isModalOpen, setIsModalOpen] = useState<boolean>(false);

  const handleOpenAdd = () => {
    setSelectedCam(null);
    setIsModalOpen(true);
  };

  const handleOpenEdit = (e: React.MouseEvent, cam: Camera) => {
    e.stopPropagation();
    setSelectedCam(cam);
    setIsModalOpen(true);
  };

  const handleSaved = (cam: Camera) => {
    if (onStreamConfigured) onStreamConfigured(cam);
  };

  return (
    <div className="p-6 space-y-4 max-w-7xl mx-auto font-mono">
      <div className="flex items-center justify-between bg-slate-900/80 p-3 rounded-lg border border-slate-800">
        <div className="flex items-center space-x-2">
          <Video className="w-5 h-5 text-cyan-400" />
          <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
            Perimeter CCTV Camera Infrastructure ({cameras.length} Registered Streams)
          </h2>
        </div>
        <div className="flex items-center space-x-3">
          <button
            onClick={handleOpenAdd}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold transition shadow-[0_0_12px_rgba(6,182,212,0.3)]"
          >
            <Plus className="w-4 h-4" />
            <span>Input Live Stream (RTSP / Webcam)</span>
          </button>
          <span className="text-xs text-emerald-400 bg-emerald-950/80 px-2.5 py-1 rounded border border-emerald-800">
            ALL ONLINE
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {cameras.map((cam) => (
          <div
            key={cam.camera_id}
            onClick={() => onSelectCamera(cam.camera_id)}
            className="cmd-panel p-4 bg-[#080d1a] border border-slate-800 hover:border-cyan-500/60 transition cursor-pointer flex flex-col justify-between space-y-3 rounded-lg group"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="font-bold text-slate-100 text-sm">{cam.camera_id}</span>
                <span className="text-slate-500 text-xs">|</span>
                <span className="text-cyan-400 text-xs font-medium truncate max-w-[160px]">{cam.name}</span>
              </div>
              <div className="flex items-center space-x-1.5">
                <button
                  onClick={(e) => handleOpenEdit(e, cam)}
                  className="p-1 rounded hover:bg-slate-800 text-slate-400 hover:text-cyan-300 transition"
                  title="Configure RTSP Stream"
                >
                  <Settings className="w-3.5 h-3.5" />
                </button>
                <span className="w-2 h-2 rounded-full bg-emerald-500 pulse-online" />
              </div>
            </div>

            <div className="space-y-1.5 text-xs text-slate-400 bg-slate-950/60 p-2 rounded border border-slate-800/80">
              <div className="flex items-center justify-between">
                <span className="text-slate-500">SOURCE:</span>
                <span className="text-cyan-300 font-mono text-[11px] truncate max-w-[180px]">
                  {cam.source || '0 (Webcam)'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500">LOCATION:</span>
                <span className="text-slate-200">{cam.location || 'Border Sector'}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500">FRAME RATE:</span>
                <span className="text-emerald-400 font-bold">{cam.fps || 25} FPS</span>
              </div>
            </div>

            <div className="pt-2 border-t border-slate-800 flex items-center justify-between text-xs">
              <span className="text-slate-500">STATE:</span>
              <div className="flex items-center space-x-2">
                <span className="text-emerald-400 font-bold uppercase">{cam.status || 'ONLINE'}</span>
                <button
                  onClick={(e) => handleOpenEdit(e, cam)}
                  className="text-[10px] text-cyan-400 hover:underline flex items-center space-x-0.5"
                >
                  <span>Edit</span>
                  <ExternalLink className="w-2.5 h-2.5" />
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>

      <ConfigureStreamModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        initialCamera={selectedCam}
        existingCameras={cameras}
        onStreamConfigured={handleSaved}
      />
    </div>
  );
};

