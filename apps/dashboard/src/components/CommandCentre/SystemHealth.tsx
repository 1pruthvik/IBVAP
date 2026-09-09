import React from 'react';
import { Activity, WifiOff } from 'lucide-react';

export const SystemHealth: React.FC = () => {
  return (
    <div className="cmd-panel p-2.5 bg-[#080d1a] border border-slate-800 rounded-md flex flex-col justify-between h-full text-xs font-mono overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-1.5 mb-1">
        <div className="flex items-center space-x-1.5">
          <Activity className="w-3.5 h-3.5 text-emerald-400" />
          <span className="text-xs font-bold tracking-wider text-slate-100 uppercase">
            System Telemetry
          </span>
        </div>
        <span className="text-[9px] text-emerald-400 bg-emerald-950/80 px-1.5 py-0.5 rounded border border-emerald-800/60 font-semibold">
          EDGE OPERATIONAL
        </span>
      </div>

      <div className="grid grid-cols-2 gap-1.5 my-0.5">
        <div className="bg-slate-950/80 p-1.5 rounded border border-slate-800">
          <div className="text-[8px] text-slate-400">CAMERAS</div>
          <div className="text-xs font-bold text-slate-200">24 / 24 ONLINE</div>
        </div>

        <div className="bg-slate-950/80 p-1.5 rounded border border-slate-800">
          <div className="text-[8px] text-slate-400">AI INFERENCE</div>
          <div className="text-xs font-bold text-cyan-400">1.69 ms LATENCY</div>
        </div>

        <div className="bg-slate-950/80 p-1.5 rounded border border-slate-800">
          <div className="text-[8px] text-slate-400">STORAGE BUFFER</div>
          <div className="text-xs font-bold text-slate-200">68% / 10s PRE-EVT</div>
        </div>

        <div className="bg-slate-950/80 p-1.5 rounded border border-slate-800">
          <div className="text-[8px] text-slate-400">OPERATING MODE</div>
          <div className="text-xs font-bold text-emerald-400">EDGE / AIR-GAPPED</div>
        </div>
      </div>

      <div className="pt-1 border-t border-slate-800/80 text-[9px] text-slate-400 flex items-center justify-between">
        <span className="flex items-center text-emerald-400">
          <WifiOff className="w-2.5 h-2.5 mr-1" /> INTERNET: NOT REQUIRED
        </span>
        <span className="text-slate-300">GPU: CUDA / 38°C</span>
      </div>
    </div>
  );
};
