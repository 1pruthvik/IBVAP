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

import part0CenterCore from '../assets/lens_parts/part0_center_core.webp';
import part1Ring1 from '../assets/lens_parts/part1_ring1.webp';
import part2Ring2 from '../assets/lens_parts/part2_ring2.webp';
import part3Ring3 from '../assets/lens_parts/part3_ring3.webp';
import part4LedRing from '../assets/lens_parts/part4_led_ring.webp';
import part5BezelRing from '../assets/lens_parts/part5_bezel_ring.webp';
import part6OuterRim from '../assets/lens_parts/part6_outer_rim.webp';
import cctvStaticMaster from '../assets/cctv_lens_intro.jpg';

interface CameraLensIntroProps {
  onConnect: (source: string, cameraId?: string) => Promise<boolean>;
  onFileUpload: (file: File) => Promise<{ success: boolean; source?: string; error?: string }>;
  initialSource?: string;
  onFinishIntro: () => void;
}

type IntroStage = 'INITIAL' | 'COLLAPSE_IN' | 'EXPAND_OUT' | 'INPUT_READY' | 'CONNECTING' | 'SUCCESS_TEXT' | 'COMPLETE';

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

  // Layer inward/outward motion state
  const [isCollapsed, setIsCollapsed] = useState<boolean>(false);
  const [isSuccessCollapsing, setIsSuccessCollapsing] = useState<boolean>(false);
  const [isOverlayFadingOut, setIsOverlayFadingOut] = useState<boolean>(false);

  // Center optical core specific transform
  const [centerCoreOpacity, setCenterCoreOpacity] = useState<number>(1);
  const [centerCoreScale, setCenterCoreScale] = useState<number>(1);
  const [isInputActive, setIsInputActive] = useState<boolean>(false);

  // High-performance smooth 60fps parallax loop (passive events + GPU lerp)
  useEffect(() => {
    let isMounted = true;

    const handleMouseMove = (e: MouseEvent) => {
      const { innerWidth, innerHeight } = window;
      const nx = (e.clientX / innerWidth) * 2 - 1;
      const ny = (e.clientY / innerHeight) * 2 - 1;
      mouseTargetRef.current = { x: nx, y: ny };
    };

    window.addEventListener('mousemove', handleMouseMove, { passive: true });

    const lerpLoop = () => {
      if (!isMounted) return;
      const target = mouseTargetRef.current;
      const current = currentParallaxRef.current;
      current.x += (target.x - current.x) * 0.045;
      current.y += (target.y - current.y) * 0.045;
      setParallax({ x: current.x, y: current.y });
      animFrameIdRef.current = requestAnimationFrame(lerpLoop);
    };

    animFrameIdRef.current = requestAnimationFrame(lerpLoop);

    return () => {
      isMounted = false;
      window.removeEventListener('mousemove', handleMouseMove);
      if (animFrameIdRef.current) cancelAnimationFrame(animFrameIdRef.current);
    };
  }, []);

  // Handle Initial "MONITOR" Click: Move all layers inside, then bloom outward with the connect form
  const handleMonitorClick = () => {
    if (stage !== 'INITIAL') return;
    setStage('COLLAPSE_IN');
    setErrorMessage('');

    // Step 1: All layers collapse/move inside towards the central core
    setIsCollapsed(true);
    setCenterCoreOpacity(0);
    setCenterCoreScale(0.15);

    // Step 2: After collapsing inside, all layers smoothly move outwards back to full scale with the new connect form
    setTimeout(() => {
      setIsCollapsed(false);
      setCenterCoreOpacity(1);
      setCenterCoreScale(1);
      setStage('EXPAND_OUT');

      setTimeout(() => {
        setStage('INPUT_READY');
      }, 750);
    }, 650);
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
    setErrorMessage('');

    try {
      const success = await onConnect(cleanUrl);
      if (success) {
        // Step 1: Show "Connection Successful" in the center optical core
        setCenterCoreOpacity(0);
        setCenterCoreScale(0.12);
        setStage('SUCCESS_TEXT');

        // Step 2: After displaying "Connection Successful", ALL layers move inside again and fade out
        setTimeout(() => {
          setIsSuccessCollapsing(true);
          setIsOverlayFadingOut(true);

          setTimeout(() => {
            setStage('COMPLETE');
            onFinishIntro();
          }, 1100);
        }, 1300);
      } else {
        setStage('INPUT_READY');
        setErrorMessage('Unable to connect to stream. Please verify the URL or try webcam 0.');
      }
    } catch (err: any) {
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

  // Calculate dynamic 2D multiplane tilt angles from parallax
  const tiltX = parallax.y * -4; // degrees
  const tiltY = parallax.x * 4;  // degrees

  return (
    <div
      className={`fixed inset-0 z-[100] bg-black flex flex-col items-center justify-center select-none overflow-hidden transition-opacity duration-1000 ${
        isOverlayFadingOut ? 'opacity-0 pointer-events-none' : 'opacity-100'
      }`}
      style={{ perspective: '1400px' }}
    >
      {/* Pitch-black background that fades synchronously on success to reveal dashboard static background */}
      <div
        className={`absolute inset-0 bg-[#000000] pointer-events-none transition-opacity duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)] ${
          isSuccessCollapsing ? 'opacity-0' : 'opacity-100'
        }`}
      />

      {/* Brand Header Tag */}
      <div className="absolute top-4 sm:top-5 flex items-center space-x-2.5 opacity-80 pointer-events-none tracking-widest text-xs font-mono text-neutral-400 z-50">
        <Shield className="w-4 h-4 text-purple-400" />
        <span className="font-bold text-white tracking-widest">IBVAP</span>
        <span className="text-neutral-600">|</span>
        <span className="text-[10px] text-neutral-400">SURVEILLANCE INTELLIGENCE</span>
      </div>

      {/* 2D Multiplane Parallax CCTV Camera Lens Assembly */}
      <div
        className="relative w-[215vmin] h-[215vmin] flex items-center justify-center shrink-0 transition-transform duration-100 ease-out will-change-transform"
        style={{
          transformStyle: 'preserve-3d',
          transform: `rotateX(${tiltX}deg) rotateY(${tiltY}deg)`,
        }}
      >
        
        {/* ========================================================================= */}
        {/* STATIC STRUCTURE BACKGROUND (Fades in at the exact same rate on success)  */}
        {/* ========================================================================= */}
        <div
          className={`absolute inset-0 pointer-events-none z-0 flex items-center justify-center transition-opacity duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            isSuccessCollapsing ? 'opacity-90' : 'opacity-0'
          }`}
        >
          <img
            src={cctvStaticMaster}
            alt="Static CCTV Structure Background"
            className="w-full h-full object-contain pointer-events-none brightness-[0.75]"
          />
        </div>

        {/* ========================================================================= */}
        {/* PART 6: OUTMOST THICK RIM                                                 */}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 pointer-events-none z-10 flex items-center justify-center transition-all duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)]"
          style={{
            transform: isSuccessCollapsing
              ? 'translate3d(0px, 0px, -80px) scale(0.60)'
              : isCollapsed
              ? 'translate3d(0px, 0px, -40px) scale(0.88)'
              : 'translate3d(0px, 0px, 0px) scale(1)',
            opacity: isSuccessCollapsing ? 0 : isCollapsed ? 0.7 : 0.9,
          }}
        >
          <img
            src={part6OuterRim}
            alt="CCTV Outermost Rim"
            className="w-full h-full object-contain pointer-events-none brightness-[0.75]"
          />
        </div>

        {/* Pure Solid Matte Black Outer Edge Ring */}
        <div className="absolute inset-0 rounded-full border-[20px] sm:border-[28px] md:border-[36px] border-[#000000] pointer-events-none z-12" />

        {/* ========================================================================= */}
        {/* PART 5: Outer Bezel Ring                                                  */}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 pointer-events-none z-15 flex items-center justify-center transition-all duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)]"
          style={{
            transform: isSuccessCollapsing
              ? 'translate3d(0px, 0px, -110px) scale(0.48)'
              : isCollapsed
              ? `translate3d(${parallax.x * 4}px, ${parallax.y * 4}px, -70px) scale(0.78)`
              : `translate3d(${parallax.x * 10}px, ${parallax.y * 10}px, 20px) scale(1)`,
            opacity: isSuccessCollapsing ? 0 : isCollapsed ? 0.6 : 0.9,
          }}
        >
          <img
            src={part5BezelRing}
            alt="Outer Bezel Ring"
            className="w-full h-full object-contain pointer-events-none brightness-[0.75]"
          />
        </div>

        {/* ========================================================================= */}
        {/* PART 4: Middle Unified IR LED Ring                                        */}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 pointer-events-none z-20 flex items-center justify-center transition-all duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)]"
          style={{
            transform: isSuccessCollapsing
              ? 'translate3d(0px, 0px, -140px) scale(0.38)'
              : isCollapsed
              ? `translate3d(${parallax.x * 8}px, ${parallax.y * 8}px, -100px) scale(0.66)`
              : `translate3d(${parallax.x * 20}px, ${parallax.y * 20}px, 40px) scale(1)`,
            opacity: isSuccessCollapsing ? 0 : isCollapsed ? 0.5 : 0.9,
          }}
        >
          <img
            src={part4LedRing}
            alt="Unified Middle IR LED Ring"
            className="w-full h-full object-contain pointer-events-none brightness-[0.75]"
          />
        </div>

        {/* ========================================================================= */}
        {/* PART 3: Concentric Focus Ring 3                                           */}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 pointer-events-none z-25 flex items-center justify-center transition-all duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)]"
          style={{
            transform: isSuccessCollapsing
              ? 'translate3d(0px, 0px, -170px) scale(0.28)'
              : isCollapsed
              ? `translate3d(${parallax.x * 12}px, ${parallax.y * 12}px, -130px) scale(0.52)`
              : `translate3d(${parallax.x * 30}px, ${parallax.y * 30}px, 60px) scale(1)`,
            opacity: isSuccessCollapsing ? 0 : isCollapsed ? 0.4 : 0.9,
          }}
        >
          <img
            src={part3Ring3}
            alt="Focus Ring 3"
            className="w-full h-full object-contain pointer-events-none brightness-[0.75]"
          />
        </div>

        {/* ========================================================================= */}
        {/* PART 2: Concentric Focus Ring 2                                           */}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 pointer-events-none z-30 flex items-center justify-center transition-all duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)]"
          style={{
            transform: isSuccessCollapsing
              ? 'translate3d(0px, 0px, -200px) scale(0.20)'
              : isCollapsed
              ? `translate3d(${parallax.x * 16}px, ${parallax.y * 16}px, -160px) scale(0.38)`
              : `translate3d(${parallax.x * 40}px, ${parallax.y * 40}px, 80px) scale(1)`,
            opacity: isSuccessCollapsing ? 0 : isCollapsed ? 0.3 : 0.9,
          }}
        >
          <img
            src={part2Ring2}
            alt="Focus Ring 2"
            className="w-full h-full object-contain pointer-events-none brightness-[0.75]"
          />
        </div>

        {/* ========================================================================= */}
        {/* PART 1: Inner Concentric Focus Ring 1                                     */}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 pointer-events-none z-35 flex items-center justify-center transition-all duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)]"
          style={{
            transform: isSuccessCollapsing
              ? 'translate3d(0px, 0px, -230px) scale(0.12)'
              : isCollapsed
              ? `translate3d(${parallax.x * 20}px, ${parallax.y * 20}px, -190px) scale(0.26)`
              : `translate3d(${parallax.x * 50}px, ${parallax.y * 50}px, 100px) scale(1)`,
            opacity: isSuccessCollapsing ? 0 : isCollapsed ? 0.2 : 0.9,
          }}
        >
          <img
            src={part1Ring1}
            alt="Focus Ring 1"
            className="w-full h-full object-contain pointer-events-none brightness-[0.75]"
          />
        </div>

        {/* ========================================================================= */}
        {/* PART 0: CENTER LENS CORE (Moves inside on collapse, blooms out on expand) */}
        {/* ========================================================================= */}
        <div
          className="absolute inset-0 flex items-center justify-center transition-all duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)] z-40 pointer-events-none"
          style={{
            transform: isSuccessCollapsing
              ? 'translate3d(0px, 0px, -260px) scale(0.08)'
              : `translate3d(${parallax.x * 60}px, ${parallax.y * 60}px, 120px) scale(${centerCoreScale})`,
            opacity: isSuccessCollapsing ? 0 : centerCoreOpacity,
          }}
        >
          <img
            src={part0CenterCore}
            alt="Optical Purple CCTV Center Lens"
            className="w-full h-full object-contain pointer-events-none brightness-[0.9]"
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
          
          {/* STAGE 1: Center "MONITOR" Interactive Button (Matches center aperture size, transparent background) */}
          {stage === 'INITIAL' && (
            <button
              type="button"
              onClick={handleMonitorClick}
              className="pointer-events-auto group flex flex-col items-center justify-center w-[54vmin] h-[54vmin] rounded-full bg-transparent border-0 outline-none cursor-pointer transition-transform duration-300 active:scale-95"
            >
              <div className="relative flex items-center justify-center transition-transform duration-300 group-hover:scale-110">
                <span className="w-8 h-8 rounded-full bg-purple-400 group-hover:bg-purple-300 animate-ping absolute opacity-60 pointer-events-none" />
                <Play className="w-12 h-12 sm:w-14 sm:h-14 md:w-16 md:h-16 text-purple-200 fill-purple-400 group-hover:text-white transition drop-shadow-[0_0_20px_rgba(168,85,247,0.95)]" />
              </div>
              <span className="mt-3.5 text-xs sm:text-sm md:text-base font-bold tracking-[0.3em] text-white uppercase drop-shadow-[0_0_12px_rgba(168,85,247,0.8)] font-mono transition-colors duration-300 group-hover:text-purple-200">
                MONITOR
              </span>
            </button>
          )}

          {/* STAGE 2 & 3: Semi-Transparent Input Box (+30% length expansion when active) + Compact Connect Button */}
          {(stage === 'EXPAND_OUT' || stage === 'INPUT_READY' || stage === 'CONNECTING') && (
            <div
              className={`pointer-events-auto flex flex-col items-center px-2 animate-in fade-in zoom-in-90 duration-700 transition-all duration-500 ease-[cubic-bezier(0.16,1,0.3,1)] ${
                isInputActive
                  ? 'w-[64vmin] min-w-[450px] max-w-[620px]'
                  : 'w-[48vmin] min-w-[340px] max-w-[470px]'
              }`}
            >
              <form
                onSubmit={handleConnectSubmit}
                className="w-full flex flex-col items-center gap-2.5"
              >
                {/* Single Unified Input Box - Semi-Transparent & Expands on Focus/Click */}
                <div
                  onClick={() => setIsInputActive(true)}
                  className={`w-full h-11 border-0 rounded-full px-4 flex items-center gap-3 shadow-2xl transition-all duration-500 backdrop-blur-md ${
                    isInputActive
                      ? 'bg-black/80 shadow-[0_0_25px_rgba(0,0,0,0.8)] ring-1 ring-white/20'
                      : 'bg-black/55 hover:bg-black/70'
                  }`}
                >
                  <Video className="w-4 h-4 text-neutral-300 shrink-0" />
                  
                  <input
                    type="text"
                    value={streamUrl}
                    disabled={stage === 'CONNECTING'}
                    onFocus={() => setIsInputActive(true)}
                    onBlur={() => setIsInputActive(false)}
                    onChange={(e) => setStreamUrl(e.target.value)}
                    placeholder="URL, RTSP, or upload"
                    className="flex-1 bg-transparent text-xs sm:text-[13px] text-white placeholder-neutral-400 focus:outline-none font-mono py-1 min-w-0"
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
                    onClick={(e) => {
                      e.stopPropagation();
                      fileInputRef.current?.click();
                    }}
                    className="h-7 px-3 rounded-full bg-white/[0.14] hover:bg-white/[0.24] text-neutral-100 hover:text-white text-[11px] font-medium transition cursor-pointer flex items-center gap-1.5 shrink-0"
                    title="Upload video file"
                  >
                    {isUploading ? (
                      <RefreshCw className="w-3.5 h-3.5 animate-spin text-purple-300" />
                    ) : (
                      <Upload className="w-3.5 h-3.5 text-purple-300" />
                    )}
                    <span className="text-[11px]">Upload</span>
                  </button>
                </div>

                {/* Small Solid Connect Button */}
                <button
                  type="submit"
                  disabled={stage === 'CONNECTING' || !streamUrl.trim()}
                  className="w-28 sm:w-32 h-7 sm:h-8 rounded-full bg-purple-600 hover:bg-purple-500 text-white font-semibold text-[10px] sm:text-[11px] tracking-wider uppercase transition flex items-center justify-center gap-1.5 shadow-md cursor-pointer disabled:opacity-40 active:scale-95"
                >
                  {stage === 'CONNECTING' ? (
                    <>
                      <RefreshCw className="w-3 h-3 animate-spin text-white" />
                      <span>Connecting...</span>
                    </>
                  ) : (
                    <>
                      <Radio className="w-3 h-3 text-white" />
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
        {stage === 'COLLAPSE_IN' && 'Calibrating Optics...'}
        {(stage === 'EXPAND_OUT' || stage === 'INPUT_READY') && 'Enter Surveillance Stream Source'}
        {stage === 'CONNECTING' && 'Establishing Neural Video Pipeline'}
        {stage === 'SUCCESS_TEXT' && 'Launching Live Dashboard'}
      </div>
    </div>
  );
};
