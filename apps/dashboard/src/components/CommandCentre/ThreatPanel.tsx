import React from 'react';
import {
  ShieldAlert,
  Clock,
  Camera,
  CheckCircle2,
  AlertOctagon,
  TrendingUp,
  MapPin,
  Moon,
  Footprints,
  Maximize,
  ArrowRight,
} from 'lucide-react';
import { ThreatEvent } from '../../types/threat';

interface ThreatPanelProps {
  threatEvent?: ThreatEvent | null;
  onSelectEvidenceCamera?: (cameraId: string) => void;
  onOpenDetails?: () => void;
}

export const ThreatPanel: React.FC<ThreatPanelProps> = ({
  threatEvent,
  onSelectEvidenceCamera,
  onOpenDetails,
}) => {
  const score = threatEvent?.threat_score ?? 15;
  const severity = threatEvent?.severity ?? 'LOW';
  const reasons = threatEvent?.human_reasons || ['Baseline normal perimeter activity'];
  const ttfSeconds = threatEvent?.ttf_seconds;
  const bestCamera = threatEvent?.best_evidence_camera || threatEvent?.camera_id || 'CAM-01';

  // Circular gauge parameters
  const radius = 48;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (score / 100) * circumference;

  const getSeverityColors = () => {
    switch (severity) {
      case 'CRITICAL':
        return {
          text: 'text-red-400',
          bg: 'bg-red-950/80',
          border: 'border-red-800',
          stroke: '#ef4444',
          badge: 'bg-red-500/20 text-red-300 border-red-500/50',
        };
      case 'HIGH':
        return {
          text: 'text-orange-400',
          bg: 'bg-orange-950/80',
          border: 'border-orange-800',
          stroke: '#f97316',
          badge: 'bg-orange-500/20 text-orange-300 border-orange-500/50',
        };
      case 'MEDIUM':
        return {
          text: 'text-amber-400',
          bg: 'bg-amber-950/80',
          border: 'border-amber-800',
          stroke: '#eab308',
          badge: 'bg-amber-500/20 text-amber-300 border-amber-500/50',
        };
      default:
        return {
          text: 'text-emerald-400',
          bg: 'bg-emerald-950/80',
          border: 'border-emerald-800',
          stroke: '#10b981',
          badge: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/50',
        };
    }
  };

  const colors = getSeverityColors();

  return (
    <div className="cmd-panel p-4 flex flex-col justify-between space-y-4 h-full bg-[#080d1a] border border-slate-800">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-2.5">
        <div className="flex items-center space-x-2">
          <ShieldAlert className={`w-4.5 h-4.5 ${colors.text}`} />
          <span className="font-mono text-xs font-bold tracking-wider text-slate-200 uppercase">
            Threat Intelligence
          </span>
        </div>
        <div className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold tracking-wider uppercase border ${colors.badge}`}>
          {severity}
        </div>
      </div>

      {/* Radial Threat Score Gauge */}
      <div className="flex items-center justify-center my-1">
        <div className="relative flex items-center justify-center">
          <svg className="w-28 h-28 transform -rotate-90">
            {/* Background Ring */}
            <circle
              cx="56"
              cy="56"
              r={radius}
              stroke="#1e293b"
              strokeWidth="8"
              fill="transparent"
            />
            {/* Value Ring */}
            <circle
              cx="56"
              cy="56"
              r={radius}
              stroke={colors.stroke}
              strokeWidth="8"
              strokeDasharray={circumference}
              strokeDashoffset={strokeDashoffset}
              strokeLinecap="round"
              fill="transparent"
              className="transition-all duration-700 ease-out"
            />
          </svg>
          <div className="absolute flex flex-col items-center justify-center text-center">
            <span className="text-3xl font-bold font-mono text-slate-100 leading-none">
              {score}
            </span>
            <span className="text-[9px] font-mono uppercase tracking-widest text-slate-400 mt-0.5">
              THREAT SCORE
            </span>
          </div>
        </div>
      </div>

      {/* Explainable Reasons */}
      <div className="space-y-1.5 flex-1">
        <div className="text-[10px] uppercase font-mono tracking-wider text-slate-400 flex items-center justify-between">
          <span>Explainable Reasons</span>
          <span className="text-cyan-400 font-bold">{reasons.length} Signal{reasons.length > 1 ? 's' : ''}</span>
        </div>
        <div className="space-y-1 max-h-36 overflow-y-auto pr-1">
          {reasons.map((reason, idx) => (
            <div
              key={idx}
              className="flex items-center space-x-2 text-xs bg-slate-900/90 border border-slate-800/80 px-2.5 py-1 rounded text-slate-300"
            >
              <CheckCircle2 className="w-3.5 h-3.5 text-cyan-400 flex-shrink-0" />
              <span className="truncate">{reason}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Estimated Time-to-Fence (TTF) Card */}
      <div className="bg-[#0b1224] border border-cyan-950 rounded p-2.5 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <Clock className="w-4 h-4 text-amber-400" />
          <div>
            <div className="text-[10px] text-slate-400 uppercase font-mono">
              ESTIMATED TIME-TO-FENCE
            </div>
            <div className="text-xs font-mono text-slate-300">
              {threatEvent?.direction ? threatEvent.direction.replace('_', ' ') : 'Stationary'}
            </div>
          </div>
        </div>
        <div className="text-right font-mono">
          <span className="text-lg font-bold text-amber-400">
            {ttfSeconds !== undefined && ttfSeconds !== null ? `${ttfSeconds}s` : 'N/A'}
          </span>
        </div>
      </div>

      {/* Best Evidence Card */}
      <div className="bg-slate-900/80 border border-slate-800 rounded p-2.5 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <Camera className="w-4 h-4 text-cyan-400" />
          <div>
            <div className="text-[10px] text-slate-400 uppercase font-mono">
              BEST EVIDENCE
            </div>
            <div className="text-xs font-mono text-cyan-300 font-bold">
              {bestCamera}
            </div>
          </div>
        </div>
        <button
          onClick={() => onSelectEvidenceCamera?.(bestCamera)}
          className="flex items-center space-x-1 text-[11px] font-mono px-2 py-1 rounded bg-cyan-950 hover:bg-cyan-900 text-cyan-300 border border-cyan-800 transition"
        >
          <span>Switch</span>
          <ArrowRight className="w-3 h-3" />
        </button>
      </div>
    </div>
  );
};
