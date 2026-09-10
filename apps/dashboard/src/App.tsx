import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { Header } from './components/CommandCentre/Header';
import { CCTVViewer } from './components/CommandCentre/CCTVViewer';
import { ThreatPanel } from './components/CommandCentre/ThreatPanel';
import { CameraStrip } from './components/CommandCentre/CameraStrip';
import { EventTimeline } from './components/CommandCentre/EventTimeline';
import { EvidencePanel } from './components/CommandCentre/EvidencePanel';
import { SystemHealth } from './components/CommandCentre/SystemHealth';
import { BorderScene } from './components/Border3D/BorderScene';
import { EventDetailsModal } from './components/Events/EventDetailsModal';
import { EventsPage } from './pages/EventsPage';
import { CamerasPage } from './pages/CamerasPage';
import { SystemPage } from './pages/SystemPage';

import { ThreatEvent } from './types/threat';
import { Camera } from './types/camera';
import { fetchCameras, fetchEvents } from './services/api';
import { wsClient } from './services/websocket';
import {
  DEMO_CAMERAS,
  DEMO_CRITICAL_EVENT,
  DEMO_RESTRICTED_EVENT,
  DEMO_BENIGN_EVENT,
  DEMO_TIMELINE,
  TimelineItem,
} from './services/demoData';

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<'dashboard' | 'events' | 'cameras' | 'system'>('dashboard');
  const [cameras, setCameras] = useState<Camera[]>(DEMO_CAMERAS);
  const [activeCameraId, setActiveCameraId] = useState<string>('CAM-04');
  const [activeThreat, setActiveThreat] = useState<ThreatEvent | null>(DEMO_CRITICAL_EVENT);
  const [eventsList, setEventsList] = useState<ThreatEvent[]>([
    DEMO_CRITICAL_EVENT,
    DEMO_RESTRICTED_EVENT,
    DEMO_BENIGN_EVENT,
  ]);
  const [timeline, setTimeline] = useState<TimelineItem[]>(DEMO_TIMELINE);
  const [isDemoMode, setIsDemoMode] = useState<boolean>(true);
  const [activeScenario, setActiveScenario] = useState<'critical' | 'restricted' | 'benign'>('critical');
  const [isAuditModalOpen, setIsAuditModalOpen] = useState<boolean>(false);

  // Initial Data & WebSocket Connection
  useEffect(() => {
    // Attempt backend camera fetch
    fetchCameras().then((data) => {
      if (data && data.length > 0) setCameras(data);
    });

    // Attempt backend events fetch
    fetchEvents().then((evts) => {
      if (evts && evts.length > 0) {
        setEventsList(evts);
        setActiveThreat(evts[0]);
      }
    });

    // Connect WebSocket
    wsClient.connect();
    const unsubscribe = wsClient.subscribe((newEvent) => {
      setActiveThreat(newEvent);
      setActiveCameraId(newEvent.camera_id);
      setEventsList((prev) => [newEvent, ...prev.slice(0, 49)]);
      setTimeline((prev) => [
        {
          time: new Date().toLocaleTimeString(),
          camera_id: newEvent.camera_id,
          title: `Threat ${newEvent.threat_score} (${newEvent.severity})`,
          description: (newEvent.human_reasons || newEvent.reasons).join(', ') || 'Activity observed',
          type: 'alert',
        },
        ...prev.slice(0, 15),
      ]);
    });

    return () => {
      unsubscribe();
    };
  }, []);

  // Handle SIH Demo Scenario Switching
  const handleSelectScenario = useCallback((scenario: 'critical' | 'restricted' | 'benign') => {
    setActiveScenario(scenario);
    if (scenario === 'critical') {
      setActiveThreat(DEMO_CRITICAL_EVENT);
      setActiveCameraId('CAM-04');
    } else if (scenario === 'restricted') {
      setActiveThreat(DEMO_RESTRICTED_EVENT);
      setActiveCameraId('CAM-01');
    } else {
      setActiveThreat(DEMO_BENIGN_EVENT);
      setActiveCameraId('CAM-03');
    }
  }, []);

  const handleSelectCamera = useCallback((camId: string) => {
    setActiveCameraId(camId);
  }, []);

  const activeAlertsCount = useMemo(() => {
    return eventsList.filter((e) => e.severity === 'CRITICAL' || e.severity === 'HIGH').length;
  }, [eventsList]);

  return (
    <div className="min-h-screen bg-[#060913] text-slate-100 flex flex-col font-sans selection:bg-cyan-500 selection:text-black">
      {/* Top Header Bar */}
      <Header
        currentTab={currentTab}
        onSelectTab={setCurrentTab}
        activeAlertsCount={activeAlertsCount}
        isDemoMode={isDemoMode}
        onToggleDemoMode={() => setIsDemoMode(!isDemoMode)}
        activeScenario={activeScenario}
        onSelectScenario={handleSelectScenario}
      />

      {/* Main Content Workspace */}
      <main className="flex-1 p-2.5 space-y-2 max-w-[1720px] mx-auto w-full">
        {currentTab === 'dashboard' && (
          <>
            {/* Primary Command Centre Grid: Surveillance, Tactical 3D & Threat Intelligence */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-2 h-[440px]">
              {/* Dominant CCTV Live Surveillance View (5 cols) */}
              <div className="lg:col-span-5 h-full">
                <CCTVViewer
                  activeCameraId={activeCameraId}
                  threatEvent={activeThreat}
                  onOpenDetails={() => setIsAuditModalOpen(true)}
                />
              </div>

              {/* 3D WebGL Tactical Sector Terrain (4 cols) */}
              <div className="lg:col-span-4 h-full">
                <BorderScene
                  activeCameraId={activeCameraId}
                  threatEvent={activeThreat}
                  onSelectCamera={handleSelectCamera}
                />
              </div>

              {/* Threat Intelligence Radial Panel & TTF (3 cols) */}
              <div className="lg:col-span-3 h-full">
                <ThreatPanel
                  threatEvent={activeThreat}
                  onSelectEvidenceCamera={handleSelectCamera}
                  onOpenDetails={() => setIsAuditModalOpen(true)}
                />
              </div>
            </div>

            {/* Horizontal 24-Camera Array Strip */}
            <div>
              <CameraStrip
                cameras={cameras}
                activeCameraId={activeCameraId}
                onSelectCamera={handleSelectCamera}
              />
            </div>

            {/* Lower Operational Telemetry Grid */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 h-44">
              <EventTimeline timeline={timeline} />
              <EvidencePanel
                threatEvent={activeThreat}
                onSelectCamera={handleSelectCamera}
              />
              <SystemHealth />
            </div>
          </>
        )}

        {currentTab === 'events' && <EventsPage events={eventsList} />}
        {currentTab === 'cameras' && <CamerasPage cameras={cameras} onSelectCamera={handleSelectCamera} />}
        {currentTab === 'system' && <SystemPage />}
      </main>

      {/* Threat Event Audit Drilldown Modal */}
      <EventDetailsModal
        event={isAuditModalOpen ? activeThreat : null}
        onClose={() => setIsAuditModalOpen(false)}
      />
    </div>
  );
};
