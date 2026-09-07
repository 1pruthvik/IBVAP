import React from 'react';
import { X, ShieldAlert, CheckCircle2, Clock, Camera, MapPin, Radio, Activity } from 'lucide-react';
import { ThreatEvent } from '../../types/threat';

interface EventDetailsModalProps {
  event: ThreatEvent | null;
  onClose: () => void;
}

export const EventDetailsModal: React.FC<EventDetailsModalProps> = ({ event, onClose }) => {
  if (!event) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="bg-[#090e1c] border border-slate-700 rounded-lg max-w-xl w-full p-5 shadow-2xl space-y-4 font-mono">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center space-x-2">
            <ShieldAlert className="w-5 h-5 text-red-400" />
            <span className="text-sm font-bold text-slate-100 tracking-wider">
              THREAT EVENT AUDIT — {event.event_id}
            </span>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded hover:bg-slate-800 text-slate-400 hover:text-white transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Core Metrics Grid */}
        <div className="grid grid-cols-3 gap-2.5 text-xs">
          <div className="bg-slate-900/90 p-2.5 rounded border border-slate-800">
            <span className="text-[10px] text-slate-400">THREAT SCORE</span>
            <div className="text-xl font-bold text-red-400">{event.threat_score} / 100</div>
          </div>
          <div className="bg-slate-900/90 p-2.5 rounded border border-slate-800">
            <span className="text-[10px] text-slate-400">SEVERITY LEVEL</span>
            <div className="text-xl font-bold text-orange-400">{event.severity}</div>
          </div>
          <div className="bg-slate-900/90 p-2.5 rounded border border-slate-800">
            <span className="text-[10px] text-slate-400">ESTIMATED TTF</span>
            <div className="text-xl font-bold text-amber-400">
              {event.ttf_seconds ? `${event.ttf_seconds}s` : 'N/A'}
            </div>
          </div>
        </div>

        {/* Entity Telemetry Breakdown */}
        <div className="bg-slate-900/60 p-3 rounded border border-slate-800 space-y-2 text-xs">
          <div className="grid grid-cols-2 gap-2 text-slate-300">
            <div><span className="text-slate-400">PRIMARY CAMERA:</span> <span className="text-cyan-300 font-bold">{event.camera_id}</span></div>
            <div><span className="text-slate-400">TRACK ID:</span> <span className="text-cyan-300 font-bold">{event.track_id} ({event.object_type})</span></div>
            <div><span className="text-slate-400">ZONE:</span> <span className="text-slate-200">{event.zone || 'None'}</span></div>
            <div><span className="text-slate-400">DIRECTION:</span> <span className="text-slate-200">{event.direction || 'Unknown'}</span></div>
            <div><span className="text-slate-400">DWELL TIME:</span> <span className="text-slate-200">{event.dwell_seconds || 0} seconds</span></div>
            <div><span className="text-slate-400">FENCE DISTANCE:</span> <span className="text-slate-200">{event.distance_to_fence ? `${event.distance_to_fence}m` : 'N/A'}</span></div>
            <div><span className="text-slate-400">CROSS-CAMERA:</span> <span className="text-slate-200">{event.metadata?.cross_camera_path || 'CAM-02 → CAM-04'}</span></div>
            <div><span className="text-slate-400">BEST EVIDENCE:</span> <span className="text-emerald-400 font-bold">{event.best_evidence_camera || 'CAM-02'}</span></div>
          </div>
        </div>

        {/* Explainable Reasoning List */}
        <div className="space-y-1.5">
          <span className="text-[11px] uppercase tracking-wider text-slate-400">
            Activated Contextual Threat Signals
          </span>
          <div className="space-y-1">
            {(event.human_reasons || event.reasons).map((reason, idx) => (
              <div
                key={idx}
                className="flex items-center space-x-2 text-xs bg-slate-900 p-2 rounded border border-slate-800 text-slate-200"
              >
                <CheckCircle2 className="w-3.5 h-3.5 text-cyan-400 flex-shrink-0" />
                <span>{reason}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Footer */}
        <div className="flex justify-end pt-2 border-t border-slate-800">
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold transition"
          >
            Acknowledge & Close
          </button>
        </div>
      </div>
    </div>
  );
};
