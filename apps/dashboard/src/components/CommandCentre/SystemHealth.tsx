import React from 'react';
import { Cpu, HardDrive, Radio, ShieldCheck, Activity } from 'lucide-react';

export const SystemHealth: React.FC = () => {
  return (
    <div className="cmd-panel p-3 bg-[#080d1a] border border-slate-800 rounded-lg flex flex-col justify-between h-full text-xs font-mono">
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-2 mb-2">
        <div className="flex items-center space-x-2">
          <Activity className="w-4 h-4 text-emerald-400" />
          <span className="text-xs font-bold tracking-wider text-slate-200 uppercase">
            System Telemetry
          </span>
        </div>
        <span className="text-[10px] text-emerald-400 bg-emerald-950 px-1.5 py-0.5 rounded border border-emerald-800">
          OPERATIONAL
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2 my-1">
        <div className="bg-slate-900/80 p-2 rounded border border-slate-800">
          <div className="text-[10px] text-slate-400">CAMERAS</div>
          <div className="text-sm font-bold text-slate-200">24 / 24 ACTIVE</div>
        </div>

        <div className="bg-slate-900/80 p-2 rounded border border-slate-800">
          <div className="text-[10px] text-slate-400">AI INFERENCE</div>
          <div className="text-sm font-bold text-cyan-400">1.69 ms LATENCY</div>
        </div>

        <div className="bg-slate-900/80 p-2 rounded border border-slate-800">
          <div className="text-[10px] text-slate-400">CIRCULAR BUFFER</div>
          <div className="text-sm font-bold text-slate-200">68% / 10s PRE-EVT</div>
        </div>

        <div className="bg-slate-900/80 p-2 rounded border border-slate-800">
          <div className="text-[10px] text-slate-400">NETWORK MODE</div>
          <div className="text-sm font-bold text-emerald-400">EDGE AIR-GAPPED</div>
        </div>
      </div>

      <div className="pt-2 border-t border-slate-800/80 text-[10px] text-slate-400 flex items-center justify-between">
        <span>INTERNET: NOT REQUIRED</span>
        <span className="text-slate-300">GPU: CUDA / 38°C</span>
      </div>
    </div>
  );
};
