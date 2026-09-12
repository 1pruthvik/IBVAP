import React, { useState, useRef, useEffect } from 'react';
import {
  Upload,
  Radio,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  Play,
  Shield,
  Video
} from 'lucide-react';

import part0CenterCore from '../assets/lens_parts/part0_center_core.png';
import part1Ring1 from '../assets/lens_parts/part1_ring1.png';
import part2Ring2 from '../assets/lens_parts/part2_ring2.png';
import part3Ring3 from '../assets/lens_parts/part3_ring3.png';
import part4LedRing from '../assets/lens_parts/part4_led_ring.png';
import part5BezelRing from '../assets/lens_parts/part5_bezel_ring.png';
import part6OuterRim from '../assets/lens_parts/part6_outer_rim.png';

interface CameraLensIntroProps {
  onConnect: (source: string, cameraId?: string) => Promise<boolean>;
  onFileUpload: (file: File) => Promise<{ success: boolean; source?: string; error?: string }>;
  initialSource?: string;
  onFinishIntro: () => void;
}

type IntroStage = 'INITIAL' | 'TRANSITION_TO_INPUT' | 'INPUT_READY' | 'CONNECTING' | 'SUCCESS_TEXT' | 'COMPLETE';

export const CameraLensIntro: React.FC<CameraLensIntroProps> = ({
  onConnect,
  onFileUpload,
  initialSource = '',
  onFinishIntro,
}) => {
  const [stage, setStage] = useState<IntroStage>('INITIAL');
  const [streamUrl, setStreamUrl] = useState<string>(initialSource || 'data/videos/6187935-uhd_3840_2160_30fps.mp4');
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string>('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Parallax mouse position state (damped coordinates)
  const [parallax, setParallax] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const mouseTargetRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });
  const currentParallaxRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });
  const animFrameIdRef = useRef<number | null>(null);

  // Smooth lerp loop for 60fps parallax motion
  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      const { innerWidth, innerHeight } = window;
      // Normalized from -1 to 1
      const nx = (e.clientX / innerWidth) * 2 - 1;
      const ny = (e.clientY / innerHeight) * 2 - 1;
      mouseTargetRef.current = { x: nx, y: ny };
    };

    window.addEventListener('mousemove', handleMouseMove);

    const lerpLoop = () => {
      const target = mouseTargetRef.current;
      const current = currentParallaxRef.current;
      // Smooth dampening factor
      current.x += (target.x - current.x) * 0.06;
      current.y += (target.y - current.y) * 0.06;
      setParallax({ x: current.x, y: current.y });
      animFrameIdRef.current = requestAnimationFrame(lerpLoop);
    };

    animFrameIdRef.current = requestAnimationFrame(lerpLoop);

    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      if (animFrameIdRef.current) cancelAnimationFrame(animFrameIdRef.current);
    };
  }, []);

  // ONLY the center lens moves inside (shrinks & fades) while all other rims stay and rotate in different directions
  const [centerLensTransform, setCenterLensTransform] = useState<{
    scale: number;
    opacity: number;
  }>({
    scale: 1,
    opacity: 1,
  });

  // Rim rotation state
  const [isRimsRotating, setIsRimsRotating] = useState<boolean>(false);
  const [isOverlayFadingOut, setIsOverlayFadingOut] = useState<boolean>(false);

  // Handle Initial "MONITOR" Click
  const handleMonitorClick = () => {
    if (stage !== 'INITIAL') return;
    setStage('TRANSITION_TO_INPUT');
    setIsRimsRotating(true);
    setErrorMessage('');

    // Step 1: Only the center lens moves inside, shrinks, and fades out
    setCenterLensTransform({ scale: 0.15, opacity: 0 });

    // Step 2: Fades in, comes forward, and returns to full scale with the input box
    setTimeout(() => {
      setCenterLensTransform({ scale: 1, opacity: 1 });
      
      setTimeout(() => {
        // Step 3: Rims stop rotating once the input box appears
        setIsRimsRotating(false);
        setStage('INPUT_READY');
      }, 750);
    }, 900);
  };

  // Handle Connect Submission
  const handleConnectSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const cleanUrl = streamUrl.trim();
    if (!cleanUrl) {
      setErrorMessage('Please enter a video URL, RTSP link, or select a file.');
      return;
    }

    setStage('CONNECTING');
    setIsRimsRotating(true);
    setErrorMessage('');

    try {
      const success = await onConnect(cleanUrl);
      if (success) {
        // Stage 4: Success -> Only center lens shrinks and fades out again
        setCenterLensTransform({ scale: 0.12, opacity: 0 });

        setTimeout(() => {
          // Show glowing "Connection Successful" text in place of the center lens
          setStage('SUCCESS_TEXT');

          setTimeout(() => {
            // Slowly fade out entire intro overlay into live dashboard
            setIsOverlayFadingOut(true);
            setTimeout(() => {
              setStage('COMPLETE');
              onFinishIntro();
            }, 1200);
          }, 1400);
        }, 800);
      } else {
        setIsRimsRotating(false);
        setStage('INPUT_READY');
        setErrorMessage('Unable to connect to stream. Please verify the URL or try webcam 0.');
      }
    } catch (err: any) {
      setIsRimsRotating(false);
      setStage('INPUT_READY');
      setErrorMessage(err?.message || 'Connection failed.');
    }
  };

  // Handle Local File Upload
  const handleLocalUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setIsUploading(true);
    setErrorMessage('');

    try {
      const res = await onFileUpload(file);
      if (res.success && res.source) {
        setStreamUrl(res.source);
        setIsUploading(false);
      } else {
        setIsUploading(false);
        setErrorMessage(res.error || 'Failed to upload video file.');
      }
    } catch (err: any) {
      setIsUploading(false);
      setErrorMessage(err?.message || 'Upload error.');
    }
  };

  if (stage === 'COMPLETE') {
    return null;
  }

  // Calculate dynamic 2D multiplane tilt angles and offsets from parallax
  const tiltX = parallax.y * -4; // degrees
  const tiltY = parallax.x * 4;  // degrees

  return (
    <div
      className={`fixed inset-0 z-[100] bg-black flex flex-col items-center justify-center select-none overflow-hidden transition-opacity duration-1000 ${
        isOverlayFadingOut ? 'opacity-0 pointer-events-none' : 'opacity-100'
      }`}
      style={{ perspective: '1400px' }}
    >
      {/* Absolute solid pitch-black background with zero light refraction */}
      <div className="absolute inset-0 bg-[#000000] pointer-events-none" />

      {/* Brand Header Tag */}
      <div className="absolute top-4 sm:top-5 flex items-center space-x-2.5 opacity-80 pointer-events-none tracking-widest text-xs font-mono text-neutral-400 z-50">
        <Shield className="w-4 h-4 text-purple-400" />
        <span className="font-bold text-white tracking-widest">IBVAP</span>
        <span className="text-neutral-600">|</span>
        <span className="text-[10px] text-neutral-400">SURVEILLANCE INTELLIGENCE</span>
      </div>

      {/* 2D Multiplane Parallax CCTV Camera Lens Assembly */}
      <div
        className="relative w-[215vmin] h-[215vmin] flex items-center justify-center shrink-0 transition-transform duration-75 ease-out"
        style={{
          transformStyle: 'preserve-3d',
          transform: `rotateX(${tiltX}deg) rotateY(${tiltY}deg)`,
        }}
      >
        
        {/* ========================================================================= */}
        {/* PART 6: OUTMOST THICK RIM (Rotates Counter-Clockwise, Parallax Depth: 0px) */}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 pointer-events-none z-10 flex items-center justify-center"
          style={{ transform: 'translateZ(0px)' }}
        >
          <div
            className="w-full h-full flex items-center justify-center"
            style={{
              animation: isRimsRotating ? 'spinCounterClockwise 45s linear infinite' : 'none',
            }}
          >
            <img
              src={part6OuterRim}
              alt="CCTV Outermost Rim"
              className="w-full h-full object-contain pointer-events-none"
            />
          </div>
        </div>

        {/* Pure Solid Matte Black Outer Edge Ring */}
        <div className="absolute inset-0 rounded-full border-[20px] sm:border-[28px] md:border-[36px] border-[#000000] pointer-events-none z-12" />

        {/* ========================================================================= */}
        {/* SURROUNDING RIMS: STAY AT SCALE 1 & ROTATE WITH ENHANCED 2D PARALLAX      */}
        {/* ========================================================================= */}

        {/* PART 5: Outer Bezel Ring (Clockwise, Parallax Shift: 10px) */}
        <div
          className="absolute inset-0 pointer-events-none z-15 flex items-center justify-center"
          style={{
            transform: `translate3d(${parallax.x * 10}px, ${parallax.y * 10}px, 20px)`,
          }}
        >
          <div
            className="w-full h-full flex items-center justify-center"
            style={{
              animation: isRimsRotating ? 'spinClockwise 36s linear infinite' : 'none',
            }}
          >
            <img
              src={part5BezelRing}
              alt="Outer Bezel Ring"
              className="w-full h-full object-contain pointer-events-none"
            />
          </div>
        </div>

        {/* PART 4: Middle Unified IR LED Ring (Counter-Clockwise, Parallax Shift: 20px) */}
        <div
          className="absolute inset-0 pointer-events-none z-20 flex items-center justify-center"
          style={{
            transform: `translate3d(${parallax.x * 20}px, ${parallax.y * 20}px, 40px)`,
          }}
        >
          <div
            className="w-full h-full flex items-center justify-center"
            style={{
              animation: isRimsRotating ? 'spinCounterClockwise 24s linear infinite' : 'none',
            }}
          >
            <img
              src={part4LedRing}
              alt="Unified Middle IR LED Ring"
              className="w-full h-full object-contain pointer-events-none"
            />
          </div>
        </div>

        {/* PART 3: Concentric Focus Ring 3 (Clockwise, Parallax Shift: 30px) */}
        <div
          className="absolute inset-0 pointer-events-none z-25 flex items-center justify-center"
          style={{
            transform: `translate3d(${parallax.x * 30}px, ${parallax.y * 30}px, 60px)`,
          }}
        >
          <div
            className="w-full h-full flex items-center justify-center"
            style={{
              animation: isRimsRotating ? 'spinClockwise 18s linear infinite' : 'none',
            }}
          >
            <img
              src={part3Ring3}
              alt="Focus Ring 3"
              className="w-full h-full object-contain pointer-events-none"
            />
          </div>
        </div>

        {/* PART 2: Concentric Focus Ring 2 (Counter-Clockwise, Parallax Shift: 40px) */}
        <div
          className="absolute inset-0 pointer-events-none z-30 flex items-center justify-center"
          style={{
            transform: `translate3d(${parallax.x * 40}px, ${parallax.y * 40}px, 80px)`,
          }}
        >
          <div
            className="w-full h-full flex items-center justify-center"
            style={{
              animation: isRimsRotating ? 'spinCounterClockwise 12s linear infinite' : 'none',
            }}
          >
            <img
              src={part2Ring2}
              alt="Focus Ring 2"
              className="w-full h-full object-contain pointer-events-none"
            />
          </div>
        </div>

        {/* PART 1: Inner Concentric Focus Ring 1 (Clockwise, Parallax Shift: 50px) */}
        <div
          className="absolute inset-0 pointer-events-none z-35 flex items-center justify-center"
          style={{
            transform: `translate3d(${parallax.x * 50}px, ${parallax.y * 50}px, 100px)`,
          }}
        >
          <div
            className="w-full h-full flex items-center justify-center"
            style={{
              animation: isRimsRotating ? 'spinClockwise 8s linear infinite' : 'none',
            }}
          >
            <img
              src={part1Ring1}
              alt="Focus Ring 1"
              className="w-full h-full object-contain pointer-events-none"
            />
          </div>
        </div>

        {/* ========================================================================= */}
        {/* PART 0: CENTER LENS CORE (DEEPEST FOCAL DEPTH: 120px, MOVES INSIDE)      */}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 flex items-center justify-center transition-all duration-750 ease-[cubic-bezier(0.34,1.56,0.64,1)] z-40 pointer-events-none"
          style={{
            transform: `translate3d(${parallax.x * 60}px, ${parallax.y * 60}px, 120px) scale(${centerLensTransform.scale})`,
            opacity: centerLensTransform.opacity,
          }}
        >
          <img
            src={part0CenterCore}
            alt="Optical Purple CCTV Center Lens"
            className="w-full h-full object-contain pointer-events-none"
          />
        </div>

        {/* ========================================================================= */}
        {/* CENTRAL INTERACTIVE OVERLAY (Floating in front of all layers, Depth: 200px)*/}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 flex items-center justify-center z-[100] pointer-events-none"
          style={{
            transform: `translate3d(${parallax.x * 60}px, ${parallax.y * 60}px, 200px)`,
          }}
        >
          
          {/* STAGE 1: Center "MONITOR" Interactive Button (Fits within optical core) */}
          {stage === 'INITIAL' && (
            <button
              type="button"
              onClick={handleMonitorClick}
              className="pointer-events-auto group flex flex-col items-center justify-center w-28 h-28 sm:w-32 sm:h-32 md:w-36 md:h-36 rounded-full bg-black/80 hover:bg-black/95 border border-purple-400/70 hover:border-purple-300 shadow-[0_0_50px_rgba(147,51,234,0.75)] backdrop-blur-md cursor-pointer transition-all duration-300 hover:scale-105 active:scale-95"
            >
              <div className="relative flex items-center justify-center">
                <span className="w-4 h-4 rounded-full bg-purple-400 group-hover:bg-purple-300 animate-ping absolute opacity-75" />
                <Play className="w-7 h-7 sm:w-8 sm:h-8 text-purple-200 fill-purple-400 group-hover:text-white transition drop-shadow-[0_0_10px_rgba(168,85,247,0.9)]" />
              </div>
              <span className="mt-2 text-[11px] sm:text-xs font-bold tracking-[0.24em] text-white uppercase drop-shadow font-mono">
                MONITOR
              </span>
            </button>
          )}

          {/* STAGE 2 & 3: Single Unified Input Box + Connect Button (Fits comfortably inside center optical lens) */}
          {(stage === 'INPUT_READY' || stage === 'CONNECTING') && (
            <div className="pointer-events-auto flex flex-col items-center w-[36vmin] min-w-[240px] max-w-[310px] px-1 animate-in fade-in zoom-in-95 duration-500">
              <form
                onSubmit={handleConnectSubmit}
                className="w-full flex flex-col items-center gap-2.5"
              >
                {/* Single Unified Input Box */}
                <div className="w-full h-10 bg-black/95 backdrop-blur-2xl border border-purple-500/60 hover:border-purple-400/90 focus-within:border-purple-400 rounded-full px-3 flex items-center gap-2 shadow-[0_0_35px_rgba(147,51,234,0.6)] transition">
                  <Video className="w-3.5 h-3.5 text-purple-400 shrink-0" />
                  
                  <input
                    type="text"
                    value={streamUrl}
                    disabled={stage === 'CONNECTING'}
                    onChange={(e) => setStreamUrl(e.target.value)}
                    placeholder="URL, RTSP, or upload"
                    className="flex-1 bg-transparent text-[11px] sm:text-xs text-white placeholder-neutral-500 focus:outline-none font-mono py-1 min-w-0"
                  />

                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="video/mp4,video/avi,video/mkv,video/mov,video/webm"
                    onChange={handleLocalUpload}
                    className="hidden"
                  />

                  {/* Upload Action */}
                  <button
                    type="button"
                    disabled={isUploading || stage === 'CONNECTING'}
                    onClick={() => fileInputRef.current?.click()}
                    className="h-6 px-2.5 rounded-full bg-white/[0.1] hover:bg-white/[0.2] text-neutral-300 hover:text-white text-[10px] font-medium transition cursor-pointer flex items-center gap-1 shrink-0"
                    title="Upload video file"
                  >
                    {isUploading ? (
                      <RefreshCw className="w-3 h-3 animate-spin text-purple-300" />
                    ) : (
                      <Upload className="w-3 h-3 text-purple-300" />
                    )}
                    <span className="hidden sm:inline text-[10px]">Upload</span>
                  </button>
                </div>

                {/* Connect Button (Below Input Box) */}
                <button
                  type="submit"
                  disabled={stage === 'CONNECTING' || !streamUrl.trim()}
                  className="w-36 sm:w-40 h-9 rounded-full bg-purple-600 hover:bg-purple-500 text-white font-semibold text-xs tracking-wider uppercase transition flex items-center justify-center gap-1.5 shadow-[0_0_30px_rgba(147,51,234,0.7)] cursor-pointer disabled:opacity-50 active:scale-95"
                >
                  {stage === 'CONNECTING' ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin text-white" />
                      <span>Connecting...</span>
                    </>
                  ) : (
                    <>
                      <Radio className="w-3.5 h-3.5 text-white" />
                      <span>Connect</span>
                    </>
                  )}
                </button>
              </form>

              {/* Error Message */}
              {errorMessage && (
                <div className="mt-2 px-2.5 py-1 rounded-lg bg-rose-950/90 border border-rose-500/60 text-rose-300 text-[10px] flex items-center gap-1 animate-in fade-in max-w-full">
                  <AlertCircle className="w-3 h-3 shrink-0 text-rose-400" />
                  <span className="truncate">{errorMessage}</span>
                </div>
              )}
            </div>
          )}

          {/* STAGE 4: "Connection Successful" Center Glowing Text */}
          {stage === 'SUCCESS_TEXT' && (
            <div className="pointer-events-auto flex flex-col items-center justify-center text-center px-2 animate-in fade-in zoom-in-95 duration-500">
              <CheckCircle2 className="w-10 h-10 sm:w-12 sm:h-12 text-emerald-400 mb-1.5 drop-shadow-[0_0_20px_rgba(52,211,153,0.95)]" />
              <h2 className="text-sm sm:text-base font-bold text-white tracking-widest font-mono uppercase drop-shadow">
                Connection Successful
              </h2>
              <p className="text-[10px] sm:text-xs text-emerald-300/80 font-mono mt-1">
                Initializing 3D Tactical Surveillance...
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Bottom Status Hint */}
      <div className="absolute bottom-4 sm:bottom-5 text-neutral-600 font-mono text-[11px] tracking-widest uppercase z-50">
        {stage === 'INITIAL' && 'Click Monitor to Activate'}
        {stage === 'INPUT_READY' && 'Enter Surveillance Stream Source'}
        {stage === 'CONNECTING' && 'Establishing Neural Video Pipeline'}
        {stage === 'SUCCESS_TEXT' && 'Launching Live Dashboard'}
      </div>
    </div>
  );
};






