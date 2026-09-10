import React, { Component, ErrorInfo, ReactNode } from 'react';
import { ShieldAlert, RefreshCw, AlertTriangle } from 'lucide-react';

interface Props {
  children?: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('[IBVAP ErrorBoundary] Caught UI error:', error, errorInfo);
  }

  private handleReload = () => {
    this.setState({ hasError: false, error: null });
    window.location.reload();
  };

  public render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-[#060913] text-slate-100 flex items-center justify-center p-6 font-mono">
          <div className="max-w-lg w-full bg-[#080d1a] border border-red-500/50 rounded-lg p-6 shadow-2xl space-y-4 text-center">
            <div className="w-12 h-12 rounded-full bg-red-950/80 border border-red-500 flex items-center justify-center mx-auto text-red-400">
              <ShieldAlert className="w-6 h-6" />
            </div>
            <h2 className="text-base font-bold text-slate-100 uppercase tracking-wider">
              IBVAP Surveillance Console Self-Healing Triggered
            </h2>
            <p className="text-xs text-slate-400">
              A temporary telemetry feed mismatch occurred. The air-gapped system isolated the view to prevent corruption.
            </p>
            {this.state.error && (
              <div className="p-2.5 bg-slate-950 rounded border border-slate-800 text-[11px] text-red-400 font-mono text-left truncate">
                {this.state.error.message}
              </div>
            )}
            <button
              onClick={this.handleReload}
              className="px-4 py-2 bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold rounded transition flex items-center justify-center space-x-2 mx-auto shadow-[0_0_12px_rgba(6,182,212,0.3)]"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Restore Tactical Console</span>
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
