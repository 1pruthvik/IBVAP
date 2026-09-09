import React from 'react';
import { X, ShieldAlert, CheckCircle2 } from 'lucide-react';
import { ThreatEvent } from '../../types/threat';

interface EventDetailsModalProps {
  event: ThreatEvent | null;
  onClose: () => void;
}

export const EventDetailsModal: React.FC<EventDetailsModalProps> = ({ event, onClose }) => {
  if (!event) return null;

  const isHigh = event.threat_score >= 70;
  const isMed = event.threat_score >= 40 && event.threat_score < 70;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4 animate-in fade-in duration-200">
      <div className="bg-[#080d1a] border border-slate-700/80 rounded-lg max-w-xl w-full p-4 shadow-2xl space-y-3 font-mono text-xs">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-2">
          <div className="flex items-center space-x-2">
            <ShieldAlert className={`w-5 h-5 ${isHigh ? 'text-red-400' : isMed ? 'text-amber-400' : 'text-emerald-400'}`} />
            <div>
              <span className="text-sm font-bold text-slate-100 tracking-wider">
                THREAT EVENT AUDIT — {event.event_id}
              </span>
              <p className="text-[10px] text-slate-400">Forensic Incident Drilldown & Explainability Vector</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded bg-slate-900 border border-slate-800 hover:bg-slate-800 text-slate-400 hover:text-white transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Core Metrics Grid */}
        <div className="grid grid-cols-3 gap-2">
          <div className="bg-slate-950/90 p-2 rounded border border-slate-800">
            <span className="text-[9px] text-slate-400">THREAT SCORE</span>
            <div className={`text-lg font-bold ${isHigh ? 'text-red-400' : isMed ? 'text-amber-400' : 'text-emerald-400'}`}>
              {event.threat_score} / 100
            </div>
          </div>
          <div className="bg-slate-950/90 p-2 rounded border border-slate-800">
            <span className="text-[9px] text-slate-400">SEVERITY LEVEL</span>
            <div className={`text-lg font-bold ${isHigh ? 'text-orange-400' : isMed ? 'text-amber-400' : 'text-emerald-400'}`}>
              {event.severity}
            </div>
          </div>
          <div className="bg-slate-950/90 p-2 rounded border border-slate-800">
            <span className="text-[9px] text-slate-400">ESTIMATED TTF</span>
            <div className="text-lg font-bold text-amber-400">
              {event.ttf_seconds ? `${event.ttf_seconds} sec` : 'N/A'}
            </div>
          </div>
        </div>

        {/* Entity Telemetry Breakdown */}
        <div className="bg-slate-950/70 p-2.5 rounded border border-slate-800 space-y-1.5">
          <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-slate-300">
            <div><span className="text-slate-500">CAMERA:</span> <span className="text-cyan-300 font-bold ml-1">{event.camera_id}</span></div>
            <div><span className="text-slate-500">TRACK ID:</span> <span className="text-cyan-300 font-bold ml-1">{event.track_id} ({event.object_type})</span></div>
            <div><span className="text-slate-500">ZONE:</span> <span className="text-slate-200 ml-1">{event.zone || 'None'}</span></div>
            <div><span className="text-slate-500">DIRECTION:</span> <span className="text-slate-200 ml-1">{event.direction ? event.direction.replace('_', ' ') : 'Unknown'}</span></div>
            <div><span className="text-slate-500">DWELL:</span> <span className="text-slate-200 ml-1">{event.dwell_seconds || 0} seconds</span></div>
            <div><span className="text-slate-500">DISTANCE:</span> <span className="text-slate-200 ml-1">{event.distance_to_fence ? `${event.distance_to_fence} m` : 'N/A'}</span></div>
            <div><span className="text-slate-500">CROSS-CAM:</span> <span className="text-slate-200 ml-1">{event.metadata?.cross_camera_path || 'CAM-02 → CAM-04'}</span></div>
            <div><span className="text-slate-500">EVIDENCE:</span> <span className="text-emerald-400 font-bold ml-1">{event.best_evidence_camera || 'CAM-02'} (94%)</span></div>
          </div>
        </div>

        {/* Explainable Reasoning List */}
        <div className="space-y-1">
          <span className="text-[10px] uppercase tracking-wider text-slate-400 font-bold">
            Activated Contextual Threat Signals (Why it is a threat)
          </span>
          <div className="space-y-1 max-h-28 overflow-y-auto pr-1">
            {(event.human_reasons || event.reasons).map((reason, idx) => (
              <div
                key={idx}
                className="flex items-center space-x-1.5 bg-slate-950 p-1.5 rounded border border-slate-800 text-slate-200"
              >
                <CheckCircle2 className="w-3 h-3 text-cyan-400 flex-shrink-0" />
                <span className="text-[11px]">{reason}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Footer */}
        <div className="flex justify-between items-center pt-2 border-t border-slate-800">
          <span className="text-[9px] text-slate-500">LOCAL TIMESTAMP: {event.timestamp.slice(0, 19).replace('T', ' ')}</span>
          <button
            onClick={onClose}
            className="px-3 py-1 rounded bg-cyan-950 hover:bg-cyan-900 border border-cyan-800 text-cyan-300 font-bold transition text-[11px]"
          >
            Acknowledge & Close
          </button>
        </div>
      </div>
    </div>
  );
};
