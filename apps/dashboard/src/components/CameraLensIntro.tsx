import React, { useState, useRef, useEffect } from 'react';
import {
  Upload,
  Radio,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  Play,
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
  onConnect: (source: string, cameraId?: string) => Promise<{ success: boolean; error?: string } | boolean>;
  onFileUpload: (file: File, onProgress?: (percent: number) => void) => Promise<{ success: boolean; source?: string; error?: string }>;
  initialSource?: string;
  onFinishIntro: () => void;
}

type IntroStage =
  | 'INITIAL'
  | 'COLLAPSE_IN'
  | 'EXPAND_OUT'
  | 'INPUT_READY'
  | 'CONNECTING'
  | 'SUCCESS_TEXT'
  | 'EXPAND_OUT_SUCCESS'
  | 'COMPLETE';

export const CameraLensIntro: React.FC<CameraLensIntroProps> = ({
  onConnect,
  onFileUpload,
  initialSource = '',
  onFinishIntro,
}) => {
  const [stage, setStage] = useState<IntroStage>('INITIAL');
  const [streamUrl, setStreamUrl] = useState<string>(initialSource || 'data/videos/6187935-uhd_3840_2160_30fps.mp4');
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [uploadPercent, setUploadPercent] = useState<number>(0);
  const [uploadFilename, setUploadFilename] = useState<string>('');
  const [errorMessage, setErrorMessage] = useState<string>('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Parallax mouse position state (damped coordinates)
  const [parallax, setParallax] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const mouseTargetRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });
  const currentParallaxRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });
  const animFrameIdRef = useRef<number | null>(null);

  // Layer inward/outward motion state
  const [isCollapsed, setIsCollapsed] = useState<boolean>(false);
  const [isStaticLocked, setIsStaticLocked] = useState<boolean>(false);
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

  // Handle Connect Submission:
  // 1. Rims move inside and stay paused inside during connecting and connection successful display.
  // 2. Rims bloom/move back out AND dashboard simultaneously starts appearing.
  // 3. By the time rims finish moving out and lock into the static image, the dashboard is fully revealed.
  const handleConnectSubmit = async (e?: React.FormEvent, overrideUrl?: string) => {
    if (e) e.preventDefault();
    const cleanUrl = (overrideUrl || streamUrl).trim();
    if (!cleanUrl) {
      setErrorMessage('Please enter a video URL, RTSP link, or select a file.');
      return;
    }

    // Step 1: Execute the exact same inward rim collapse and stay paused inside
    setIsCollapsed(true);
    setCenterCoreOpacity(0);
    setCenterCoreScale(0.15);
    setStage('CONNECTING');
    setErrorMessage('');

    try {
      const res = await onConnect(cleanUrl);
      const isSuccess = typeof res === 'boolean' ? res : res?.success;
      const errorMsg =
        typeof res === 'object' && res?.error
          ? res.error
          : 'Unable to connect to stream. Please verify the URL or try webcam 0.';

      if (isSuccess) {
        // Step 2: Connection successful displayed while STILL paused inside
        setStage('SUCCESS_TEXT');

        // Step 3: Hold "Connection Successful" for 1000ms while rims remain paused inside
        setTimeout(() => {
          // Step 4: Simultaneously trigger rims moving out AND start revealing dashboard
          setIsCollapsed(false);
          setCenterCoreOpacity(1);
          setCenterCoreScale(1);
          setStage('EXPAND_OUT_SUCCESS');

          // Simultaneously start crossfading to static background and revealing dashboard underneath
          setIsStaticLocked(true);
          setIsOverlayFadingOut(true);

          // Step 5: By the time rims reach full extension (850ms), complete transition
          setTimeout(() => {
            setStage('COMPLETE');
            onFinishIntro();
          }, 850);
        }, 1000);
      } else {
        // If connection fails, smoothly bloom rims back out to the input form with specific error message
        setIsCollapsed(false);
        setCenterCoreOpacity(1);
        setCenterCoreScale(1);
        setStage('INPUT_READY');
        setErrorMessage(errorMsg);
      }
    } catch (err: any) {
      setIsCollapsed(false);
      setCenterCoreOpacity(1);
      setCenterCoreScale(1);
      setStage('INPUT_READY');
      setErrorMessage(err?.message || 'Connection failed.');
    }
  };

  // Handle Local File Upload
  const handleLocalUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setIsUploading(true);
    setUploadPercent(0);
    setUploadFilename(file.name);
    setErrorMessage('');

    try {
      const res = await onFileUpload(file, (pct) => setUploadPercent(pct));
      if (res.success && res.source) {
        setUploadPercent(100);
        setStreamUrl(res.source);
        setIsUploading(false);
        localStorage.setItem('ibvap_intro_dismissed', 'true');
        // Automatically start connection & transition into dashboard
        onConnect(res.source).catch(console.error);
        setStage('COMPLETE');
        onFinishIntro();
      } else {
        setIsUploading(false);
        setErrorMessage(res.error || 'Failed to upload video file.');
      }
    } catch (err: any) {
      setIsUploading(false);
      setErrorMessage(err?.message || 'Upload error.');
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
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
      className={`fixed inset-0 z-50 flex items-center justify-center bg-black overflow-hidden select-none transition-opacity duration-700 ${
        isOverlayFadingOut ? 'opacity-0 pointer-events-none' : 'opacity-100'
      }`}
      style={{ perspective: '1400px' }}
    >
      {/* Top Bar with Brand & Direct Skip Button */}
      <div className="absolute top-4 left-6 right-6 flex items-center justify-between z-50">
        <div className="flex items-center space-x-2 text-white/80 font-mono text-xs tracking-widest uppercase">
          <span className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
          <span>IBVAP SURVEILLANCE SYSTEM</span>
        </div>
        <button
          type="button"
          onClick={() => {
            localStorage.setItem('ibvap_intro_dismissed', 'true');
            setStage('COMPLETE');
            onFinishIntro();
          }}
          className="px-3.5 py-1.5 rounded-full bg-white/10 hover:bg-white/20 border border-white/20 text-white font-mono text-xs tracking-wider transition-all duration-200 cursor-pointer hover:scale-105 flex items-center gap-1.5"
          title="Directly Open Tactical Dashboard"
        >
          <span>Enter Dashboard</span>
          <span>&rarr;</span>
        </button>
      </div>

      {/* Pitch-black background that fades synchronously as rims bloom out to reveal dashboard */}
      <div
        className={`absolute inset-0 bg-[#000000] pointer-events-none transition-opacity duration-800 ease-out ${
          isOverlayFadingOut ? 'opacity-0' : 'opacity-100'
        }`}
      />

      {/* Brand Header: Minimal Camera Structure Logo */}
      <div className="absolute top-4 sm:top-5 flex items-center space-x-2.5 pointer-events-none tracking-widest text-xs font-mono z-50">
        <svg viewBox="0 0 24 24" fill="none" className="w-5 h-5 text-white/90" xmlns="http://www.w3.org/2000/svg">
          {/* Outer CCTV Housing Rim */}
          <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="1.2" strokeOpacity="0.9" />
          {/* Stepped Bezel Ring */}
          <circle cx="12" cy="12" r="8" stroke="currentColor" strokeWidth="0.8" strokeOpacity="0.4" strokeDasharray="1.5 1.5" />
          {/* IR LED Array (8 minimalist dots) */}
          <circle cx="12" cy="4.8" r="0.6" fill="currentColor" fillOpacity="0.8" />
          <circle cx="17.1" cy="6.9" r="0.6" fill="currentColor" fillOpacity="0.8" />
          <circle cx="19.2" cy="12" r="0.6" fill="currentColor" fillOpacity="0.8" />
          <circle cx="17.1" cy="17.1" r="0.6" fill="currentColor" fillOpacity="0.8" />
          <circle cx="12" cy="19.2" r="0.6" fill="currentColor" fillOpacity="0.8" />
          <circle cx="6.9" cy="17.1" r="0.6" fill="currentColor" fillOpacity="0.8" />
          <circle cx="4.8" cy="12" r="0.6" fill="currentColor" fillOpacity="0.8" />
          <circle cx="6.9" cy="6.9" r="0.6" fill="currentColor" fillOpacity="0.8" />
          {/* Optical Barrel Rings */}
          <circle cx="12" cy="12" r="5.2" stroke="currentColor" strokeWidth="1.1" strokeOpacity="0.9" />
          <circle cx="12" cy="12" r="3.2" stroke="currentColor" strokeWidth="0.8" strokeOpacity="0.5" />
          {/* Center Core Sensor */}
          <circle cx="12" cy="12" r="1.5" fill="currentColor" />
        </svg>
        <span className="font-bold text-white text-sm tracking-widest font-mono">IBVAP</span>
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
        {/* STATIC STRUCTURE BACKGROUND (Fades in when locking into static mode)      */}
        {/* ========================================================================= */}
        <div
          className={`absolute inset-0 pointer-events-none z-0 flex items-center justify-center transition-opacity duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            isStaticLocked ? 'opacity-100' : 'opacity-0'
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
          className={`absolute inset-0 pointer-events-none z-10 flex items-center justify-center transition-all duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            isStaticLocked ? 'opacity-0' : isCollapsed ? 'opacity-70' : 'opacity-90'
          }`}
          style={{
            transform: isCollapsed
              ? 'translate3d(0px, 0px, -40px) scale(0.88)'
              : 'translate3d(0px, 0px, 0px) scale(1)',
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
          className={`absolute inset-0 pointer-events-none z-15 flex items-center justify-center transition-all duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            isStaticLocked ? 'opacity-0' : isCollapsed ? 'opacity-60' : 'opacity-90'
          }`}
          style={{
            transform: isCollapsed
              ? `translate3d(${parallax.x * 4}px, ${parallax.y * 4}px, -70px) scale(0.78)`
              : `translate3d(${parallax.x * 10}px, ${parallax.y * 10}px, 20px) scale(1)`,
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
          className={`absolute inset-0 pointer-events-none z-20 flex items-center justify-center transition-all duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            isStaticLocked ? 'opacity-0' : isCollapsed ? 'opacity-50' : 'opacity-90'
          }`}
          style={{
            transform: isCollapsed
              ? `translate3d(${parallax.x * 8}px, ${parallax.y * 8}px, -100px) scale(0.66)`
              : `translate3d(${parallax.x * 20}px, ${parallax.y * 20}px, 40px) scale(1)`,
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
          className={`absolute inset-0 pointer-events-none z-25 flex items-center justify-center transition-all duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            isStaticLocked ? 'opacity-0' : isCollapsed ? 'opacity-40' : 'opacity-90'
          }`}
          style={{
            transform: isCollapsed
              ? `translate3d(${parallax.x * 12}px, ${parallax.y * 12}px, -130px) scale(0.52)`
              : `translate3d(${parallax.x * 30}px, ${parallax.y * 30}px, 60px) scale(1)`,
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
          className={`absolute inset-0 pointer-events-none z-30 flex items-center justify-center transition-all duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            isStaticLocked ? 'opacity-0' : isCollapsed ? 'opacity-30' : 'opacity-90'
          }`}
          style={{
            transform: isCollapsed
              ? `translate3d(${parallax.x * 16}px, ${parallax.y * 16}px, -160px) scale(0.38)`
              : `translate3d(${parallax.x * 40}px, ${parallax.y * 40}px, 80px) scale(1)`,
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
          className={`absolute inset-0 pointer-events-none z-35 flex items-center justify-center transition-all duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            isStaticLocked ? 'opacity-0' : isCollapsed ? 'opacity-20' : 'opacity-90'
          }`}
          style={{
            transform: isCollapsed
              ? `translate3d(${parallax.x * 20}px, ${parallax.y * 20}px, -190px) scale(0.26)`
              : `translate3d(${parallax.x * 50}px, ${parallax.y * 50}px, 100px) scale(1)`,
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
          className={`absolute inset-0 flex items-center justify-center transition-all duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] z-40 pointer-events-none ${
            isStaticLocked ? 'opacity-0' : ''
          }`}
          style={{
            transform: `translate3d(${parallax.x * 60}px, ${parallax.y * 60}px, 120px) scale(${centerCoreScale})`,
            opacity: isStaticLocked ? 0 : centerCoreOpacity,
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
          
          {/* STAGE 1: Center "MONITOR" Interactive Button (No Background, No Glow, Responsive Hover) */}
          {stage === 'INITIAL' && (
            <button
              type="button"
              onClick={handleMonitorClick}
              className="pointer-events-auto group flex flex-col items-center justify-center w-[54vmin] h-[54vmin] rounded-full bg-transparent border-0 outline-none cursor-pointer transition-all duration-300 active:scale-90 select-none"
            >
              {/* Clean Play Triangle with responsive hover scaling and brightening */}
              <div className="flex items-center justify-center transition-all duration-300 ease-out group-hover:scale-125 group-hover:-translate-y-1">
                <Play className="w-10 h-10 sm:w-12 sm:h-12 text-white/70 fill-white/60 group-hover:text-white group-hover:fill-white translate-x-0.5 transition-all duration-300" />
              </div>

              {/* Clean MONITOR Text with letter-spacing expansion & bright highlight on hover */}
              <span className="mt-4 text-xs sm:text-sm font-bold tracking-[0.35em] group-hover:tracking-[0.6em] text-neutral-400 group-hover:text-white uppercase font-mono transition-all duration-300 ease-out group-hover:scale-105">
                MONITOR
              </span>
            </button>
          )}

          {/* STAGE 2: Semi-Transparent Input Box (+30% length expansion when active) + Compact Connect Button */}
          {(stage === 'EXPAND_OUT' || stage === 'INPUT_READY') && (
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
                    onFocus={() => setIsInputActive(true)}
                    onBlur={() => setIsInputActive(false)}
                    onChange={(e) => setStreamUrl(e.target.value)}
                    placeholder="URL, RTSP, or upload"
                    className="flex-1 bg-transparent text-xs sm:text-[13px] text-white placeholder-neutral-400 focus:outline-none font-mono py-1 min-w-0"
                  />

                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="video/*,.mp4,.avi,.mkv,.mov,.webm,.m4v,.flv,.wmv,.ts"
                    onChange={handleLocalUpload}
                    className="hidden"
                  />

                  {/* Upload Action */}
                  <button
                    type="button"
                    disabled={isUploading}
                    onClick={(e) => {
                      e.stopPropagation();
                      if (fileInputRef.current) fileInputRef.current.value = '';
                      fileInputRef.current?.click();
                    }}
                    className="h-7 px-3 rounded-full bg-white/[0.12] hover:bg-white/[0.22] text-neutral-200 hover:text-white text-[11px] font-medium transition cursor-pointer flex items-center gap-1.5 shrink-0 disabled:opacity-50"
                    title="Upload video file"
                  >
                    {isUploading ? (
                      <RefreshCw className="w-3.5 h-3.5 animate-spin text-neutral-200" />
                    ) : (
                      <Upload className="w-3.5 h-3.5 text-neutral-200" />
                    )}
                    <span className="text-[11px]">{isUploading ? (uploadPercent > 0 ? `${uploadPercent}%` : 'Uploading...') : 'Upload'}</span>
                  </button>
                </div>

                {/* Neutral Solid Connect Button */}
                <button
                  type="submit"
                  disabled={!streamUrl.trim()}
                  className="w-28 sm:w-32 h-7 sm:h-8 rounded-full bg-white hover:bg-neutral-200 text-black font-semibold text-[10px] sm:text-[11px] tracking-wider uppercase transition flex items-center justify-center gap-1.5 shadow-lg cursor-pointer disabled:opacity-40 active:scale-95"
                >
                  <Radio className="w-3.5 h-3.5 text-black" />
                  <span>Connect</span>
                </button>
              </form>

              {/* Upload Progress Bar */}
              {isUploading && (
                <div className="mt-2.5 w-full max-w-sm bg-black/85 border border-white/20 p-2.5 rounded-xl space-y-1.5 backdrop-blur-md animate-fade-in select-none">
                  <div className="flex items-center justify-between text-[11px] font-mono font-bold text-emerald-300">
                    <span className="truncate max-w-[200px]">Uploading: {uploadFilename || 'video'}</span>
                    <span>{uploadPercent}%</span>
                  </div>
                  <div className="w-full h-1.5 bg-neutral-800 rounded-full overflow-hidden border border-white/10">
                    <div
                      className="h-full bg-gradient-to-r from-emerald-500 to-sky-400 transition-all duration-150 ease-out rounded-full shadow-[0_0_8px_rgba(52,211,153,0.8)]"
                      style={{ width: `${Math.max(3, uploadPercent)}%` }}
                    />
                  </div>
                </div>
              )}

              {/* Error Message */}
              {errorMessage && (
                <div className="mt-2 px-2.5 py-1 rounded-lg bg-rose-950/90 border border-rose-500/60 text-rose-300 text-[10px] flex items-center gap-1 animate-in fade-in max-w-full">
                  <AlertCircle className="w-3 h-3 shrink-0 text-rose-400" />
                  <span className="truncate">{errorMessage}</span>
                </div>
              )}
            </div>
          )}

          {/* STAGE 3: "CONNECTING..." Center Neutral Indicator (Rims Paused Inside) */}
          {stage === 'CONNECTING' && (
            <div className="pointer-events-auto flex flex-col items-center justify-center text-center px-4 animate-in fade-in duration-400">
              <RefreshCw className="w-8 h-8 sm:w-10 sm:h-10 text-neutral-300 animate-spin mb-3" />
              <h2 className="text-xs sm:text-sm font-bold tracking-[0.35em] text-white uppercase font-mono">
                CONNECTING...
              </h2>
              <p className="text-[10px] sm:text-xs text-neutral-400 font-mono mt-1 tracking-wider">
                Establishing neural video pipeline
              </p>
            </div>
          )}

          {/* STAGE 4: "CONNECTION SUCCESSFUL" (Initially Paused Inside, then Rims Bloom Out) */}
          {(stage === 'SUCCESS_TEXT' || stage === 'EXPAND_OUT_SUCCESS') && (
            <div className="pointer-events-auto flex flex-col items-center justify-center text-center px-4 animate-in fade-in zoom-in-95 duration-400">
              <CheckCircle2 className="w-9 h-9 sm:w-11 sm:h-11 text-white mb-2" />
              <h2 className="text-xs sm:text-sm font-bold tracking-[0.35em] text-white uppercase font-mono">
                CONNECTION SUCCESSFUL
              </h2>
              <p className="text-[10px] sm:text-xs text-neutral-400 font-mono mt-1 tracking-wider">
                Launching Tactical Surveillance Feed...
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
        {stage === 'CONNECTING' && 'Establishing Neural Video Pipeline...'}
        {(stage === 'SUCCESS_TEXT' || stage === 'EXPAND_OUT_SUCCESS') && 'Launching Live Dashboard...'}
      </div>
    </div>
  );
};
