import React, { useState } from 'react';
import { ShieldAlert, Filter, Eye, AlertTriangle, Clock } from 'lucide-react';
import { ThreatEvent } from '../types/threat';
import { EventDetailsModal } from '../components/Events/EventDetailsModal';

interface EventsPageProps {
  events: ThreatEvent[];
}

export const EventsPage: React.FC<EventsPageProps> = ({ events }) => {
  const [selectedSeverity, setSelectedSeverity] = useState<string>('ALL');
  const [activeEvent, setActiveEvent] = useState<ThreatEvent | null>(null);

  const filteredEvents = events.filter((e) =>
    selectedSeverity === 'ALL' ? true : e.severity.toUpperCase() === selectedSeverity
  );

  return (
    <div className="p-6 space-y-4 max-w-7xl mx-auto font-mono">
      {/* Top Filter Bar */}
      <div className="flex items-center justify-between bg-slate-900/80 p-3 rounded-lg border border-slate-800">
        <div className="flex items-center space-x-2">
          <ShieldAlert className="w-5 h-5 text-cyan-400" />
          <h2 className="text-sm font-bold text-slate-100 uppercase tracking-wider">
            Perimeter Threat Event Log ({filteredEvents.length})
          </h2>
        </div>

        <div className="flex items-center space-x-2 text-xs">
          <Filter className="w-3.5 h-3.5 text-slate-400" />
          <span className="text-slate-400">Severity:</span>
          {['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((sev) => (
            <button
              key={sev}
              onClick={() => setSelectedSeverity(sev)}
              className={`px-2.5 py-1 rounded text-xs transition ${
                selectedSeverity === sev
                  ? 'bg-cyan-950 text-cyan-300 border border-cyan-600/60'
                  : 'bg-slate-800/80 text-slate-400 hover:text-slate-200'
              }`}
            >
              {sev}
            </button>
          ))}
        </div>
      </div>

      {/* Events Table */}
      <div className="cmd-panel bg-[#080d1a] border border-slate-800 rounded-lg overflow-hidden">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-900/90 text-slate-400 border-b border-slate-800">
            <tr>
              <th className="p-3">EVENT ID</th>
              <th className="p-3">TIMESTAMP</th>
              <th className="p-3">CAMERA</th>
              <th className="p-3">TRACK</th>
              <th className="p-3">THREAT SCORE</th>
              <th className="p-3">SEVERITY</th>
              <th className="p-3">PRIMARY SIGNALS</th>
              <th className="p-3 text-right">ACTION</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60 text-slate-300">
            {filteredEvents.map((evt) => (
              <tr key={evt.event_id} className="hover:bg-slate-800/40 transition">
                <td className="p-3 font-bold text-slate-100">{evt.event_id}</td>
                <td className="p-3 text-slate-400">{evt.timestamp.slice(0, 19).replace('T', ' ')}</td>
                <td className="p-3 text-cyan-400">{evt.camera_id}</td>
                <td className="p-3">{evt.track_id} ({evt.object_type})</td>
                <td className="p-3">
                  <span className="font-bold text-slate-100">{evt.threat_score}</span> / 100
                </td>
                <td className="p-3">
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold border ${
                      evt.severity === 'CRITICAL'
                        ? 'bg-red-950 text-red-400 border-red-800'
                        : evt.severity === 'HIGH'
                        ? 'bg-orange-950 text-orange-400 border-orange-800'
                        : evt.severity === 'MEDIUM'
                        ? 'bg-amber-950 text-amber-400 border-amber-800'
                        : 'bg-emerald-950 text-emerald-400 border-emerald-800'
                    }`}
                  >
                    {evt.severity}
                  </span>
                </td>
                <td className="p-3 text-slate-400 truncate max-w-xs">
                  {(evt.human_reasons || evt.reasons).join(', ')}
                </td>
                <td className="p-3 text-right">
                  <button
                    onClick={() => setActiveEvent(evt)}
                    className="flex items-center space-x-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-cyan-300 ml-auto transition text-[11px]"
                  >
                    <Eye className="w-3.5 h-3.5" />
                    <span>Audit</span>
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <EventDetailsModal event={activeEvent} onClose={() => setActiveEvent(null)} />
    </div>
  );
};
