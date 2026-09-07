import React from 'react';
import { Camera, CheckCircle2, ShieldCheck, Sparkles } from 'lucide-react';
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
  const explanation = threatEvent?.metadata?.best_evidence_explanation || 'Selected CAM-02 based on higher object resolution, better image sharpness, and low occlusion';

  return (
    <div className="cmd-panel p-3 bg-[#080d1a] border border-slate-800 rounded-lg flex flex-col h-full justify-between">
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-2 mb-2">
        <div className="flex items-center space-x-2">
          <Camera className="w-4 h-4 text-cyan-400" />
          <span className="font-mono text-xs font-bold tracking-wider text-slate-200 uppercase">
            Best Evidence
          </span>
        </div>
        <span className="text-[10px] font-mono text-cyan-400 bg-cyan-950 px-1.5 py-0.5 rounded border border-cyan-800">
          AI RANKED
        </span>
      </div>

      {/* Snapshot Preview with Simulated Evidence Crop */}
      <div className="relative rounded bg-[#050811] border border-slate-800 overflow-hidden h-28 flex items-center justify-center my-1 group">
        {/* Synthetic Crop Silhouette */}
        <div className="flex flex-col items-center justify-center text-center p-2">
          <div className="w-12 h-16 border border-dashed border-cyan-500/60 rounded bg-cyan-950/30 flex items-center justify-center mb-1">
            <span className="text-[10px] font-mono text-cyan-400 font-bold">P-104</span>
          </div>
          <span className="text-[10px] font-mono text-slate-400">OPTIMAL ANGLE SNAPSHOT</span>
        </div>

        {/* Quality Score Badge */}
        <div className="absolute top-1.5 right-1.5 bg-slate-900/90 border border-slate-700 px-1.5 py-0.5 rounded text-[10px] font-mono text-emerald-400">
          QUALITY: {(qualityScore * 100).toFixed(0)}%
        </div>

        <div className="absolute bottom-1.5 left-1.5 bg-slate-900/90 border border-slate-700 px-1.5 py-0.5 rounded text-[10px] font-mono text-slate-200">
          SOURCE: {bestCam}
        </div>
      </div>

      {/* Explanation Reasons */}
      <div className="space-y-1 my-1 text-[11px] font-mono text-slate-300">
        <p className="text-[10px] text-slate-400 uppercase">Selection Factor:</p>
        <p className="text-[11px] text-slate-300 leading-tight bg-slate-900/60 p-1.5 rounded border border-slate-800/80">
          {explanation}
        </p>
      </div>

      {/* Demo Evidence Disclaimer / Action */}
      <div className="pt-2 border-t border-slate-800/80 flex items-center justify-between text-[10px] font-mono text-slate-400">
        <span className="flex items-center text-cyan-400">
          <Sparkles className="w-3 h-3 mr-1" /> Multi-Cam Ranking
        </span>
        <button
          onClick={() => onSelectCamera?.(bestCam)}
          className="text-cyan-300 hover:underline cursor-pointer"
        >
          View Stream →
        </button>
      </div>
    </div>
  );
};
