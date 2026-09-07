import React from 'react';
import { Cpu, HardDrive, ShieldCheck, Radio, Server, Activity, Database } from 'lucide-react';

export const SystemPage: React.FC = () => {
  return (
    <div className="p-6 space-y-4 max-w-7xl mx-auto font-mono text-xs">
      <div className="flex items-center justify-between bg-slate-900/80 p-3 rounded-lg border border-slate-800">
        <div className="flex items-center space-x-2">
          <Cpu className="w-5 h-5 text-cyan-400" />
          <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
            Edge Intelligence Station Health & Subsystem Architecture
          </h2>
        </div>
        <span className="text-emerald-400 bg-emerald-950/80 px-2.5 py-1 rounded border border-emerald-800 font-bold">
          AIR-GAPPED / OFFLINE CAPABLE
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Core Vision Engine */}
        <div className="cmd-panel p-4 bg-[#080d1a] border border-slate-800 rounded-lg space-y-3">
          <div className="flex items-center space-x-2 border-b border-slate-800 pb-2">
            <Activity className="w-4 h-4 text-cyan-400" />
            <span className="font-bold text-slate-100 uppercase">Core AI Pipeline</span>
          </div>
          <div className="space-y-1.5 text-slate-300">
            <div><span className="text-slate-500">DETECTOR:</span> YOLOv8 Edge Ingestion</div>
            <div><span className="text-slate-500">TRACKER:</span> ByteTrack Association</div>
            <div><span className="text-slate-500">CONTEXT:</span> Ray-casting Point-in-Polygon</div>
            <div><span className="text-slate-500">PREDICTION:</span> Estimated Time-to-Fence</div>
            <div><span className="text-slate-500">AVERAGE LATENCY:</span> 1.69 ms</div>
          </div>
        </div>

        {/* Edge Storage & Buffer */}
        <div className="cmd-panel p-4 bg-[#080d1a] border border-slate-800 rounded-lg space-y-3">
          <div className="flex items-center space-x-2 border-b border-slate-800 pb-2">
            <HardDrive className="w-4 h-4 text-amber-400" />
            <span className="font-bold text-slate-100 uppercase">Buffer & Evidence Storage</span>
          </div>
          <div className="space-y-1.5 text-slate-300">
            <div><span className="text-slate-500">CIRCULAR BUFFER:</span> 10s Pre / 10s Post-event</div>
            <div><span className="text-slate-500">LOCAL NVMe STORAGE:</span> 68% utilized (420 GB free)</div>
            <div><span className="text-slate-500">EVIDENCE MINIO:</span> Ready (Local object store)</div>
            <div><span className="text-slate-500">EVENT DEBOUNCE:</span> 10 seconds cooldown</div>
          </div>
        </div>

        {/* Network & Resiliency */}
        <div className="cmd-panel p-4 bg-[#080d1a] border border-slate-800 rounded-lg space-y-3">
          <div className="flex items-center space-x-2 border-b border-slate-800 pb-2">
            <Radio className="w-4 h-4 text-emerald-400" />
            <span className="font-bold text-slate-100 uppercase">Edge Security Resiliency</span>
          </div>
          <div className="space-y-1.5 text-slate-300">
            <div><span className="text-slate-500">INTERNET DEPENDENCY:</span> NONE (Fully Autonomous)</div>
            <div><span className="text-slate-500">RTSP STREAMS:</span> Hardware accelerated decode</div>
            <div><span className="text-slate-500">RECONNECT POLICY:</span> Exponential backoff</div>
            <div><span className="text-slate-500">DEGRADATION MODE:</span> Automatic fallback enabled</div>
          </div>
        </div>
      </div>
    </div>
  );
};
