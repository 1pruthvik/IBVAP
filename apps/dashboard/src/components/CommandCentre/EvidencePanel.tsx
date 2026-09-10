import React from 'react';
import { Camera, CheckCircle2, Sparkles, ArrowRight } from 'lucide-react';
import { ThreatEvent } from '../../types/threat';

interface EvidencePanelProps {
  threatEvent?: ThreatEvent | null;
  onSelectCamera?: (cameraId: string) => void;
}

export const EvidencePanel: React.FC<EvidencePanelProps> = ({
  threatEvent,
  onSelectCamera,
}) => {
  const bestCam = threatEvent?.best_evidence_camera || 'CAM-02';
  const qualityScore = threatEvent?.metadata?.best_evidence_score || 0.94;
  const factors = [
    'Higher object resolution (280×140 px)',
    'Optimal angle & low occlusion (<5%)',
    'Sharp image contrast (Laplacian 412)',
  ];

  return (
    <div className="cmd-panel p-2.5 bg-[#080d1a] border border-slate-800 rounded-md flex flex-col h-full justify-between overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-1.5 mb-1">
        <div className="flex items-center space-x-1.5">
          <Camera className="w-3.5 h-3.5 text-cyan-400" />
          <span className="font-mono text-xs font-bold tracking-wider text-slate-100 uppercase">
            Best Evidence
          </span>
        </div>
        <span className="text-[9px] font-mono text-emerald-400 bg-emerald-950/80 px-1.5 py-0.5 rounded border border-emerald-800/60 font-semibold">
          94% QUALITY
        </span>
      </div>

      {/* Snapshot Preview with Simulated Evidence Crop */}
      <div className="relative rounded bg-[#050811] border border-slate-800 overflow-hidden h-20 flex items-center justify-center my-0.5 group">
        <div className="flex flex-col items-center justify-center text-center p-1">
          <div className="w-8 h-10 border border-dashed border-cyan-500/70 rounded bg-cyan-950/40 flex items-center justify-center mb-0.5 shadow-[0_0_8px_rgba(6,182,212,0.15)]">
            <span className="text-[9px] font-mono text-cyan-300 font-bold">P-104</span>
          </div>
          <span className="text-[8px] font-mono text-slate-400">OPTIMAL FORENSIC ANGLE</span>
        </div>

        <div className="absolute bottom-1 left-1.5 bg-slate-950/90 border border-slate-700 px-1 py-0.2 rounded text-[9px] font-mono text-cyan-300 font-bold">
          SOURCE: {bestCam}
        </div>
      </div>

      {/* Forensic Explanations */}
      <div className="space-y-0.5 my-0.5 text-[9px] font-mono text-slate-300">
        {factors.map((factor, idx) => (
          <div key={idx} className="flex items-center space-x-1 truncate">
            <CheckCircle2 className="w-2.5 h-2.5 text-cyan-400 flex-shrink-0" />
            <span className="truncate">{factor}</span>
          </div>
        ))}
      </div>

      {/* Action footer */}
      <div className="pt-1 border-t border-slate-800/80 flex items-center justify-between text-[9px] font-mono text-slate-400">
        <span className="flex items-center text-cyan-400">
          <Sparkles className="w-2.5 h-2.5 mr-1" /> Multi-Cam Ranking
        </span>
        <button
          onClick={() => onSelectCamera?.(bestCam)}
          className="text-cyan-300 hover:text-cyan-200 hover:underline flex items-center space-x-0.5 cursor-pointer font-semibold"
        >
          <span>Focus Stream</span>
          <ArrowRight className="w-2.5 h-2.5" />
        </button>
      </div>
    </div>
  );
};
