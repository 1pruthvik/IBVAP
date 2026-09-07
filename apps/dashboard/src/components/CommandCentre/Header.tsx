import React from 'react';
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
  isDemoMode,
  onToggleDemoMode,
  activeScenario,
  onSelectScenario,
}) => {
  return (
    <header className="bg-[#0a0f1d]/90 border-b border-slate-800/80 px-4 py-2.5 flex items-center justify-between backdrop-blur-md sticky top-0 z-50">
      {/* Brand & Identity */}
      <div className="flex items-center space-x-3">
        <div className="w-8 h-8 rounded bg-cyan-950/80 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
          <Shield className="w-4.5 h-4.5" />
        </div>
        <div>
          <div className="flex items-center space-x-2">
            <span className="font-bold tracking-wider text-slate-100 text-sm font-mono">IBVAP</span>
            <span className="text-[10px] uppercase tracking-widest px-1.5 py-0.5 rounded bg-cyan-950/60 border border-cyan-800/50 text-cyan-400 font-mono">
              COMMAND CENTRE
            </span>
          </div>
          <p className="text-[11px] text-slate-400 font-medium">
            INTELLIGENT BORDER VIDEO ANALYTICS PLATFORM
          </p>
        </div>
      </div>

      {/* Navigation tabs */}
      <nav className="flex items-center space-x-1 bg-slate-900/60 p-1 rounded-md border border-slate-800">
        {[
          { id: 'dashboard', label: 'Command Centre', icon: Activity },
          { id: 'events', label: 'Event Log', icon: AlertTriangle },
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
                  ? 'bg-cyan-950/80 text-cyan-300 border border-cyan-600/40 shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </nav>

      {/* Operational Telemetry & Mode */}
      <div className="flex items-center space-x-3 text-xs">
        {/* Scenario Switcher for SIH Demonstration */}
        <div className="flex items-center bg-slate-900/80 border border-slate-800 rounded p-0.5">
          <span className="text-[10px] text-slate-400 font-mono px-2 flex items-center">
            <Sparkles className="w-3 h-3 mr-1 text-cyan-400" /> DEMO:
          </span>
          {(['critical', 'restricted', 'benign'] as const).map((sc) => (
            <button
              key={sc}
              onClick={() => onSelectScenario(sc)}
              className={`px-2 py-0.5 rounded text-[11px] font-mono capitalize transition-colors ${
                activeScenario === sc
                  ? sc === 'critical'
                    ? 'bg-red-950 text-red-300 border border-red-700/60'
                    : sc === 'restricted'
                    ? 'bg-amber-950 text-amber-300 border border-amber-700/60'
                    : 'bg-emerald-950 text-emerald-300 border border-emerald-700/60'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {sc}
            </button>
          ))}
        </div>

        {/* System Online Badge */}
        <div className="flex items-center space-x-1.5 bg-slate-900/80 px-2.5 py-1 rounded border border-slate-800">
          <span className="w-2 h-2 rounded-full bg-emerald-500 pulse-online" />
          <span className="font-mono text-slate-300 text-[11px]">SYSTEM: ONLINE</span>
        </div>

        {/* Cameras Count */}
        <div className="flex items-center space-x-1 bg-slate-900/80 px-2.5 py-1 rounded border border-slate-800 font-mono text-slate-300 text-[11px]">
          <Video className="w-3.5 h-3.5 text-cyan-400" />
          <span>24/24</span>
        </div>

        {/* AI Engine Status */}
        <div className="flex items-center space-x-1 bg-slate-900/80 px-2.5 py-1 rounded border border-slate-800 font-mono text-cyan-400 text-[11px]">
          <Cpu className="w-3.5 h-3.5" />
          <span>AI ACTIVE</span>
        </div>

        {/* Edge / Offline Mode Badge */}
        <div className="flex items-center space-x-1 bg-slate-900/80 px-2 py-1 rounded border border-slate-800 text-slate-400 text-[11px] font-mono">
          <Radio className="w-3.5 h-3.5 text-emerald-400" />
          <span>EDGE / LOCAL</span>
        </div>

        {/* Active Alerts Count */}
        <div className="flex items-center space-x-1.5 bg-red-950/60 border border-red-800/60 px-2.5 py-1 rounded text-red-300 font-mono text-[11px]">
          <AlertTriangle className="w-3.5 h-3.5 text-red-400" />
          <span>ALERTS: {activeAlertsCount}</span>
        </div>
      </div>
    </header>
  );
};
