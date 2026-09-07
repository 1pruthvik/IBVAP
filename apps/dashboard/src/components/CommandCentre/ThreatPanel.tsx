import React, { useEffect, useState } from 'react';
import {
  ShieldAlert,
  Clock,
  Camera,
  CheckCircle2,
  ArrowRight,
  TrendingUp,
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
  const targetScore = threatEvent?.threat_score ?? 15;
  const [animatedScore, setAnimatedScore] = useState<number>(targetScore);

  useEffect(() => {
    let start = animatedScore;
    const end = targetScore;
    if (start === end) return;

    const duration = 350;
    const startTime = performance.now();

    const animateCount = (now: number) => {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      const current = Math.round(start + (end - start) * progress);
      setAnimatedScore(current);

      if (progress < 1) {
        requestAnimationFrame(animateCount);
      }
    };

    const handle = requestAnimationFrame(animateCount);
    return () => cancelAnimationFrame(handle);
  }, [targetScore]);

  const severity = threatEvent?.severity ?? 'LOW';
  const reasons = threatEvent?.human_reasons || ['Baseline normal perimeter activity'];
  const ttfSeconds = threatEvent?.ttf_seconds;
  const distanceToFence = threatEvent?.distance_to_fence ?? 42;
  const bestCamera = threatEvent?.best_evidence_camera || threatEvent?.camera_id || 'CAM-02';

  // Circular gauge parameters
  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (animatedScore / 100) * circumference;

  const getSeverityTheme = () => {
    switch (severity) {
      case 'CRITICAL':
        return {
          text: 'text-red-400',
          stroke: '#ef4444',
          badge: 'bg-red-500/20 text-red-300 border-red-500/50',
          glow: 'shadow-[0_0_12px_rgba(239,68,68,0.25)]',
        };
      case 'HIGH':
        return {
          text: 'text-orange-400',
          stroke: '#f97316',
          badge: 'bg-orange-500/20 text-orange-300 border-orange-500/50',
          glow: 'shadow-[0_0_12px_rgba(249,115,22,0.25)]',
        };
      case 'MEDIUM':
        return {
          text: 'text-amber-400',
          stroke: '#eab308',
          badge: 'bg-amber-500/20 text-amber-300 border-amber-500/50',
          glow: 'shadow-[0_0_10px_rgba(234,179,8,0.2)]',
        };
      default:
        return {
          text: 'text-emerald-400',
          stroke: '#10b981',
          badge: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/50',
          glow: 'shadow-[0_0_10px_rgba(16,185,129,0.2)]',
        };
    }
  };

  const theme = getSeverityTheme();

  return (
    <div className="cmd-panel p-3 flex flex-col justify-between space-y-2.5 h-full bg-[#080d1a] border border-slate-800 rounded-md">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-2">
        <div className="flex items-center space-x-2">
          <ShieldAlert className={`w-4.5 h-4.5 ${theme.text}`} />
          <span className="font-mono text-xs font-bold tracking-wider text-slate-100 uppercase">
            Threat Intelligence
          </span>
        </div>
        <div className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold tracking-wider uppercase border ${theme.badge} ${theme.glow}`}>
          {severity}
        </div>
      </div>

      {/* Radial Threat Score Gauge */}
      <div className="flex items-center justify-center py-0.5">
        <div className="relative flex items-center justify-center">
          <svg className="w-26 h-26 transform -rotate-90">
            {/* Background Track Ring */}
            <circle
              cx="52"
              cy="52"
              r={radius}
              stroke="#1e293b"
              strokeWidth="7"
              fill="transparent"
            />
            {/* Value Ring */}
            <circle
              cx="52"
              cy="52"
              r={radius}
              stroke={theme.stroke}
              strokeWidth="7"
              strokeDasharray={circumference}
              strokeDashoffset={strokeDashoffset}
              strokeLinecap="round"
              fill="transparent"
              className="transition-all duration-500 ease-out"
            />
          </svg>
          <div className="absolute flex flex-col items-center justify-center text-center">
            <span className="text-2xl font-bold font-mono text-slate-100 leading-none">
              {animatedScore}
            </span>
            <span className="text-[9px] font-mono uppercase tracking-widest text-slate-400 mt-1">
              / 100
            </span>
          </div>
        </div>
      </div>

      {/* Compact WHY? Reasoning Section */}
      <div className="space-y-1 flex-1 min-h-[75px]">
        <div className="text-[10px] uppercase font-mono tracking-wider text-slate-400 flex items-center justify-between">
          <span>REASONS</span>
          <span className="text-cyan-400 font-bold">{reasons.length} Signal{reasons.length > 1 ? 's' : ''}</span>
        </div>
        <div className="space-y-1 max-h-28 overflow-y-auto pr-0.5">
          {reasons.map((reason, idx) => (
            <div
              key={idx}
              className="flex items-center space-x-1.5 text-xs bg-slate-900/90 border border-slate-800 px-2 py-1 rounded text-slate-200"
            >
              <CheckCircle2 className="w-3.5 h-3.5 text-cyan-400 flex-shrink-0" />
              <span className="truncate text-[11px] font-mono">{reason}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Estimated Time-to-Fence (TTF) Card */}
      <div className="bg-[#0b1224] border border-cyan-950/90 rounded p-2 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <Clock className="w-4 h-4 text-amber-400 flex-shrink-0" />
          <div>
            <div className="text-[9px] text-slate-400 uppercase font-mono">
              ESTIMATED TIME-TO-FENCE
            </div>
            <div className="text-[10px] font-mono text-slate-300 flex items-center space-x-1 mt-0.5">
              <span>{distanceToFence}m DISTANCE</span>
              <span className="text-slate-500">•</span>
              <span className="text-amber-400 font-semibold">
                {threatEvent?.direction ? threatEvent.direction.replace('_', ' ') : 'STATIONARY'}
              </span>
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
      <div className="bg-slate-900/80 border border-slate-800 rounded p-1.5 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <Camera className="w-4 h-4 text-cyan-400" />
          <div>
            <div className="text-[9px] text-slate-400 uppercase font-mono">
              BEST EVIDENCE
            </div>
            <div className="text-xs font-mono text-cyan-300 font-bold">
              {bestCamera} (94%)
            </div>
          </div>
        </div>
        <button
          onClick={() => onSelectEvidenceCamera?.(bestCamera)}
          className="flex items-center space-x-1 text-[10px] font-mono px-2 py-0.5 rounded bg-cyan-950 hover:bg-cyan-900 text-cyan-300 border border-cyan-800 transition"
        >
          <span>Focus</span>
          <ArrowRight className="w-3 h-3" />
        </button>
      </div>
    </div>
  );
};
