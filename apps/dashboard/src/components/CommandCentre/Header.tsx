import React, { useEffect, useState } from 'react';
import { Shield, Activity, Video, AlertTriangle, Cpu, Radio, Sparkles } from 'lucide-react';

interface HeaderProps {
  currentTab: 'dashboard' | 'events' | 'cameras' | 'system';
  onSelectTab: (tab: 'dashboard' | 'events' | 'cameras' | 'system') => void;
  activeAlertsCount: number;
  isDemoMode: boolean;
  onToggleDemoMode: () => void;
  activeScenario: 'critical' | 'restricted' | 'benign';
  onSelectScenario: (scenario: 'critical' | 'restricted' | 'benign') => void;
}

export const Header: React.FC<HeaderProps> = ({
  currentTab,
  onSelectTab,
  activeAlertsCount,
  activeScenario,
  onSelectScenario,
}) => {
  const [timeStr, setTimeStr] = useState<string>('');

  useEffect(() => {
    const updateTime = () => {
      const now = new Date();
      const hours = String(now.getHours()).padStart(2, '0');
      const minutes = String(now.getMinutes()).padStart(2, '0');
      const seconds = String(now.getSeconds()).padStart(2, '0');
      setTimeStr(`${hours}:${minutes}:${seconds} IST`);
    };
    updateTime();
    const interval = setInterval(updateTime, 1000);
    return () => clearInterval(interval);
  }, []);

  return (
    <header className="bg-[#080d1a]/95 border-b border-slate-800/80 px-4 py-2 flex items-center justify-between backdrop-blur-md sticky top-0 z-50">
      {/* Brand & Identity */}
      <div className="flex items-center space-x-3">
        <div className="w-8 h-8 rounded bg-cyan-950/90 border border-cyan-500/50 flex items-center justify-center text-cyan-400 shadow-[0_0_10px_rgba(6,182,212,0.2)]">
          <Shield className="w-4.5 h-4.5" />
        </div>
        <div>
          <div className="flex items-center space-x-2">
            <span className="font-bold tracking-wider text-slate-100 text-sm font-mono">IBVAP</span>
            <span className="text-[10px] uppercase tracking-widest px-1.5 py-0.5 rounded bg-cyan-950/80 border border-cyan-800/60 text-cyan-400 font-mono font-semibold">
              COMMAND CENTRE
            </span>
          </div>
          <p className="text-[10px] text-slate-400 font-medium tracking-wide">
            INTELLIGENT BORDER VIDEO ANALYTICS PLATFORM
          </p>
        </div>
      </div>

      {/* Navigation tabs */}
      <nav className="flex items-center space-x-1 bg-slate-950/80 p-0.5 rounded border border-slate-800">
        {[
          { id: 'dashboard', label: 'Command Centre', icon: Activity },
          { id: 'events', label: 'Events', icon: AlertTriangle },
          { id: 'cameras', label: 'Cameras', icon: Video },
          { id: 'system', label: 'System Health', icon: Cpu },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = currentTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => onSelectTab(tab.id as any)}
              className={`flex items-center space-x-1.5 px-3 py-1 rounded text-xs font-medium transition-all ${
                isActive
                  ? 'bg-cyan-950/90 text-cyan-300 border border-cyan-600/50 shadow-sm font-semibold'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/50'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Compact Operational Telemetry Indicators */}
      <div className="flex items-center space-x-2 text-xs font-mono">
        {/* Scenario Switcher for SIH Demonstration */}
        <div className="flex items-center bg-slate-950/90 border border-slate-800 rounded px-1.5 py-0.5 space-x-1">
          <span className="text-[10px] text-slate-400 flex items-center pr-1">
            <Sparkles className="w-3 h-3 mr-1 text-cyan-400" /> DEMO:
          </span>
          {(['critical', 'restricted', 'benign'] as const).map((sc) => (
            <button
              key={sc}
              onClick={() => onSelectScenario(sc)}
              className={`px-1.5 py-0.5 rounded text-[10px] uppercase font-bold transition-colors ${
                activeScenario === sc
                  ? sc === 'critical'
                    ? 'bg-red-950 text-red-300 border border-red-700'
                    : sc === 'restricted'
                    ? 'bg-amber-950 text-amber-300 border border-amber-700'
                    : 'bg-emerald-950 text-emerald-300 border border-emerald-700'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {sc}
            </button>
          ))}
        </div>

        {/* System Online Status */}
        <div className="flex items-center space-x-1 bg-slate-950/80 px-2 py-1 rounded border border-slate-800 text-slate-300 text-[11px]">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 pulse-online" />
          <span>ONLINE</span>
        </div>

        {/* Cameras Count */}
        <div className="flex items-center space-x-1 bg-slate-950/80 px-2 py-1 rounded border border-slate-800 text-slate-300 text-[11px]">
          <span className="text-slate-400">CAM:</span>
          <span className="font-bold text-cyan-300">24/24</span>
        </div>

        {/* AI Engine Status */}
        <div className="flex items-center space-x-1 bg-slate-950/80 px-2 py-1 rounded border border-slate-800 text-cyan-400 text-[11px]">
          <span className="font-bold">AI ACTIVE</span>
        </div>

        {/* Edge / Offline Mode Badge */}
        <div className="flex items-center space-x-1 bg-slate-950/80 px-2 py-1 rounded border border-slate-800 text-emerald-400 text-[11px]">
          <span>EDGE MODE</span>
        </div>

        {/* Active Alerts Count */}
        <div className="flex items-center space-x-1 bg-red-950/80 border border-red-800/80 px-2 py-1 rounded text-red-300 text-[11px]">
          <span className="text-red-400">ALERTS:</span>
          <span className="font-bold">{String(activeAlertsCount).padStart(2, '0')}</span>
        </div>

        {/* Live Clock with IST */}
        <div className="bg-slate-950/90 px-2.5 py-1 rounded border border-slate-800 text-slate-200 text-[11px] font-bold tracking-wider">
          {timeStr || '00:00:00 IST'}
        </div>
      </div>
    </header>
  );
};
