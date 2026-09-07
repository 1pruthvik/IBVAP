import React from 'react';
import { Clock, ShieldAlert, AlertTriangle, UserCheck, Radio } from 'lucide-react';
import { TimelineItem } from '../../services/demoData';

interface EventTimelineProps {
  timeline: TimelineItem[];
  onSelectEvent?: (item: TimelineItem) => void;
}

export const EventTimeline: React.FC<EventTimelineProps> = ({
  timeline,
  onSelectEvent,
}) => {
  const getIcon = (type: string) => {
    switch (type) {
      case 'alert':
        return <ShieldAlert className="w-3.5 h-3.5 text-red-400" />;
      case 'zone':
        return <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />;
      case 'association':
        return <Radio className="w-3.5 h-3.5 text-cyan-400" />;
      default:
        return <UserCheck className="w-3.5 h-3.5 text-slate-400" />;
    }
  };

  return (
    <div className="cmd-panel p-2.5 bg-[#080d1a] border border-slate-800 rounded-md flex flex-col h-full overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-1.5 mb-1.5">
        <div className="flex items-center space-x-1.5">
          <Clock className="w-3.5 h-3.5 text-cyan-400" />
          <span className="font-mono text-xs font-bold tracking-wider text-slate-100 uppercase">
            Incident Timeline
          </span>
        </div>
        <span className="text-[9px] font-mono text-cyan-400 bg-cyan-950/80 px-1.5 py-0.5 rounded border border-cyan-800/60">
          CHRONOLOGICAL
        </span>
      </div>

      <div className="space-y-1 overflow-y-auto flex-1 pr-0.5">
        {timeline.map((item, index) => (
          <div
            key={index}
            onClick={() => onSelectEvent?.(item)}
            className="flex items-start space-x-1.5 p-1 rounded bg-slate-950/60 hover:bg-slate-900/80 border border-slate-800/80 cursor-pointer transition text-xs font-mono"
          >
            <div className="mt-0.5 p-0.5 rounded bg-slate-900 border border-slate-800 flex-shrink-0">
              {getIcon(item.type)}
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-200 truncate text-[10px]">{item.title}</span>
                <span className="text-[9px] text-slate-400">{item.time}</span>
              </div>
              <p className="text-[9px] text-slate-400 truncate mt-0.5">{item.description}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
