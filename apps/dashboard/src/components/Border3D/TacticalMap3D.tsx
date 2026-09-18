import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import {
  Edit3,
  Trash2,
  AlertTriangle,
  Camera as CameraIcon,
  Tag,
} from 'lucide-react';
import { DetectedTarget, CameraItem } from '../../App';

export interface VirtualFencePoint {
  x: number;
  z: number;
}

export interface VirtualFence {
  id: string;
  p1: VirtualFencePoint;
  p2: VirtualFencePoint;
  color?: string;
  name?: string;
}

export interface TacticalMap3DProps {
  targets: DetectedTarget[];
  cameras?: CameraItem[];
  activeCameraId?: string;
  isConnected?: boolean;
  videoSource?: string;
  onSelectTarget?: (trackId: string) => void;
  selectedTargetId?: string | null;
  onSelectCamera?: (cameraId: string) => void;
  className?: string;
}

interface TrackHistoryPoint {
  x: number;
  z: number;
  time: number;
}

interface TargetKinematicState {
  lastPos: THREE.Vector3;
  velocity: THREE.Vector3;
  lastTime: number;
  heading: number;
  targetData: DetectedTarget;
}

// Fallback-safe rounded rectangle drawing
function drawRoundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number
) {
  if (typeof ctx.roundRect === 'function') {
    ctx.roundRect(x, y, w, h, r);
  } else {
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
  }
}

export interface CameraPresetConfig {
  origin: THREE.Vector3;
  target: THREE.Vector3;
  pTL: THREE.Vector3;
  pTR: THREE.Vector3;
  pBR: THREE.Vector3;
  pBL: THREE.Vector3;
}

export const CAMERA_PRESETS: CameraPresetConfig[] = [
  {
    origin: new THREE.Vector3(0, 10.5, -28),
    target: new THREE.Vector3(0, 0, 4),
    pTL: new THREE.Vector3(-14.4, 0.02, -25.28),
    pTR: new THREE.Vector3(14.4, 0.02, -25.28),
    pBR: new THREE.Vector3(34.0, 0.02, 10.0),
    pBL: new THREE.Vector3(-34.0, 0.02, 10.0),
  },
  {
    origin: new THREE.Vector3(26, 10.5, -8),
    target: new THREE.Vector3(2, 0, 2),
    pTL: new THREE.Vector3(22.0, 0.02, -18.0),
    pTR: new THREE.Vector3(30.0, 0.02, 2.0),
    pBR: new THREE.Vector3(4.0, 0.02, 20.0),
    pBL: new THREE.Vector3(-4.0, 0.02, 0.0),
  },
  {
    origin: new THREE.Vector3(-26, 10.5, -8),
    target: new THREE.Vector3(-2, 0, 2),
    pTL: new THREE.Vector3(-30.0, 0.02, 2.0),
    pTR: new THREE.Vector3(-22.0, 0.02, -18.0),
    pBR: new THREE.Vector3(4.0, 0.02, 0.0),
    pBL: new THREE.Vector3(-4.0, 0.02, 20.0),
  },
  {
    origin: new THREE.Vector3(0, 10.5, 24),
    target: new THREE.Vector3(0, 0, -4),
    pTL: new THREE.Vector3(18.0, 0.02, 22.0),
    pTR: new THREE.Vector3(-18.0, 0.02, 22.0),
    pBR: new THREE.Vector3(-30.0, 0.02, -8.0),
    pBL: new THREE.Vector3(30.0, 0.02, -8.0),
  },
];

export function getCameraFootprint(camId: string, camerasList?: CameraItem[]): CameraPresetConfig {
  const list = camerasList && camerasList.length > 0 ? camerasList : [
    { id: 'CAM-01', name: 'Sector 1 - Perimeter 4K', url: '' },
    { id: 'CAM-02', name: 'Sector 2 - Checkpoint Gate', url: '' },
    { id: 'CAM-03', name: 'Sector 3 - Night Thermal', url: '' },
    { id: 'CAM-04', name: 'Sector 4 - Tactical HD', url: '' },
  ];
  let idx = list.findIndex((c) => c.id.trim().toUpperCase() === camId.trim().toUpperCase());
  if (idx < 0) {
    const m = camId.match(/\d+/);
    if (m) idx = Math.max(0, parseInt(m[0], 10) - 1);
    else idx = 0;
  }
  if (idx < CAMERA_PRESETS.length) {
    return CAMERA_PRESETS[idx];
  }
  const angle = (idx * (2 * Math.PI)) / Math.max(4, list.length);
  const radius = 26.0;
  return {
    origin: new THREE.Vector3(Math.cos(angle) * radius, 10.5, Math.sin(angle) * radius),
    target: new THREE.Vector3(0, 0, 0),
    pTL: new THREE.Vector3(Math.cos(angle - 0.3) * (radius - 4), 0.02, Math.sin(angle - 0.3) * (radius - 4)),
    pTR: new THREE.Vector3(Math.cos(angle + 0.3) * (radius - 4), 0.02, Math.sin(angle + 0.3) * (radius - 4)),
    pBR: new THREE.Vector3(Math.cos(angle + 0.6) * 12, 0.02, Math.sin(angle + 0.6) * 12),
    pBL: new THREE.Vector3(Math.cos(angle - 0.6) * 12, 0.02, Math.sin(angle - 0.6) * 12),
  };
}

// High-resolution Canvas Billboard Sprite for Camera Tower Names & Status
function createCameraLabelSprite(
  camId: string,
  camName: string,
  isActive: boolean,
  colorHex: number
): THREE.Sprite {
  const canvas = document.createElement('canvas');
  canvas.width = 512;
  canvas.height = 140;
  const ctx = canvas.getContext('2d');
  if (!ctx) return new THREE.Sprite();

  const hexStr = '#' + colorHex.toString(16).padStart(6, '0');

  // Clear background
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const padX = 14;
  const padY = 10;
  const cardW = canvas.width - padX * 2;
  const cardH = 96;
  const radius = 22;

  // Background gradient: Glass surveillance card
  const grad = ctx.createLinearGradient(padX, padY, padX, padY + cardH);
  if (isActive) {
    grad.addColorStop(0, 'rgba(15, 23, 42, 0.96)');
    grad.addColorStop(1, 'rgba(2, 6, 23, 0.96)');
  } else {
    grad.addColorStop(0, 'rgba(17, 24, 39, 0.88)');
    grad.addColorStop(1, 'rgba(3, 7, 18, 0.90)');
  }

  // Draw rounded card
  ctx.beginPath();
  drawRoundRect(ctx, padX, padY, cardW, cardH, radius);
  ctx.fillStyle = grad;
  ctx.fill();

  // Subtle glossy specular top highlight
  ctx.beginPath();
  drawRoundRect(ctx, padX + 2, padY + 2, cardW - 4, 18, radius);
  ctx.fillStyle = 'rgba(255, 255, 255, 0.08)';
  ctx.fill();

  // Tactical Border
  ctx.beginPath();
  drawRoundRect(ctx, padX, padY, cardW, cardH, radius);
  ctx.lineWidth = isActive ? 3.5 : 2.0;
  ctx.strokeStyle = isActive ? '#38bdf8' : (hexStr + 'cc');
  ctx.stroke();

  // Indicator Dot
  const dotX = padX + 32;
  const dotY = padY + 32;
  ctx.beginPath();
  ctx.arc(dotX, dotY, 9, 0, Math.PI * 2);
  ctx.fillStyle = isActive ? '#38bdf8' : hexStr;
  if (isActive) {
    ctx.shadowColor = '#38bdf8';
    ctx.shadowBlur = 14;
  }
  ctx.fill();
  ctx.shadowBlur = 0;

  // Inner white pupil for dot
  ctx.beginPath();
  ctx.arc(dotX, dotY, 3.5, 0, Math.PI * 2);
  ctx.fillStyle = '#ffffff';
  ctx.fill();

  // Camera ID (Top Row)
  ctx.font = 'bold 30px "JetBrains Mono", Consolas, monospace';
  ctx.fillStyle = '#ffffff';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText(camId, dotX + 22, dotY - 1);

  // Status badge on top right of card
  if (isActive) {
    ctx.font = 'bold 17px "JetBrains Mono", monospace, sans-serif';
    ctx.fillStyle = '#38bdf8';
    ctx.textAlign = 'right';
    ctx.fillText('LIVE STREAM', padX + cardW - 24, dotY - 1);
  } else {
    ctx.font = 'bold 15px "JetBrains Mono", monospace, sans-serif';
    ctx.fillStyle = '#64748b';
    ctx.textAlign = 'right';
    ctx.fillText('ONLINE', padX + cardW - 24, dotY - 1);
  }

  // Camera Name (Bottom Row)
  ctx.textAlign = 'left';
  ctx.font = '22px Inter, system-ui, -apple-system, sans-serif';
  ctx.fillStyle = isActive ? '#e2e8f0' : '#94a3b8';
  let displayName = camName || camId;
  displayName = displayName.replace(/\.[a-zA-Z0-9]{2,4}$/, '');
  if (displayName.length > 28) {
    displayName = displayName.substring(0, 26) + '...';
  }
  ctx.fillText(displayName, dotX - 8, padY + 68);

  // Pointer needle / downward triangle
  const tipX = canvas.width / 2;
  const tipY = padY + cardH + 18;
  ctx.beginPath();
  ctx.moveTo(tipX - 14, padY + cardH);
  ctx.lineTo(tipX, tipY);
  ctx.lineTo(tipX + 14, padY + cardH);
  ctx.closePath();
  ctx.fillStyle = isActive ? '#38bdf8' : (hexStr + 'ee');
  ctx.fill();

  // Texture & Sprite
  const texture = new THREE.CanvasTexture(canvas);
  texture.minFilter = THREE.LinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.needsUpdate = true;

  const spriteMat = new THREE.SpriteMaterial({
    map: texture,
    transparent: true,
    depthTest: false,
    depthWrite: false,
  });

  const sprite = new THREE.Sprite(spriteMat);
  const spriteHeight = isActive ? 2.8 : 2.4;
  const spriteWidth = spriteHeight * (canvas.width / canvas.height);
  sprite.scale.set(spriteWidth, spriteHeight, 1.0);
  sprite.center.set(0.5, 0.0); // Anchor at needle tip
  sprite.userData = { isCamera: true, cameraId: camId, cameraName: camName };

  return sprite;
}

export const TacticalMap3D: React.FC<TacticalMap3DProps> = ({
  targets,
  cameras,
  activeCameraId = 'CAM-01',
  isConnected = false,
  videoSource = '',
  onSelectTarget,
  selectedTargetId,
  onSelectCamera,
  className = '',
}) => {
  const mountRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const animFrameRef = useRef<number | null>(null);

  const onSelectCameraRef = useRef(onSelectCamera);
  onSelectCameraRef.current = onSelectCamera;
  const onSelectTargetRef = useRef(onSelectTarget);
  onSelectTargetRef.current = onSelectTarget;

  // Drawing mode & Selection states
  const [isDrawingFence, setIsDrawingFence] = useState<boolean>(false);
  const [drawStep, setDrawStep] = useState<0 | 1 | 2>(0);
  const [fencePointA, setFencePointA] = useState<VirtualFencePoint | null>(null);
  const [selectedFenceId, setSelectedFenceId] = useState<string | null>(null);
  const [isHoveringFence, setIsHoveringFence] = useState<boolean>(false);
  const [viewPreset, setViewPreset] = useState<'3d' | '2d'>('3d');
  const [showCameraLabels, setShowCameraLabels] = useState<boolean>(true);

  const [fences, setFences] = useState<VirtualFence[]>([]);

  const fencesRef = useRef<VirtualFence[]>(fences);
  fencesRef.current = fences;
  const selectedFenceIdRef = useRef<string | null>(selectedFenceId);
  selectedFenceIdRef.current = selectedFenceId;
  const isDrawingFenceRef = useRef<boolean>(isDrawingFence);
  isDrawingFenceRef.current = isDrawingFence;
  const drawStepRef = useRef<0 | 1 | 2>(drawStep);
  drawStepRef.current = drawStep;
  const fencePointARef = useRef<VirtualFencePoint | null>(fencePointA);
  fencePointARef.current = fencePointA;
  const isHoveringFenceRef = useRef<boolean>(isHoveringFence);
  isHoveringFenceRef.current = isHoveringFence;

  const draggingFence = useRef<{
    fenceId: string;
    dragType: 'all' | 'p1' | 'p2';
    initialGroundPoint: THREE.Vector3;
    initialP1: VirtualFencePoint;
    initialP2: VirtualFencePoint;
  } | null>(null);

  // Telemetry & Alerts
  const [hoveredTrack, setHoveredTrack] = useState<{
    id: string;
    type: string;
    threat: number;
    speed: number;
    distanceToFence: number;
    ttf: number | null;
    screenX: number;
    screenY: number;
  } | null>(null);

  const [hoveredCamera, setHoveredCamera] = useState<{
    id: string;
    name: string;
    screenX: number;
    screenY: number;
  } | null>(null);

  const [activeBreachAlert, setActiveBreachAlert] = useState<{
    trackId: string;
    distance: number;
    ttf: number;
  } | null>(null);

  // Kinematics & 3D Objects Maps
  const kinematicStates = useRef<Map<string, TargetKinematicState>>(new Map());
  const trackHistories = useRef<Map<string, TrackHistoryPoint[]>>(new Map());
  const entityMeshes = useRef<Map<string, THREE.Group>>(new Map());
  const trailLines = useRef<Map<string, THREE.Line>>(new Map());
  const fenceObjects = useRef<Map<string, THREE.Group>>(new Map());
  const previewFenceGroup = useRef<THREE.Group>(new THREE.Group());
  const cameraRigGroup = useRef<THREE.Group>(new THREE.Group());
  const groundPlaneRef = useRef<THREE.Mesh | null>(null);
  const groundMathPlane = useRef(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0));
  const intersectPointRef = useRef(new THREE.Vector3());
  const raycaster = useRef(new THREE.Raycaster());
  const mouseVec = useRef(new THREE.Vector2());

  // 2D Camera Bounding Box to 3D World Ground Coordinates Homography
  const project2DTo3D = useCallback((
    targetOrBbox?: number[] | DetectedTarget,
    explicitCamId?: string
  ): { x: number; z: number } => {
    let bbox: number[] | undefined;
    let normalizedBbox: number[] | undefined;
    let frameSize: number[] | undefined;
    let camId = explicitCamId || activeCameraId || 'CAM-01';

    if (targetOrBbox && typeof targetOrBbox === 'object' && !Array.isArray(targetOrBbox)) {
      const tgt = targetOrBbox as DetectedTarget;
      bbox = tgt.bbox;
      normalizedBbox = tgt.normalized_bbox;
      frameSize = tgt.frame_size;
      if (tgt.camera_id) camId = tgt.camera_id;
    } else if (Array.isArray(targetOrBbox)) {
      bbox = targetOrBbox;
    }

    const footprint = getCameraFootprint(camId, cameras);

    let u_norm = 0.5;
    let v_norm = 0.5;

    if (normalizedBbox && normalizedBbox.length >= 4) {
      const [nx1, ny1, nx2, ny2] = normalizedBbox;
      u_norm = (nx1 + nx2) / 2.0;
      v_norm = ny2;
    } else if (frameSize && frameSize.length >= 2 && bbox && bbox.length >= 4) {
      const [fw, fh] = frameSize;
      const [x1, y1, x2, y2] = bbox;
      u_norm = ((x1 + x2) / 2.0) / Math.max(1, fw);
      v_norm = y2 / Math.max(1, fh);
    } else if (bbox && bbox.length >= 4) {
      let [x1, y1, x2, y2] = bbox;
      if (x2 <= 1.0 && y2 <= 1.0) {
        u_norm = (x1 + x2) / 2.0;
        v_norm = y2;
      } else {
        const estW = x2 > 1280 ? 1920 : (x2 > 960 ? 1280 : (x2 > 640 ? 960 : 640));
        const estH = Math.round(estW * (9 / 16));
        u_norm = ((x1 + x2) / 2.0) / estW;
        v_norm = y2 / estH;
      }
    }

    // Clamp normalized coordinates inside camera coverage footprint
    const u = Math.max(0.04, Math.min(0.96, u_norm));
    const v = Math.max(0.04, Math.min(0.98, v_norm));

    // Bilinear ground plane interpolation across camera footprint:
    // v = 0 is far horizon (top edge: pTL to pTR)
    // v = 1 is near ground (bottom edge: pBL to pBR)
    const topX = footprint.pTL.x + u * (footprint.pTR.x - footprint.pTL.x);
    const topZ = footprint.pTL.z + u * (footprint.pTR.z - footprint.pTL.z);

    const botX = footprint.pBL.x + u * (footprint.pBR.x - footprint.pBL.x);
    const botZ = footprint.pBL.z + u * (footprint.pBR.z - footprint.pBL.z);

    const x = topX + v * (botX - topX);
    const z = topZ + v * (botZ - topZ);

    return { x, z };
  }, [activeCameraId, cameras]);

  // Distance from point to line segment
  const computeDistanceToSegment = (
    x0: number,
    z0: number,
    x1: number,
    z1: number,
    x2: number,
    z2: number
  ): number => {
    const dx = x2 - x1;
    const dz = z2 - z1;
    const lenSq = dx * dx + dz * dz;
    if (lenSq === 0) return Math.hypot(x0 - x1, z0 - z1);

    let t = ((x0 - x1) * dx + (z0 - z1) * dz) / lenSq;
    t = Math.max(0, Math.min(1, t));

    const projX = x1 + t * dx;
    const projZ = z1 + t * dz;
    return Math.hypot(x0 - projX, z0 - projZ);
  };

  // Ground Raycasting Helper
  const getGroundPoint = useCallback((e: MouseEvent | PointerEvent | React.PointerEvent): THREE.Vector3 | null => {
    if (!mountRef.current || !cameraRef.current) return null;
    const rect = mountRef.current.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;

    const x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    const y = -(((e.clientY - rect.top) / rect.height) * 2 - 1);
    mouseVec.current.set(x, y);

    raycaster.current.setFromCamera(mouseVec.current, cameraRef.current);
    const hit = raycaster.current.ray.intersectPlane(groundMathPlane.current, intersectPointRef.current);
    return hit ? intersectPointRef.current.clone() : null;
  }, []);

  // Keyboard shortcut: Delete or Backspace to delete selected fence
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.key === 'Delete' || e.key === 'Backspace') && selectedFenceIdRef.current) {
        setFences((prev) => prev.filter((f) => f.id !== selectedFenceIdRef.current));
        setSelectedFenceId(null);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Setup Three.js Scene, Controls & Lightweight Environment
  useEffect(() => {
    if (!mountRef.current) return;
    const container = mountRef.current;
    const width = container.clientWidth || 800;
    const height = container.clientHeight || 600;

    // 1. Scene
    const scene = new THREE.Scene();
    scene.background = null;
    sceneRef.current = scene;

    // 2. Camera
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 500);
    camera.position.set(0, 28, 30);
    camera.lookAt(0, 0, -4);
    cameraRef.current = camera;

    // 3. Optimized Transparent WebGL Renderer
    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      powerPreference: 'default',
    });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.2));
    renderer.setClearColor(0x000000, 0);
    container.innerHTML = '';
    container.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    // 4. OrbitControls
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.screenSpacePanning = true;
    controls.maxPolarAngle = Math.PI / 2 - 0.05;
    controls.minDistance = 6;
    controls.maxDistance = 140;
    controlsRef.current = controls;

    // 5. Lighting (Neutral crisp lighting)
    const ambientLight = new THREE.AmbientLight(0xffffff, 1.8);
    scene.add(ambientLight);

    const dirLight = new THREE.DirectionalLight(0xffffff, 1.8);
    dirLight.position.set(20, 45, 20);
    scene.add(dirLight);

    // 6. Ground Tactical Grid (Neutral floating grid)
    const groundGeo = new THREE.PlaneGeometry(140, 140, 1, 1);
    const groundMat = new THREE.MeshBasicMaterial({
      color: 0x0a0a0a,
      transparent: true,
      opacity: 0.55,
    });
    const groundMesh = new THREE.Mesh(groundGeo, groundMat);
    groundMesh.rotation.x = -Math.PI / 2;
    groundMesh.position.y = -0.01;
    scene.add(groundMesh);
    groundPlaneRef.current = groundMesh;

    const gridHelper = new THREE.GridHelper(140, 70, 0x525252, 0x262626);
    gridHelper.position.y = 0.01;
    scene.add(gridHelper);

    scene.add(cameraRigGroup.current);
    scene.add(previewFenceGroup.current);

    // 8. Super-Smooth Kinematics Render Loop with GPU Pacing
    let clock = new THREE.Clock();
    let lastRenderTime = 0;
    const minFrameInterval = 1000 / 60; // 60 FPS provides instant, responsive motion in sync with video stream

    const animate = (time: number) => {
      animFrameRef.current = requestAnimationFrame(animate);

      if (time - lastRenderTime < minFrameInterval) {
        return;
      }
      lastRenderTime = time;

      const dt = Math.min(clock.getDelta(), 0.05);

      // Smoothly track true detected positions in real-time
      kinematicStates.current.forEach((st, trackId) => {
        const mesh = entityMeshes.current.get(trackId);
        if (mesh) {
          const targetX = st.lastPos.x;
          const targetZ = st.lastPos.z;

          // Responsive exponential position lerp towards true detected ground position
          const lerpFactor = Math.min(1.0, dt * 20.0);
          mesh.position.x += (targetX - mesh.position.x) * lerpFactor;
          mesh.position.z += (targetZ - mesh.position.z) * lerpFactor;

          // Smooth heading orientation
          const currentSpeed = Math.hypot(st.velocity.x, st.velocity.z);
          if (currentSpeed > 0.15) {
            const targetAngle = Math.atan2(st.velocity.x, st.velocity.z);
            let diff = targetAngle - mesh.rotation.y;
            while (diff < -Math.PI) diff += Math.PI * 2;
            while (diff > Math.PI) diff -= Math.PI * 2;
            mesh.rotation.y += diff * Math.min(1.0, dt * 12.0);
          }
        }
      });

      controls.update();
      renderer.render(scene, camera);
    };
    animFrameRef.current = requestAnimationFrame(animate);

    const handleResize = () => {
      if (!container || !rendererRef.current || !cameraRef.current) return;
      const w = container.clientWidth;
      const h = container.clientHeight;
      if (w <= 0 || h <= 0) return;
      cameraRef.current.aspect = w / h;
      cameraRef.current.updateProjectionMatrix();
      rendererRef.current.setSize(w, h);
    };
    window.addEventListener('resize', handleResize);

    const resizeObserver = new ResizeObserver(() => {
      handleResize();
    });
    resizeObserver.observe(container);

    // Mouse Move Listener
    const onPointerMove = (e: MouseEvent) => {
      const gPt = getGroundPoint(e);

      // A. Preview drawing fence segment
      if (isDrawingFenceRef.current && drawStepRef.current === 1 && fencePointARef.current && gPt) {
        const p1 = new THREE.Vector3(fencePointARef.current.x, 0, fencePointARef.current.z);
        const p2 = gPt;
        const dist = p1.distanceTo(p2);

        previewFenceGroup.current.clear();
        if (dist > 0.5) {
          const dir = new THREE.Vector3().subVectors(p2, p1).normalize();
          const midPoint = new THREE.Vector3().addVectors(p1, p2).multiplyScalar(0.5);

          const laserGeo = new THREE.PlaneGeometry(dist, 2.8);
          const laserMat = new THREE.MeshBasicMaterial({
            color: 0x38bdf8,
            transparent: true,
            opacity: 0.65,
            side: THREE.DoubleSide,
            depthWrite: false,
          });
          const laserMesh = new THREE.Mesh(laserGeo, laserMat);
          laserMesh.position.set(midPoint.x, 1.4, midPoint.z);
          laserMesh.lookAt(new THREE.Vector3(midPoint.x - dir.z, 1.4, midPoint.z + dir.x));
          previewFenceGroup.current.add(laserMesh);
        }
        return;
      }

      // B. Dragging existing fence
      if (draggingFence.current && gPt) {
        const { fenceId, dragType, initialGroundPoint, initialP1, initialP2 } = draggingFence.current;
        const deltaX = gPt.x - initialGroundPoint.x;
        const deltaZ = gPt.z - initialGroundPoint.z;

        setFences((prev) =>
          prev.map((f) => {
            if (f.id !== fenceId) return f;
            if (dragType === 'all') {
              return {
                ...f,
                p1: { x: initialP1.x + deltaX, z: initialP1.z + deltaZ },
                p2: { x: initialP2.x + deltaX, z: initialP2.z + deltaZ },
              };
            } else if (dragType === 'p1') {
              return {
                ...f,
                p1: { x: initialP1.x + deltaX, z: initialP1.z + deltaZ },
              };
            } else if (dragType === 'p2') {
              return {
                ...f,
                p2: { x: initialP2.x + deltaX, z: initialP2.z + deltaZ },
              };
            }
            return f;
          })
        );
        return;
      }

      // C. Hovering over Camera Rigs or 3D Tracked Entities
      if (mountRef.current && cameraRef.current && !isDrawingFenceRef.current && !draggingFence.current) {
        const rect = mountRef.current.getBoundingClientRect();
        const mouseNorm = new THREE.Vector2(
          ((e.clientX - rect.left) / rect.width) * 2 - 1,
          -(((e.clientY - rect.top) / rect.height) * 2 - 1)
        );
        raycaster.current.setFromCamera(mouseNorm, cameraRef.current);

        // Check Camera Rigs Hover
        const camHits = raycaster.current.intersectObjects(cameraRigGroup.current.children, true);
        if (camHits.length > 0) {
          let hitCam: THREE.Object3D | null = camHits[0].object;
          while (hitCam && !hitCam.userData?.isCamera && hitCam.parent) {
            hitCam = hitCam.parent;
          }
          if (hitCam && hitCam.userData?.cameraId) {
            setHoveredCamera({
              id: hitCam.userData.cameraId,
              name: hitCam.userData.cameraName || hitCam.userData.cameraId,
              screenX: e.clientX - rect.left,
              screenY: e.clientY - rect.top,
            });
            setHoveredTrack(null);
            return;
          }
        }
        setHoveredCamera(null);

        // Check Tracked Entity Hover
        const meshesArray = Array.from(entityMeshes.current.values());
        const entityHits = raycaster.current.intersectObjects(meshesArray, true);

        if (entityHits.length > 0) {
          let parentGrp: THREE.Object3D | null = entityHits[0].object;
          while (parentGrp && !parentGrp.userData?.trackId && parentGrp.parent) {
            parentGrp = parentGrp.parent;
          }

          if (parentGrp && parentGrp.userData?.targetData && mountRef.current) {
            const data: DetectedTarget = parentGrp.userData.targetData;
            const pos = project2DTo3D(data);
            let minD = Infinity;
            fencesRef.current.forEach((f) => {
              const d = computeDistanceToSegment(pos.x, pos.z, f.p1.x, f.p1.z, f.p2.x, f.p2.z);
              if (d < minD) minD = d;
            });

            setHoveredTrack({
              id: data.track_id,
              type: data.object_type,
              threat: data.threat_score || 0,
              speed: 2.8,
              distanceToFence: minD,
              ttf: minD < 40 ? minD / 2.8 : null,
              screenX: e.clientX - rect.left,
              screenY: e.clientY - rect.top,
            });
            return;
          }
        }
        setHoveredTrack(null);
      }
    };

    const onPointerDown = (e: MouseEvent) => {
      if (e.button !== 0) return;
      const gPt = getGroundPoint(e);
      if (!gPt) return;

      if (isDrawingFenceRef.current) {
        e.preventDefault();
        e.stopPropagation();

        if (drawStepRef.current === 0) {
          setFencePointA({ x: gPt.x, z: gPt.z });
          setDrawStep(1);
        } else if (drawStepRef.current === 1 && fencePointARef.current) {
          const pA = fencePointARef.current;
          const pB = { x: gPt.x, z: gPt.z };
          const dist = Math.hypot(pB.x - pA.x, pB.z - pA.z);

          if (dist > 1.0) {
            const newFence: VirtualFence = {
              id: `fence-${Date.now()}`,
              p1: pA,
              p2: pB,
              name: `Perimeter Barrier #${fencesRef.current.length + 1}`,
            };
            setFences((prev) => [...prev, newFence]);
            setSelectedFenceId(newFence.id);
          }

          previewFenceGroup.current.clear();
          setIsDrawingFence(false);
          setDrawStep(0);
          setFencePointA(null);
        }
        return;
      }

      if (mountRef.current && cameraRef.current) {
        const rect = mountRef.current.getBoundingClientRect();
        const mouseNorm = new THREE.Vector2(
          ((e.clientX - rect.left) / rect.width) * 2 - 1,
          -(((e.clientY - rect.top) / rect.height) * 2 - 1)
        );
        raycaster.current.setFromCamera(mouseNorm, cameraRef.current);

        // 1. Check if clicked on a Camera Rig
        const camHits = raycaster.current.intersectObjects(cameraRigGroup.current.children, true);
        if (camHits.length > 0) {
          let hitCam: THREE.Object3D | null = camHits[0].object;
          while (hitCam && !hitCam.userData?.isCamera && hitCam.parent) {
            hitCam = hitCam.parent;
          }
          if (hitCam && hitCam.userData?.cameraId) {
            e.preventDefault();
            e.stopPropagation();
            onSelectCameraRef.current?.(hitCam.userData.cameraId);
            return;
          }
        }

        // 2. Check if clicked on a Tracked Entity
        const meshesArray = Array.from(entityMeshes.current.values());
        const entityHits = raycaster.current.intersectObjects(meshesArray, true);
        if (entityHits.length > 0) {
          let parentGrp: THREE.Object3D | null = entityHits[0].object;
          while (parentGrp && !parentGrp.userData?.trackId && parentGrp.parent) {
            parentGrp = parentGrp.parent;
          }
          if (parentGrp && parentGrp.userData?.trackId) {
            e.preventDefault();
            e.stopPropagation();
            onSelectTargetRef.current?.(parentGrp.userData.trackId);
            return;
          }
        }

        // 3. Check if clicked on a Virtual Fence
        const fenceMeshGroups = Array.from(fenceObjects.current.values());
        const hits = raycaster.current.intersectObjects(fenceMeshGroups, true);

        if (hits.length > 0) {
          let hitBox: THREE.Object3D | null = hits[0].object;
          while (hitBox && !hitBox.userData?.fenceId && hitBox.parent) {
            hitBox = hitBox.parent;
          }

          if (hitBox && hitBox.userData?.fenceId) {
            const fId = hitBox.userData.fenceId;
            const hType = hits[0].object.userData?.handleType || 'all';
            const matchedFence = fencesRef.current.find((f) => f.id === fId);

            if (matchedFence) {
              e.preventDefault();
              e.stopPropagation();
              if (controlsRef.current) controlsRef.current.enabled = false;
              setSelectedFenceId(fId);

              draggingFence.current = {
                fenceId: fId,
                dragType: hType,
                initialGroundPoint: gPt.clone(),
                initialP1: { ...matchedFence.p1 },
                initialP2: { ...matchedFence.p2 },
              };
              return;
            }
          }
        } else {
          setSelectedFenceId(null);
        }
      }
    };

    const onPointerUp = () => {
      if (draggingFence.current) {
        draggingFence.current = null;
        if (controlsRef.current) controlsRef.current.enabled = true;
      }
    };

    container.addEventListener('pointermove', onPointerMove);
    container.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('pointerup', onPointerUp);

    return () => {
      window.removeEventListener('resize', handleResize);
      resizeObserver.disconnect();
      container.removeEventListener('pointermove', onPointerMove);
      container.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointerup', onPointerUp);
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
      renderer.dispose();
    };
  }, [getGroundPoint]);

  // Dynamically Render All Registered Cameras & Inferred Coverage Footprints on the Unified 3D Map
  useEffect(() => {
    if (!sceneRef.current) return;
    cameraRigGroup.current.traverse((child) => {
      if (child instanceof THREE.Sprite) {
        child.material.map?.dispose();
        child.material.dispose();
      } else if (child instanceof THREE.Mesh) {
        child.geometry?.dispose();
        if (Array.isArray(child.material)) {
          child.material.forEach((m) => m.dispose());
        } else {
          child.material?.dispose();
        }
      }
    });
    cameraRigGroup.current.clear();

    const cameraList = cameras && cameras.length > 0 ? cameras : [
      { id: 'CAM-01', name: 'Sector 1 - Perimeter 4K', url: '' },
      { id: 'CAM-02', name: 'Sector 2 - Checkpoint Gate', url: '' },
      { id: 'CAM-03', name: 'Sector 3 - Night Thermal', url: '' },
      { id: 'CAM-04', name: 'Sector 4 - Tactical HD', url: '' },
    ];

    // Tactical Non-Neon Color Palette (Muted, Surveillance-Grade)
    const PALETTE = [
      { color: 0x3b82f6, poleColor: 0x1e3a8a, label: '#3b82f6' }, // Muted Steel Blue
      { color: 0x059669, poleColor: 0x064e3b, label: '#059669' }, // Muted Forest Emerald
      { color: 0xb45309, poleColor: 0x78350f, label: '#b45309' }, // Muted Amber Bronze
      { color: 0x6d28d9, poleColor: 0x4c1d95, label: '#6d28d9' }, // Muted Slate Iris
      { color: 0x0f766e, poleColor: 0x134e4a, label: '#0f766e' }, // Muted Deep Teal
      { color: 0x991b1b, poleColor: 0x450a0a, label: '#991b1b' }, // Muted Crimson Earth
    ];

    cameraList.forEach((cam, idx) => {
      const isCurrentActive = cam.id === activeCameraId;
      const theme = PALETTE[idx % PALETTE.length];
      const preset = getCameraFootprint(cam.id, cameraList);

      const camOrigin = preset.origin;
      const frustumTarget = preset.target;
      const pTL = preset.pTL;
      const pTR = preset.pTR;
      const pBR = preset.pBR;
      const pBL = preset.pBL;

      // 1. Sleek Surveillance Camera Pole & Head
      const poleGeo = new THREE.CylinderGeometry(0.2, 0.3, 10.5, 12);
      const poleMat = new THREE.MeshStandardMaterial({
        color: isCurrentActive ? theme.poleColor : 0x334155,
        metalness: 0.8,
        roughness: 0.2,
      });
      const pole = new THREE.Mesh(poleGeo, poleMat);
      pole.position.set(camOrigin.x, 5.25, camOrigin.z);
      pole.userData = { isCamera: true, cameraId: cam.id, cameraName: cam.name };
      cameraRigGroup.current.add(pole);

      const mountArmGeo = new THREE.BoxGeometry(0.3, 0.3, 1.2);
      const mountArmMat = new THREE.MeshStandardMaterial({ color: isCurrentActive ? theme.poleColor : 0x1e293b });
      const mountArm = new THREE.Mesh(mountArmGeo, mountArmMat);
      mountArm.position.set(camOrigin.x, 10.2, camOrigin.z + 0.5);
      mountArm.userData = { isCamera: true, cameraId: cam.id, cameraName: cam.name };
      cameraRigGroup.current.add(mountArm);

      const camHeadGeo = new THREE.BoxGeometry(1.0, 0.7, 1.6);
      const camHeadMat = new THREE.MeshStandardMaterial({
        color: theme.color,
        metalness: isCurrentActive ? 0.9 : 0.6,
        roughness: 0.2,
      });
      const camHead = new THREE.Mesh(camHeadGeo, camHeadMat);
      camHead.position.copy(camOrigin);
      camHead.lookAt(frustumTarget);
      camHead.userData = { isCamera: true, cameraId: cam.id, cameraName: cam.name };
      cameraRigGroup.current.add(camHead);

      const lensGeo = new THREE.CylinderGeometry(0.26, 0.26, 0.3, 16);
      const lensMat = new THREE.MeshBasicMaterial({ color: isCurrentActive ? 0xffffff : theme.color });
      const lens = new THREE.Mesh(lensGeo, lensMat);
      lens.rotation.x = Math.PI / 2;
      lens.position.set(0, 0, 0.85);
      lens.userData = { isCamera: true, cameraId: cam.id, cameraName: cam.name };
      camHead.add(lens);

      // Invisible hit cylinder for easy raycasting/clicking from any perspective
      const hitCylinderGeo = new THREE.CylinderGeometry(1.8, 1.8, 14, 8);
      const hitMat = new THREE.MeshBasicMaterial({ visible: false });
      const camHitBox = new THREE.Mesh(hitCylinderGeo, hitMat);
      camHitBox.position.set(camOrigin.x, 6, camOrigin.z);
      camHitBox.userData = { isCamera: true, cameraId: cam.id, cameraName: cam.name };
      cameraRigGroup.current.add(camHitBox);

      // 2. Camera View Frustum Cone & Shaded Ground Footprint
      const fovLoopGeo = new THREE.BufferGeometry().setFromPoints([pTL, pTR, pBR, pBL, pTL]);
      const fovLoopMat = new THREE.LineBasicMaterial({
        color: theme.color,
        transparent: true,
        opacity: isCurrentActive ? 0.85 : 0.35,
      });
      const fovLoop = new THREE.Line(fovLoopGeo, fovLoopMat);
      cameraRigGroup.current.add(fovLoop);

      // Shaded Coverage Quad
      const fovQuadGeo = new THREE.BufferGeometry();
      const vertices = new Float32Array([
        pTL.x, pTL.y, pTL.z,
        pTR.x, pTR.y, pTR.z,
        pBR.x, pBR.y, pBR.z,

        pTL.x, pTL.y, pTL.z,
        pBR.x, pBR.y, pBR.z,
        pBL.x, pBL.y, pBL.z,
      ]);
      fovQuadGeo.setAttribute('position', new THREE.BufferAttribute(vertices, 3));
      fovQuadGeo.computeVertexNormals();
      const fovQuadMat = new THREE.MeshBasicMaterial({
        color: theme.color,
        transparent: true,
        opacity: isCurrentActive ? 0.12 : 0.035,
        side: THREE.DoubleSide,
        depthWrite: false,
      });
      const fovQuad = new THREE.Mesh(fovQuadGeo, fovQuadMat);
      cameraRigGroup.current.add(fovQuad);

      // Optical Sight Frustum Rays from Camera Lens to Ground Border Corners
      const rayPoints = [
        camOrigin, pTL,
        camOrigin, pTR,
        camOrigin, pBR,
        camOrigin, pBL,
      ];
      const rayGeo = new THREE.BufferGeometry().setFromPoints(rayPoints);
      const rayMat = new THREE.LineBasicMaterial({
        color: theme.color,
        transparent: true,
        opacity: isCurrentActive ? 0.45 : 0.15,
      });
      const frustumRays = new THREE.LineSegments(rayGeo, rayMat);
      cameraRigGroup.current.add(frustumRays);

      // Tactical Status Pin at top of camera
      const pinGeo = new THREE.CylinderGeometry(0.06, 0.06, 1.2, 8);
      const pinMat = new THREE.MeshBasicMaterial({ color: theme.color });
      const pinMesh = new THREE.Mesh(pinGeo, pinMat);
      pinMesh.position.set(camOrigin.x, 11.2, camOrigin.z);
      cameraRigGroup.current.add(pinMesh);

      const dotGeo = new THREE.SphereGeometry(isCurrentActive ? 0.28 : 0.18, 12, 12);
      const dotMat = new THREE.MeshBasicMaterial({
        color: isCurrentActive ? 0xffffff : theme.color,
      });
      const dotMesh = new THREE.Mesh(dotGeo, dotMat);
      dotMesh.position.set(camOrigin.x, 11.8, camOrigin.z);
      cameraRigGroup.current.add(dotMesh);

      // 3. Crisp 3D Camera Name & Live Status Billboard Label
      if (showCameraLabels) {
        const labelSprite = createCameraLabelSprite(cam.id, cam.name, isCurrentActive, theme.color);
        labelSprite.position.set(camOrigin.x, 12.1, camOrigin.z);
        cameraRigGroup.current.add(labelSprite);
      }
    });
  }, [cameras, activeCameraId, showCameraLabels]);

  // Render & Update Virtual Fences in 3D Scene
  useEffect(() => {
    if (!sceneRef.current) return;
    const scene = sceneRef.current;

    fenceObjects.current.forEach((grp) => {
      scene.remove(grp);
    });
    fenceObjects.current.clear();

    fences.forEach((fence) => {
      const isSelected = selectedFenceId === fence.id;
      const fenceGrp = new THREE.Group();
      fenceGrp.userData = { fenceId: fence.id, isFenceGroup: true };

      const p1 = new THREE.Vector3(fence.p1.x, 0, fence.p1.z);
      const p2 = new THREE.Vector3(fence.p2.x, 0, fence.p2.z);
      const dist = p1.distanceTo(p2);
      if (dist < 0.5) return;

      const dir = new THREE.Vector3().subVectors(p2, p1).normalize();
      const postSpacing = 4.0;
      const numPosts = Math.max(2, Math.floor(dist / postSpacing) + 1);
      const fenceColor = isSelected ? 0x38bdf8 : 0xef4444;

      const fenceHeight = 3.2;
      const midPoint = new THREE.Vector3().addVectors(p1, p2).multiplyScalar(0.5);
      const colliderGeo = new THREE.BoxGeometry(dist, fenceHeight + 1.5, 3.5);
      const colliderMat = new THREE.MeshBasicMaterial({
        transparent: true,
        opacity: 0.0,
        depthWrite: false,
      });
      const colliderMesh = new THREE.Mesh(colliderGeo, colliderMat);
      colliderMesh.position.set(midPoint.x, fenceHeight / 2, midPoint.z);
      colliderMesh.lookAt(new THREE.Vector3(midPoint.x - dir.z, fenceHeight / 2, midPoint.z + dir.x));
      colliderMesh.userData = { isFenceHitbox: true, fenceId: fence.id, handleType: 'all' };
      fenceGrp.add(colliderMesh);

      const groundGlowGeo = new THREE.PlaneGeometry(dist, 1.4);
      const groundGlowMat = new THREE.MeshBasicMaterial({
        color: fenceColor,
        transparent: true,
        opacity: isSelected ? 0.4 : 0.2,
        side: THREE.DoubleSide,
        depthWrite: false,
      });
      const groundGlow = new THREE.Mesh(groundGlowGeo, groundGlowMat);
      groundGlow.rotation.x = -Math.PI / 2;
      groundGlow.position.set(midPoint.x, 0.02, midPoint.z);
      groundGlow.lookAt(new THREE.Vector3(midPoint.x, 1, midPoint.z));
      groundGlow.rotation.z = Math.atan2(dir.z, dir.x);
      fenceGrp.add(groundGlow);

      for (let i = 0; i < numPosts; i++) {
        const t = i / (numPosts - 1);
        const postPos = new THREE.Vector3().lerpVectors(p1, p2, t);
        const isEndPost = i === 0 || i === numPosts - 1;

        const postGeo = new THREE.CylinderGeometry(
          isEndPost ? 0.22 : 0.12,
          isEndPost ? 0.28 : 0.15,
          3.2,
          8
        );
        const postMat = new THREE.MeshStandardMaterial({
          color: isSelected ? 0x0284c7 : 0x475569,
          metalness: 0.8,
          roughness: 0.2,
        });
        const postMesh = new THREE.Mesh(postGeo, postMat);
        postMesh.position.set(postPos.x, 1.6, postPos.z);
        fenceGrp.add(postMesh);

        const beaconGeo = new THREE.SphereGeometry(isEndPost ? 0.28 : 0.18, 8, 8);
        const beaconMat = new THREE.MeshBasicMaterial({
          color: isSelected ? 0x38bdf8 : 0xff3333,
        });
        const beacon = new THREE.Mesh(beaconGeo, beaconMat);
        beacon.position.set(postPos.x, 3.3, postPos.z);
        fenceGrp.add(beacon);
      }

      const laserGeo = new THREE.PlaneGeometry(dist, 2.6);
      const laserMat = new THREE.MeshBasicMaterial({
        color: fenceColor,
        transparent: true,
        opacity: isSelected ? 0.75 : 0.45,
        side: THREE.DoubleSide,
        depthWrite: false,
      });
      const laserMesh = new THREE.Mesh(laserGeo, laserMat);
      laserMesh.position.set(midPoint.x, 1.4, midPoint.z);
      laserMesh.lookAt(new THREE.Vector3(midPoint.x - dir.z, 1.4, midPoint.z + dir.x));
      laserMesh.userData = { isFenceLaser: true, isSelected };
      fenceGrp.add(laserMesh);

      scene.add(fenceGrp);
      fenceObjects.current.set(fence.id, fenceGrp);
    });
  }, [fences, selectedFenceId]);

  // Sync Live Targets, Build Sleek Motion Tails, and Instantly Purge When Out of Frame
  useEffect(() => {
    if (!sceneRef.current) return;
    const scene = sceneRef.current;
    const now = Date.now();

    const currentTrackIds = new Set<string>();
    let closestBreach: { trackId: string; distance: number; ttf: number } | null = null;

    targets.forEach((target) => {
      currentTrackIds.add(target.track_id);
      const pos = project2DTo3D(target);
      const newPos = new THREE.Vector3(pos.x, 0, pos.z);
      const isThreat = (target.threat_score || 0) >= 50;

      // Update Kinematic velocity state
      const existingState = kinematicStates.current.get(target.track_id);
      if (existingState) {
        const dt = Math.max(0.02, (now - existingState.lastTime) / 1000);
        if (dt < 1.5) {
          const rawVx = (newPos.x - existingState.lastPos.x) / dt;
          const rawVz = (newPos.z - existingState.lastPos.z) / dt;
          const rawSpeed = Math.hypot(rawVx, rawVz);
          const maxSpeed = 16.0;
          const scale = rawSpeed > maxSpeed ? maxSpeed / rawSpeed : 1.0;

          existingState.velocity.x = existingState.velocity.x * 0.3 + rawVx * scale * 0.7;
          existingState.velocity.z = existingState.velocity.z * 0.3 + rawVz * scale * 0.7;
        }
        existingState.lastPos.copy(newPos);
        existingState.lastTime = now;
        existingState.targetData = target;
      } else {
        kinematicStates.current.set(target.track_id, {
          lastPos: newPos.clone(),
          velocity: new THREE.Vector3(0, 0, 0),
          lastTime: now,
          heading: 0,
          targetData: target,
        });
      }

      // Record sleek short motion trail (last 6 points / 1.5 seconds)
      let history = trackHistories.current.get(target.track_id) || [];
      const lastPoint = history[history.length - 1];
      if (!lastPoint || Math.hypot(pos.x - lastPoint.x, pos.z - lastPoint.z) > 0.3 || now - lastPoint.time > 100) {
        history.push({ x: pos.x, z: pos.z, time: now });
      }
      history = history.filter((p) => now - p.time < 1600).slice(-8);
      trackHistories.current.set(target.track_id, history);

      // Render sleek trailing motion tail
      if (history.length >= 2) {
        const points = history.map((p) => new THREE.Vector3(p.x, 0.08, p.z));
        let trailLine = trailLines.current.get(target.track_id);
        if (!trailLine) {
          const trailGeo = new THREE.BufferGeometry().setFromPoints(points);
          const trailMat = new THREE.LineBasicMaterial({
            color: isThreat ? 0xef4444 : 0x10b981,
            transparent: true,
            opacity: 0.7,
            linewidth: 2,
          });
          trailLine = new THREE.Line(trailGeo, trailMat);
          scene.add(trailLine);
          trailLines.current.set(target.track_id, trailLine);
        } else {
          trailLine.geometry.dispose();
          trailLine.geometry = new THREE.BufferGeometry().setFromPoints(points);
          (trailLine.material as THREE.LineBasicMaterial).color.setHex(isThreat ? 0xef4444 : 0x10b981);
        }
      }

      // Compute Fence Proximity & TTF
      let minFenceDist = Infinity;
      fences.forEach((f) => {
        const d = computeDistanceToSegment(pos.x, pos.z, f.p1.x, f.p1.z, f.p2.x, f.p2.z);
        if (d < minFenceDist) minFenceDist = d;
      });

      const st = kinematicStates.current.get(target.track_id);
      const currentSpeed = st ? Math.hypot(st.velocity.x, st.velocity.z) : 2.0;

      if (minFenceDist < 40 && currentSpeed > 0.1) {
        const approachVelocity = Math.max(currentSpeed * 0.7, 0.5);
        const ttf = minFenceDist / approachVelocity;
        if ((ttf < 10 || minFenceDist < 5.0) && isThreat) {
          if (!closestBreach || minFenceDist < closestBreach.distance) {
            closestBreach = { trackId: target.track_id, distance: minFenceDist, ttf };
          }
        }
      }

      // Build 3D Avatar (Cyber Vehicle / Humanoid)
      let entityGrp = entityMeshes.current.get(target.track_id);
      const isPerson = (target.object_type || '').toLowerCase() === 'person';
      const entityColor = isThreat ? 0xef4444 : 0x10b981;
      const isSelected = selectedTargetId === target.track_id;

      if (!entityGrp) {
        entityGrp = new THREE.Group();

        const ringGeo = new THREE.RingGeometry(isPerson ? 0.7 : 1.6, isPerson ? 1.0 : 2.2, 24);
        const ringMat = new THREE.MeshBasicMaterial({
          color: entityColor,
          side: THREE.DoubleSide,
          transparent: true,
          opacity: 0.85,
        });
        const ringMesh = new THREE.Mesh(ringGeo, ringMat);
        ringMesh.rotation.x = -Math.PI / 2;
        ringMesh.position.y = 0.04;
        entityGrp.add(ringMesh);

        if (isPerson) {
          const bodyGeo = new THREE.CapsuleGeometry(0.38, 1.2, 4, 8);
          const bodyMat = new THREE.MeshStandardMaterial({
            color: entityColor,
            emissive: entityColor,
            emissiveIntensity: 0.5,
            metalness: 0.4,
            roughness: 0.3,
          });
          const bodyMesh = new THREE.Mesh(bodyGeo, bodyMat);
          bodyMesh.position.y = 1.05;
          entityGrp.add(bodyMesh);

          const headGeo = new THREE.SphereGeometry(0.26, 8, 8);
          const headMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
          const headMesh = new THREE.Mesh(headGeo, headMat);
          headMesh.position.y = 1.95;
          entityGrp.add(headMesh);
        } else {
          const carBodyGrp = new THREE.Group();

          const chassisGeo = new THREE.BoxGeometry(2.2, 0.75, 4.2);
          const chassisMat = new THREE.MeshStandardMaterial({
            color: entityColor,
            emissive: entityColor,
            emissiveIntensity: 0.4,
            metalness: 0.8,
            roughness: 0.2,
          });
          const chassis = new THREE.Mesh(chassisGeo, chassisMat);
          chassis.position.y = 0.5;
          carBodyGrp.add(chassis);

          const cabinGeo = new THREE.BoxGeometry(1.8, 0.65, 2.2);
          const cabinMat = new THREE.MeshStandardMaterial({
            color: 0x0f172a,
            emissive: 0x0284c7,
            emissiveIntensity: 0.3,
            metalness: 0.9,
            roughness: 0.1,
          });
          const cabin = new THREE.Mesh(cabinGeo, cabinMat);
          cabin.position.set(0, 1.1, -0.2);
          carBodyGrp.add(cabin);

          const lightBeamGeo = new THREE.ConeGeometry(2.4, 8.0, 4, 1, true);
          const lightBeamMat = new THREE.MeshBasicMaterial({
            color: 0xfef08a,
            transparent: true,
            opacity: 0.35,
            side: THREE.DoubleSide,
            depthWrite: false,
          });
          const leftBeam = new THREE.Mesh(lightBeamGeo, lightBeamMat);
          leftBeam.rotation.x = Math.PI / 2;
          leftBeam.position.set(-0.8, 0.4, 4.2);
          carBodyGrp.add(leftBeam);

          const rightBeam = new THREE.Mesh(lightBeamGeo, lightBeamMat);
          rightBeam.rotation.x = Math.PI / 2;
          rightBeam.position.set(0.8, 0.4, 4.2);
          carBodyGrp.add(rightBeam);

          const tailGeo = new THREE.BoxGeometry(0.5, 0.18, 0.1);
          const tailMat = new THREE.MeshBasicMaterial({ color: 0xff0033 });
          const leftTail = new THREE.Mesh(tailGeo, tailMat);
          leftTail.position.set(-0.8, 0.55, -2.12);
          carBodyGrp.add(leftTail);

          const rightTail = new THREE.Mesh(tailGeo, tailMat);
          rightTail.position.set(0.8, 0.55, -2.12);
          carBodyGrp.add(rightTail);

          entityGrp.add(carBodyGrp);
        }

        const pinGeo = new THREE.ConeGeometry(0.25, 0.6, 4);
        const pinMat = new THREE.MeshBasicMaterial({ color: isThreat ? 0xff4d4d : 0x34d399 });
        const pinMesh = new THREE.Mesh(pinGeo, pinMat);
        pinMesh.rotation.x = Math.PI;
        pinMesh.position.y = isPerson ? 2.6 : 2.2;
        entityGrp.add(pinMesh);

        entityGrp.position.copy(newPos);
        entityGrp.userData = { trackId: target.track_id, targetData: target };
        scene.add(entityGrp);
        entityMeshes.current.set(target.track_id, entityGrp);
      } else {
        if (entityGrp.position.distanceTo(newPos) > 6.0) {
          entityGrp.position.copy(newPos);
        }
      }

      entityGrp.userData.targetData = target;
      entityGrp.scale.setScalar(isSelected ? 1.3 : 1.0);
    });

    // INSTANT PURGE WHEN OUT OF FRAME: Remove entity & trail immediately when not in video detections
    entityMeshes.current.forEach((mesh, trackId) => {
      if (!currentTrackIds.has(trackId)) {
        scene.remove(mesh);
        entityMeshes.current.delete(trackId);
        kinematicStates.current.delete(trackId);
      }
    });

    trailLines.current.forEach((line, trackId) => {
      if (!currentTrackIds.has(trackId)) {
        scene.remove(line);
        line.geometry.dispose();
        trailLines.current.delete(trackId);
        trackHistories.current.delete(trackId);
      }
    });

    setActiveBreachAlert(closestBreach);
  }, [targets, project2DTo3D, fences, selectedTargetId]);

  const applyViewPreset = (preset: '3d' | '2d') => {
    setViewPreset(preset);
    if (!cameraRef.current || !controlsRef.current) return;
    const cam = cameraRef.current;
    const ctrl = controlsRef.current;

    if (preset === '3d') {
      cam.position.set(0, 28, 30);
      ctrl.target.set(0, 0, -4);
    } else if (preset === '2d') {
      cam.position.set(0, 50, 0.01);
      ctrl.target.set(0, 0, 0);
    }
    ctrl.update();
  };

  return (
    <div className={`relative w-full h-full bg-transparent overflow-hidden select-none ${className}`}>
      <div
        ref={mountRef}
        className={`w-full h-full touch-none select-none ${
          isDrawingFence
            ? 'cursor-crosshair'
            : isHoveringFence
            ? 'cursor-move'
            : 'cursor-grab active:cursor-grabbing'
        }`}
      />

      <div className="absolute top-5 right-5 flex items-center space-x-3 z-20">
        {/* 2D / 3D Mode Switcher (2-Column Grid Geometry with Moving Transparent Optical Lens) */}
        <div className="relative inline-grid grid-cols-2 w-[210px] h-9 bg-transparent select-none">
          {/* Moving Perfectly Rounded Transparent Lens Indicator */}
          <div
            className="absolute inset-y-0 w-1/2 p-0.5 transition-transform duration-500 ease-[cubic-bezier(0.23,1,0.32,1)] pointer-events-none"
            style={{
              transform: viewPreset === '2d' ? 'translateX(0%)' : 'translateX(100%)',
            }}
          >
            {/* Perfectly Rounded Transparent Lens Rim */}
            <div className="relative w-full h-full rounded-full bg-transparent border border-white/20 shadow-[0_4px_16px_rgba(0,0,0,0.65),0_1px_4px_rgba(0,0,0,0.5),inset_0_1.5px_2px_rgba(255,255,255,0.35),inset_0_-1.5px_2px_rgba(0,0,0,0.4)] overflow-hidden">
              {/* Soft Top Specular Arc Highlight */}
              <div className="absolute top-0 inset-x-3 h-[1px] bg-gradient-to-r from-transparent via-white/50 to-transparent pointer-events-none" />
              {/* Subtle Bottom Ambient Catchlight */}
              <div className="absolute bottom-0 inset-x-4 h-[1px] bg-gradient-to-r from-transparent via-white/15 to-transparent pointer-events-none" />
            </div>
          </div>

          <button
            type="button"
            onClick={() => applyViewPreset('2d')}
            className="relative z-10 w-full h-full rounded-full text-xs transition-colors duration-300 cursor-pointer flex items-center justify-center p-0 select-none"
          >
            <span
              className={`transition-all duration-300 ease-out origin-center ${
                viewPreset === '2d'
                  ? 'scale-[1.10] text-white font-semibold drop-shadow-[0_2px_8px_rgba(255,255,255,0.25)]'
                  : 'scale-100 text-neutral-400 hover:text-neutral-200 opacity-80 hover:opacity-100'
              }`}
            >
              2D Top
            </span>
          </button>

          <button
            type="button"
            onClick={() => applyViewPreset('3d')}
            className="relative z-10 w-full h-full rounded-full text-xs transition-colors duration-300 cursor-pointer flex items-center justify-center p-0 select-none"
          >
            <span
              className={`transition-all duration-300 ease-out origin-center ${
                viewPreset === '3d'
                  ? 'scale-[1.10] text-white font-semibold drop-shadow-[0_2px_8px_rgba(255,255,255,0.25)]'
                  : 'scale-100 text-neutral-400 hover:text-neutral-200 opacity-80 hover:opacity-100'
              }`}
            >
              3D Tactical
            </span>
          </button>
        </div>

        {/* Camera Names Label Toggle Button */}
        <button
          type="button"
          onClick={() => setShowCameraLabels((prev) => !prev)}
          className={`h-9 px-3.5 rounded-full text-xs font-medium transition-all duration-300 cursor-pointer flex items-center space-x-1.5 select-none ${
            showCameraLabels
              ? 'bg-transparent border border-sky-400/60 shadow-[0_4px_16px_rgba(14,165,233,0.3),inset_0_1.5px_2px_rgba(255,255,255,0.25)] text-sky-300'
              : 'text-neutral-400 hover:text-white hover:bg-white/[0.06]'
          }`}
          title={showCameraLabels ? 'Hide camera name labels' : 'Show camera name labels'}
        >
          <Tag className="w-3.5 h-3.5" />
          <span>Labels</span>
        </button>

        {/* Draw Fence Button (Lens appears when active) */}
        <button
          type="button"
          onClick={() => {
            setIsDrawingFence(!isDrawingFence);
            setDrawStep(0);
            setFencePointA(null);
            setSelectedFenceId(null);
          }}
          className={`h-9 px-4 rounded-full text-xs font-medium transition-all duration-300 cursor-pointer flex items-center space-x-2 select-none ${
            isDrawingFence
              ? 'bg-transparent border border-sky-400/60 shadow-[0_4px_16px_rgba(14,165,233,0.4),inset_0_1.5px_2px_rgba(255,255,255,0.4)] text-sky-300 scale-105 animate-pulse'
              : 'text-neutral-400 hover:text-white hover:bg-white/[0.06]'
          }`}
        >
          <Edit3 className="w-3.5 h-3.5" />
          <span>{isDrawingFence ? (drawStep === 0 ? 'Click Start Post' : 'Click End Post') : 'Draw Fence'}</span>
        </button>

        {selectedFenceId && (
          <button
            type="button"
            onClick={() => {
              setFences((prev) => prev.filter((f) => f.id !== selectedFenceId));
              setSelectedFenceId(null);
            }}
            className="p-2 rounded-full bg-rose-500/80 hover:bg-rose-600 text-white transition cursor-pointer shadow-lg"
            title="Delete Selected Fence"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        )}
      </div>

      {isDrawingFence && (
        <div className="absolute top-16 left-1/2 -translate-x-1/2 bg-black/60 text-white px-5 py-2.5 rounded-2xl text-xs font-medium backdrop-blur-xl shadow-2xl flex items-center space-x-2.5 z-20 animate-fade-in pointer-events-none select-none">
          <Edit3 className="w-4 h-4 text-sky-400 animate-pulse" />
          <span>
            {drawStep === 0
              ? 'Step 1: Click anywhere on the 3D ground grid to place the Start Post'
              : 'Step 2: Move mouse and click to place the End Post'}
          </span>
        </div>
      )}

      {activeBreachAlert && (
        <div className="absolute top-4 left-5 bg-rose-950/90 border border-rose-500/80 text-rose-200 px-4 py-2 rounded-xl text-xs font-bold backdrop-blur-md shadow-2xl flex items-center space-x-2.5 z-20 animate-pulse">
          <AlertTriangle className="w-4 h-4 text-rose-400" />
          <span>
            PERIMETER BREACH ALERT: Track {activeBreachAlert.trackId} is {activeBreachAlert.distance.toFixed(1)}m from Fence (TTF: {activeBreachAlert.ttf.toFixed(0)}s)
          </span>
        </div>
      )}

      {hoveredTrack && (
        <div
          className="absolute pointer-events-none z-30 bg-black/90 border border-white/20 p-3 rounded-xl shadow-2xl text-xs space-y-1 backdrop-blur-md min-w-[170px]"
          style={{
            left: `${Math.min(window.innerWidth - 220, Math.max(20, hoveredTrack.screenX + 15))}px`,
            top: `${Math.max(20, hoveredTrack.screenY - 80)}px`,
          }}
        >
          <div className="flex items-center justify-between font-bold border-b border-white/10 pb-1">
            <span className="text-white font-mono">{hoveredTrack.id}</span>
            <span
              className={`font-mono ${
                hoveredTrack.threat >= 50 ? 'text-rose-400' : 'text-emerald-400'
              }`}
            >
              {hoveredTrack.threat} PTS
            </span>
          </div>
          <div className="text-neutral-400 text-[11px] flex justify-between">
            <span>Type:</span>
            <span className="text-white uppercase font-semibold">{hoveredTrack.type}</span>
          </div>
          <div className="text-neutral-400 text-[11px] flex justify-between">
            <span>Speed:</span>
            <span className="text-white font-mono">{hoveredTrack.speed.toFixed(1)} m/s</span>
          </div>
          <div className="text-neutral-400 text-[11px] flex justify-between">
            <span>Fence Dist:</span>
            <span className="text-white font-mono">{hoveredTrack.distanceToFence.toFixed(1)} m</span>
          </div>
        </div>
      )}

      {hoveredCamera && (
        <div
          className="absolute pointer-events-none z-30 bg-black/90 border border-sky-400/50 p-2.5 rounded-xl shadow-2xl text-xs space-y-1 backdrop-blur-md min-w-[170px]"
          style={{
            left: `${Math.min(window.innerWidth - 200, Math.max(20, hoveredCamera.screenX + 15))}px`,
            top: `${Math.max(20, hoveredCamera.screenY - 60)}px`,
          }}
        >
          <div className="flex items-center gap-1.5 font-bold border-b border-white/10 pb-1 text-sky-400">
            <CameraIcon className="w-3.5 h-3.5" />
            <span className="font-mono">{hoveredCamera.id}</span>
          </div>
          <div className="text-neutral-300 text-[11px] truncate max-w-[190px]">
            {hoveredCamera.name}
          </div>
          <div className="text-[10px] text-sky-300/90 font-mono flex items-center gap-1">
            <span>Click to switch feed</span>
          </div>
        </div>
      )}
    </div>
  );
};
