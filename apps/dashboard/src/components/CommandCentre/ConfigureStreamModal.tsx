import React, { useState, useEffect } from 'react';
import { X, Video, Radio, Check, RefreshCw, Sparkles, Camera as CameraIcon, AlertCircle } from 'lucide-react';
import { Camera } from '../../types/camera';
import { saveCamera } from '../../services/api';

interface ConfigureStreamModalProps {
  isOpen: boolean;
  onClose: () => void;
  onStreamConfigured: (updatedCam: Camera) => void;
  initialCamera?: Camera | null;
  existingCameras: Camera[];
}

export const ConfigureStreamModal: React.FC<ConfigureStreamModalProps> = ({
  isOpen,
  onClose,
  onStreamConfigured,
  initialCamera,
  existingCameras,
}) => {
  const [cameraId, setCameraId] = useState('CAM-01');
  const [name, setName] = useState('North Perimeter Gate');
  const [source, setSource] = useState('0');
  const [location, setLocation] = useState('Sector 1A - North Post');
  const [fps, setFps] = useState(25);
  const [sourceType, setSourceType] = useState<'rtsp' | 'file' | 'webcam'>('rtsp');
  const [isSaving, setIsSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  useEffect(() => {
    if (initialCamera) {
      setCameraId(initialCamera.camera_id);
      setName(initialCamera.name || `Camera ${initialCamera.camera_id}`);
      setSource(initialCamera.source || '0');
      setLocation(initialCamera.location || 'Border Sector');
      setFps(initialCamera.fps || 25);
      if (initialCamera.source === '0' || initialCamera.source === '1') {
        setSourceType('webcam');
      } else if (initialCamera.source?.startsWith('rtsp://') || initialCamera.source?.startsWith('http')) {
        setSourceType('rtsp');
      } else {
        setSourceType('file');
      }
    } else {
      // Default to next camera ID
      const nextNum = existingCameras.length + 1;
      const newId = `CAM-${String(nextNum).padStart(2, '0')}`;
      setCameraId(newId);
      setName(`Border Sector Node ${nextNum}`);
      setSource('0');
      setLocation(`Sector ${nextNum} - Perimeter Post`);
      setFps(25);
      setSourceType('webcam');
    }
    setStatusMessage(null);
  }, [initialCamera, isOpen, existingCameras]);

  if (!isOpen) return null;

  const handleSelectPreset = (type: 'webcam' | 'rtsp' | 'file', presetSource: string) => {
    setSourceType(type);
    setSource(presetSource);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    setStatusMessage(null);

    const camPayload: Partial<Camera> = {
      camera_id: cameraId.trim().toUpperCase(),
      name: name.trim(),
      source: source.trim(),
      location: location.trim(),
      fps: Number(fps) || 25,
      status: 'online',
    };

    try {
      const saved = await saveCamera(camPayload);
      if (saved) {
        setStatusMessage({ type: 'success', text: `Stream configured successfully for ${camPayload.camera_id}!` });
        setTimeout(() => {
          onStreamConfigured(saved);
          onClose();
        }, 1200);
      } else {
        // Fallback optimistic update
        onStreamConfigured(camPayload as Camera);
        setStatusMessage({ type: 'success', text: `Stream updated locally for ${camPayload.camera_id}!` });
        setTimeout(() => {
          onClose();
        }, 1000);
      }
    } catch (err: any) {
      setStatusMessage({ type: 'error', text: err?.message || 'Failed to connect stream. Check RTSP URL.' });
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4 font-mono">
      <div className="bg-[#080d1a] border border-cyan-500/40 w-full max-w-xl rounded-lg shadow-2xl overflow-hidden animate-in fade-in zoom-in duration-200">
        {/* Modal Header */}
        <div className="px-5 py-3.5 bg-gradient-to-r from-slate-900 via-cyan-950/40 to-slate-900 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center space-x-2.5">
            <div className="p-1.5 rounded bg-cyan-950 border border-cyan-500/50 text-cyan-400">
              <Radio className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-100 uppercase tracking-wide">
                Input Live Camera Stream
              </h3>
              <p className="text-[11px] text-slate-400">
                Connect RTSP URL, USB Webcam, or Video Stream directly to AI Engine
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-slate-100 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Modal Body / Form */}
        <form onSubmit={handleSave} className="p-5 space-y-4">
          {/* Quick Stream Preset Selectors */}
          <div className="space-y-1.5">
            <label className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
              Quick Stream Presets:
            </label>
            <div className="grid grid-cols-3 gap-2 text-xs">
              <button
                type="button"
                onClick={() => handleSelectPreset('webcam', '0')}
                className={`p-2 rounded border flex flex-col items-center justify-center space-y-1 transition ${
                  sourceType === 'webcam'
                    ? 'bg-cyan-950/80 border-cyan-500 text-cyan-300 shadow-[0_0_10px_rgba(6,182,212,0.2)]'
                    : 'bg-slate-900/60 border-slate-800 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                }`}
              >
                <CameraIcon className="w-4 h-4" />
                <span className="font-bold">Live Webcam (0)</span>
                <span className="text-[9px] text-slate-400">USB / Built-in Camera</span>
              </button>

              <button
                type="button"
                onClick={() => handleSelectPreset('rtsp', 'rtsp://192.168.1.100:554/stream1')}
                className={`p-2 rounded border flex flex-col items-center justify-center space-y-1 transition ${
                  sourceType === 'rtsp'
                    ? 'bg-cyan-950/80 border-cyan-500 text-cyan-300 shadow-[0_0_10px_rgba(6,182,212,0.2)]'
                    : 'bg-slate-900/60 border-slate-800 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                }`}
              >
                <Radio className="w-4 h-4" />
                <span className="font-bold">RTSP Stream</span>
                <span className="text-[9px] text-slate-400">IP Border Camera</span>
              </button>

              <button
                type="button"
                onClick={() => handleSelectPreset('file', 'data/videos/test_perimeter_01.mp4')}
                className={`p-2 rounded border flex flex-col items-center justify-center space-y-1 transition ${
                  sourceType === 'file'
                    ? 'bg-cyan-950/80 border-cyan-500 text-cyan-300 shadow-[0_0_10px_rgba(6,182,212,0.2)]'
                    : 'bg-slate-900/60 border-slate-800 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                }`}
              >
                <Video className="w-4 h-4" />
                <span className="font-bold">Video File / Test</span>
                <span className="text-[9px] text-slate-400">MP4 Surveillance Clip</span>
              </button>
            </div>
          </div>

          {/* Camera ID & Name */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-[11px] font-semibold text-slate-400 uppercase">Camera Node ID</label>
              <input
                type="text"
                value={cameraId}
                onChange={(e) => setCameraId(e.target.value.toUpperCase())}
                placeholder="CAM-01"
                required
                className="mt-1 w-full bg-slate-950 border border-slate-700 rounded px-3 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none focus:ring-1 focus:ring-cyan-400"
              />
            </div>
            <div>
              <label className="text-[11px] font-semibold text-slate-400 uppercase">Camera Name</label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="North Perimeter Gate"
                required
                className="mt-1 w-full bg-slate-950 border border-slate-700 rounded px-3 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none focus:ring-1 focus:ring-cyan-400"
              />
            </div>
          </div>

          {/* Stream Source URL or Device Index */}
          <div>
            <div className="flex items-center justify-between">
              <label className="text-[11px] font-semibold text-slate-400 uppercase">
                Stream Source (RTSP URL / Webcam 0 / Video Path)
              </label>
              <span className="text-[10px] text-cyan-400">
                {sourceType === 'webcam' ? 'Device Index (0, 1)' : sourceType === 'rtsp' ? 'rtsp://user:pass@host:554/path' : 'Local / HTTP Video Path'}
              </span>
            </div>
            <input
              type="text"
              value={source}
              onChange={(e) => setSource(e.target.value)}
              placeholder={sourceType === 'webcam' ? '0' : 'rtsp://admin:pass@192.168.1.100:554/stream1'}
              required
              className="mt-1 w-full bg-slate-950 border border-cyan-500/50 rounded px-3 py-2 text-xs text-cyan-300 font-mono tracking-wide focus:border-cyan-400 focus:outline-none focus:ring-1 focus:ring-cyan-400"
            />
          </div>

          {/* Location & FPS */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-[11px] font-semibold text-slate-400 uppercase">Sector Location</label>
              <input
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Sector 1A - North Post"
                className="mt-1 w-full bg-slate-950 border border-slate-700 rounded px-3 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none focus:ring-1 focus:ring-cyan-400"
              />
            </div>
            <div>
              <label className="text-[11px] font-semibold text-slate-400 uppercase">Target FPS ({fps})</label>
              <input
                type="number"
                min="5"
                max="60"
                value={fps}
                onChange={(e) => setFps(Number(e.target.value))}
                className="mt-1 w-full bg-slate-950 border border-slate-700 rounded px-3 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none focus:ring-1 focus:ring-cyan-400"
              />
            </div>
          </div>

          {/* Feedback Message */}
          {statusMessage && (
            <div
              className={`p-2.5 rounded border text-xs flex items-start space-x-2 ${
                statusMessage.type === 'success'
                  ? 'bg-emerald-950/80 border-emerald-700 text-emerald-300'
                  : 'bg-red-950/80 border-red-700 text-red-300'
              }`}
            >
              {statusMessage.type === 'success' ? (
                <Check className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              ) : (
                <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
              )}
              <span className="flex-1 min-w-0 break-words leading-relaxed">{statusMessage.text}</span>
            </div>
          )}

          {/* Modal Footer Actions */}
          <div className="pt-3 border-t border-slate-800 flex items-center justify-end space-x-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="px-4 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold transition flex items-center space-x-1.5 shadow-[0_0_15px_rgba(6,182,212,0.3)] disabled:opacity-50"
            >
              {isSaving ? (
                <>
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  <span>Connecting...</span>
                </>
              ) : (
                <>
                  <Check className="w-3.5 h-3.5" />
                  <span>Save & Connect Stream</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
