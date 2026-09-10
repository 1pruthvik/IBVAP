import React from 'react';
import { Video, Activity, Wifi, ShieldAlert } from 'lucide-react';
import { Camera } from '../types/camera';

interface CamerasPageProps {
  cameras: Camera[];
  onSelectCamera: (cameraId: string) => void;
}

export const CamerasPage: React.FC<CamerasPageProps> = ({ cameras, onSelectCamera }) => {
  return (
    <div className="p-6 space-y-4 max-w-7xl mx-auto font-mono">
      <div className="flex items-center justify-between bg-slate-900/80 p-3 rounded-lg border border-slate-800">
        <div className="flex items-center space-x-2">
          <Video className="w-5 h-5 text-cyan-400" />
          <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
            Perimeter CCTV Camera Infrastructure (24 Registered Streams)
          </h2>
        </div>
        <span className="text-xs text-emerald-400 bg-emerald-950/80 px-2.5 py-1 rounded border border-emerald-800">
          ALL CAMERAS ONLINE
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {cameras.map((cam) => (
          <div
            key={cam.camera_id}
            onClick={() => onSelectCamera(cam.camera_id)}
            className="cmd-panel p-4 bg-[#080d1a] border border-slate-800 hover:border-cyan-500/60 transition cursor-pointer flex flex-col justify-between space-y-3 rounded-lg"
          >
            <div className="flex items-center justify-between">
              <span className="font-bold text-slate-100 text-sm">{cam.camera_id}</span>
              <span className="w-2 h-2 rounded-full bg-emerald-500 pulse-online" />
            </div>

            <div className="space-y-1 text-xs text-slate-400">
              <div><span className="text-slate-500">NAME:</span> <span className="text-slate-200">{cam.name}</span></div>
              <div><span className="text-slate-500">LOCATION:</span> <span className="text-slate-200">{cam.location}</span></div>
              <div><span className="text-slate-500">FRAME RATE:</span> <span className="text-cyan-400">{cam.fps} FPS</span></div>
              <div><span className="text-slate-500">LATENCY:</span> <span className="text-slate-300">{cam.latency_ms} ms</span></div>
            </div>

            <div className="pt-2 border-t border-slate-800 flex items-center justify-between text-xs">
              <span className="text-slate-500">STATE:</span>
              <span className="text-emerald-400 font-bold uppercase">{cam.status}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
