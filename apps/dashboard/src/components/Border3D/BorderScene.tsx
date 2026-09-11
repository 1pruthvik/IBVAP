import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { 
  RotateCcw, 
  Layers, 
  Eye, 
  Compass, 
  Clock, 
  Activity, 
  Radio, 
  Crosshair, 
  MapPin, 
  PlusCircle, 
  Trash2, 
  Check, 
  ShieldAlert,
  Sliders,
  Maximize2
} from 'lucide-react';
import { ThreatEvent } from '../../types/threat';

export interface LiveTarget3D {
  track_id: string;
  object_type: string;
  bbox: [number, number, number, number];
  confidence: number;
  threat_score: number;
  severity: string;
  status: string;
  dwell_seconds?: number;
  direction?: string;
  near_fence?: boolean;
}

interface BorderSceneProps {
  activeCameraId: string;
  threatEvent?: ThreatEvent | null;
  liveTargets?: LiveTarget3D[];
  onSelectCamera?: (cameraId: string) => void;
  onSelectTarget?: (trackId: string) => void;
  selectedTargetId?: string | null;
}

export const BorderScene: React.FC<BorderSceneProps> = ({
  activeCameraId,
  threatEvent,
  liveTargets = [],
  onSelectCamera,
  onSelectTarget,
  selectedTargetId,
}) => {
  const mountRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const animationFrameId = useRef<number | null>(null);

  // Dynamic mesh maps
  const targetMeshesMap = useRef<{ [key: string]: THREE.Group }>({});
  const targetTrailsMap = useRef<{ [key: string]: { points: THREE.Vector3[]; line: THREE.Line } }>({});
  const cameraNodesMap = useRef<{ [key: string]: THREE.Group }>({});
  const customFenceGroupRef = useRef<THREE.Group | null>(null);

  // UI & Tool States
  const [viewMode, setViewMode] = useState<'3D' | 'TOP'>('3D');
  const [isDrawingFence, setIsDrawingFence] = useState<boolean>(false);
  const [fenceCreationStep, setFenceCreationStep] = useState<number>(0);
  const [customFenceStart, setCustomFenceStart] = useState<THREE.Vector3 | null>(null);
  const [customFenceEnd, setCustomFenceEnd] = useState<THREE.Vector3 | null>(null);
  const [fenceNotice, setFenceNotice] = useState<string>('');
  const [closestTargetDistance, setClosestTargetDistance] = useState<number | null>(null);
  const [closestTargetTTF, setClosestTargetTTF] = useState<number | null>(null);

  // Ground Plane Plane for raycasting clicks
  const groundPlaneRef = useRef<THREE.Plane>(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0));

  useEffect(() => {
    if (!mountRef.current) return;

    const width = mountRef.current.clientWidth;
    const height = mountRef.current.clientHeight;

    // 1. Scene Setup
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x060913);
    sceneRef.current = scene;

    // 2. Camera Setup
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
    camera.position.set(0, 34, 46);
    camera.lookAt(0, 0, 0);
    cameraRef.current = camera;

    // 3. Renderer with antialiasing
    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
    });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    mountRef.current.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    // 4. Subtle Tactical Lighting
    const ambientLight = new THREE.AmbientLight(0x64748b, 1.2);
    scene.add(ambientLight);

    const dirLight = new THREE.DirectionalLight(0x06b6d4, 1.8);
    dirLight.position.set(15, 40, 25);
    scene.add(dirLight);

    // 5. Grid Ground & Terrain Sector Plane
    const gridHelper = new THREE.GridHelper(64, 32, 0x0891b2, 0x1e293b);
    gridHelper.position.y = -0.05;
    scene.add(gridHelper);

    // 6. Default Virtual Fence 3D Boundary (at Z = 8)
    const defaultFenceGroup = new THREE.Group();
    const fenceGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-30, 0.1, 8),
      new THREE.Vector3(30, 0.1, 8),
    ]);
    const fenceMat = new THREE.LineDashedMaterial({
      color: 0xef4444,
      dashSize: 1.5,
      gapSize: 0.5,
      linewidth: 3,
    });
    const fenceLine = new THREE.Line(fenceGeo, fenceMat);
    fenceLine.computeLineDistances();
    defaultFenceGroup.add(fenceLine);

    for (let x = -30; x <= 30; x += 6) {
      const postGeo = new THREE.CylinderGeometry(0.12, 0.12, 3.5, 6);
      const postMat = new THREE.MeshBasicMaterial({ color: 0xef4444 });
      const post = new THREE.Mesh(postGeo, postMat);
      post.position.set(x, 1.75, 8);
      defaultFenceGroup.add(post);
    }
    scene.add(defaultFenceGroup);

    // 7. Custom Interactive Virtual Fence Group
    const customFenceGroup = new THREE.Group();
    scene.add(customFenceGroup);
    customFenceGroupRef.current = customFenceGroup;

    // 8. Restricted Zone Outline Polygon
    const bufferGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-24, 0.02, -12),
      new THREE.Vector3(24, 0.02, -12),
      new THREE.Vector3(24, 0.02, 7.8),
      new THREE.Vector3(-24, 0.02, 7.8),
      new THREE.Vector3(-24, 0.02, -12),
    ]);
    const bufferMat = new THREE.LineBasicMaterial({
      color: 0x06b6d4,
      transparent: true,
      opacity: 0.45,
    });
    const bufferLine = new THREE.Line(bufferGeo, bufferMat);
    scene.add(bufferLine);

    // 9. Camera Frustums / Nodes
    const cameraLocations: { [key: string]: [number, number, number] } = {
      'CAM-01': [-20, 0, -14],
      'CAM-02': [-7, 0, -16],
      'CAM-03': [7, 0, -16],
      'CAM-04': [20, 0, -14],
      'CAM-05': [26, 0, -6],
    };

    const nodesMap: { [key: string]: THREE.Group } = {};
    const poleGeo = new THREE.CylinderGeometry(0.18, 0.18, 5, 8);
    const poleMat = new THREE.MeshStandardMaterial({ color: 0x334155 });
    const headGeo = new THREE.BoxGeometry(0.9, 0.6, 1.2);

    Object.entries(cameraLocations).forEach(([camId, [cx, cy, cz]]) => {
      const camGroup = new THREE.Group();
      camGroup.position.set(cx, cy, cz);
      camGroup.userData = { cameraId: camId, type: 'camera' };

      const pole = new THREE.Mesh(poleGeo, poleMat);
      pole.position.y = 2.5;
      camGroup.add(pole);

      const headMat = new THREE.MeshStandardMaterial({
        color: camId === activeCameraId ? 0x06b6d4 : 0x64748b,
      });
      const head = new THREE.Mesh(headGeo, headMat);
      head.position.set(0, 5, 0);
      head.rotation.x = 0.3;
      head.userData = { cameraId: camId, type: 'camera' };
      camGroup.add(head);

      const coneGeo = new THREE.ConeGeometry(7.5, 18, 12, 1, true);
      const coneMat = new THREE.MeshBasicMaterial({
        color: camId === activeCameraId ? 0x06b6d4 : 0x0284c7,
        transparent: true,
        opacity: camId === activeCameraId ? 0.22 : 0.06,
        wireframe: true,
      });
      const cone = new THREE.Mesh(coneGeo, coneMat);
      cone.position.set(0, 3, 9);
      cone.rotation.x = Math.PI / 2.3;
      camGroup.add(cone);

      scene.add(camGroup);
      nodesMap[camId] = camGroup;
    });

    cameraNodesMap.current = nodesMap;

    // 10. Mouse Interaction & Orbit / Fence Drawing
    let isDragging = false;
    let prevMouseX = 0;
    let prevMouseY = 0;
    let hasMoved = false;

    const raycaster = new THREE.Raycaster();
    const mouse = new THREE.Vector2();

    const onMouseDown = (e: MouseEvent) => {
      isDragging = true;
      hasMoved = false;
      prevMouseX = e.clientX;
      prevMouseY = e.clientY;
    };

    const onMouseMove = (e: MouseEvent) => {
      if (!isDragging || !cameraRef.current) return;
      const deltaX = e.clientX - prevMouseX;
      const deltaY = e.clientY - prevMouseY;

      if (Math.abs(deltaX) > 2 || Math.abs(deltaY) > 2) {
        hasMoved = true;
      }

      camera.position.x -= deltaX * 0.08;
      camera.position.y = Math.max(10, Math.min(60, camera.position.y - deltaY * 0.08));
      camera.lookAt(0, 0, 0);

      prevMouseX = e.clientX;
      prevMouseY = e.clientY;
    };

    const onMouseUp = (e: MouseEvent) => {
      if (!hasMoved && mountRef.current && cameraRef.current) {
        const rect = mountRef.current.getBoundingClientRect();
        mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

        raycaster.setFromCamera(mouse, cameraRef.current);

        // If in Fence Drawing Mode: intersect ground plane to place points
        if ((window as any).__isDrawingFence) {
          const intersectionPoint = new THREE.Vector3();
          if (raycaster.ray.intersectPlane(groundPlaneRef.current, intersectionPoint)) {
            (window as any).__onGroundClick?.(intersectionPoint);
          }
          isDragging = false;
          return;
        }

        // Camera clicking
        const hits = raycaster.intersectObjects(scene.children, true);
        for (const hit of hits) {
          if (hit.object.userData && hit.object.userData.cameraId) {
            onSelectCamera?.(hit.object.userData.cameraId);
            break;
          }
        }
      }
      isDragging = false;
    };

    const onWheel = (e: WheelEvent) => {
      if (!cameraRef.current) return;
      camera.position.z = Math.max(15, Math.min(75, camera.position.z + e.deltaY * 0.03));
      camera.lookAt(0, 0, 0);
    };

    const dom = renderer.domElement;
    dom.addEventListener('mousedown', onMouseDown);
    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
    dom.addEventListener('wheel', onWheel);

    // Animation Loop
    let angle = 0;
    const animate = () => {
      angle += 0.015;

      // Animate pulsing target rings
      Object.values(targetMeshesMap.current).forEach((group) => {
        const ring = group.getObjectByName('pulseRing');
        if (ring) {
          const s = 1.0 + Math.sin(angle * 4) * 0.2;
          ring.scale.set(s, s, s);
        }
      });

      renderer.render(scene, camera);
      animationFrameId.current = requestAnimationFrame(animate);
    };
    animate();

    const handleResize = () => {
      if (!mountRef.current || !cameraRef.current || !rendererRef.current) return;
      const w = mountRef.current.clientWidth;
      const h = mountRef.current.clientHeight;
      cameraRef.current.aspect = w / h;
      cameraRef.current.updateProjectionMatrix();
      rendererRef.current.setSize(w, h);
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      dom.removeEventListener('mousedown', onMouseDown);
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
      dom.removeEventListener('wheel', onWheel);

      if (animationFrameId.current) {
        cancelAnimationFrame(animationFrameId.current);
      }
      renderer.dispose();
      if (mountRef.current && dom) {
        mountRef.current.removeChild(dom);
      }
    };
  }, []);

  // Update Global callbacks for interactive fence drawing
  useEffect(() => {
    (window as any).__isDrawingFence = isDrawingFence;
    (window as any).__onGroundClick = (point: THREE.Vector3) => {
      if (fenceCreationStep === 0) {
        setCustomFenceStart(point.clone());
        setFenceCreationStep(1);
        setFenceNotice('Click Point 2 to complete Virtual Fence');
      } else if (fenceCreationStep === 1 && customFenceStart) {
        setCustomFenceEnd(point.clone());
        setFenceCreationStep(2);
        setIsDrawingFence(false);
        setFenceNotice('Virtual Fence Active & Monitoring');
        renderCustomFence(customFenceStart, point);
      }
    };
  }, [isDrawingFence, fenceCreationStep, customFenceStart]);

  // Render Custom Virtual Fence in 3D Scene
  const renderCustomFence = (p1: THREE.Vector3, p2: THREE.Vector3) => {
    if (!sceneRef.current || !customFenceGroupRef.current) return;
    const group = customFenceGroupRef.current;
    while (group.children.length > 0) {
      group.remove(group.children[0]);
    }

    // Glowing Laser Line
    const fenceGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(p1.x, 0.2, p1.z),
      new THREE.Vector3(p2.x, 0.2, p2.z),
    ]);
    const fenceMat = new THREE.LineBasicMaterial({
      color: 0xfacc15,
      linewidth: 3,
    });
    const line = new THREE.Line(fenceGeo, fenceMat);
    group.add(line);

    // Start & End Fence Pillars
    const postGeo = new THREE.CylinderGeometry(0.2, 0.2, 4, 8);
    const postMat = new THREE.MeshStandardMaterial({
      color: 0xfacc15,
      emissive: 0xca8a04,
      emissiveIntensity: 0.8,
    });

    const post1 = new THREE.Mesh(postGeo, postMat);
    post1.position.set(p1.x, 2, p1.z);
    group.add(post1);

    const post2 = new THREE.Mesh(postGeo, postMat);
    post2.position.set(p2.x, 2, p2.z);
    group.add(post2);

    // Intermediate Posts
    const dist = p1.distanceTo(p2);
    const numPosts = Math.max(2, Math.floor(dist / 4));
    for (let i = 1; i < numPosts; i++) {
      const frac = i / numPosts;
      const ix = p1.x + (p2.x - p1.x) * frac;
      const iz = p1.z + (p2.z - p1.z) * frac;
      const intermediatePost = new THREE.Mesh(postGeo, postMat);
      intermediatePost.position.set(ix, 2, iz);
      group.add(intermediatePost);
    }
  };

  const handleClearFence = () => {
    if (customFenceGroupRef.current) {
      while (customFenceGroupRef.current.children.length > 0) {
        customFenceGroupRef.current.remove(customFenceGroupRef.current.children[0]);
      }
    }
    setCustomFenceStart(null);
    setCustomFenceEnd(null);
    setFenceCreationStep(0);
    setIsDrawingFence(false);
    setFenceNotice('');
  };

  // Convert 2D Video Detection Bounding Box to 3D World Ground Coordinates
  const project2DTo3D = (bbox: [number, number, number, number]): THREE.Vector3 => {
    const W = 1280;
    const H = 720;
    const [x1, y1, x2, y2] = bbox;
    const cx = (x1 + x2) / 2.0;
    const bottomY = y2;

    const u = (cx / W) * 2.0 - 1.0; // [-1.0, 1.0]
    const v = Math.max(0.1, Math.min(1.0, bottomY / H)); // [0.1, 1.0]

    // Ground plane transformation
    const z3d = -24 + v * 32.0; // Perspective depth
    const spread = 12.0 + v * 16.0;
    const x3d = u * spread;
    const y3d = 0.6;

    return new THREE.Vector3(x3d, y3d, z3d);
  };

  // 11. Real-Time Dynamic 3D Target Synchronization (Connected to Left Video Stream!)
  useEffect(() => {
    if (!sceneRef.current) return;
    const scene = sceneRef.current;
    const currentTrackIds = new Set(liveTargets.map((t) => t.track_id));

    // A. Remove expired targets no longer detected in video
    Object.keys(targetMeshesMap.current).forEach((tid) => {
      if (!currentTrackIds.has(tid)) {
        const mesh = targetMeshesMap.current[tid];
        if (mesh) scene.remove(mesh);
        delete targetMeshesMap.current[tid];

        const trail = targetTrailsMap.current[tid];
        if (trail && trail.line) scene.remove(trail.line);
        delete targetTrailsMap.current[tid];
      }
    });

    let minDist = 999;
    let computedTTF = 22;

    // B. Create or update 3D target models matching video detections
    liveTargets.forEach((target) => {
      const pos3d = project2DTo3D(target.bbox);
      const isElevated = target.threat_score >= 50 || target.status === 'ALERT';
      const colorHex = isElevated ? 0xef4444 : 0x22c55e;
      const isPerson = target.object_type === 'person';

      let targetGroup = targetMeshesMap.current[target.track_id];

      if (!targetGroup) {
        // Create new 3D target avatar representation
        targetGroup = new THREE.Group();

        if (isPerson) {
          // Person Body Cylinder
          const bodyGeo = new THREE.CylinderGeometry(0.3, 0.3, 1.4, 8);
          const bodyMat = new THREE.MeshStandardMaterial({
            color: colorHex,
            emissive: colorHex,
            emissiveIntensity: 0.6,
          });
          const body = new THREE.Mesh(bodyGeo, bodyMat);
          body.position.y = 0.7;
          targetGroup.add(body);

          // Head Sphere
          const headGeo = new THREE.SphereGeometry(0.35, 12, 12);
          const head = new THREE.Mesh(headGeo, bodyMat);
          head.position.y = 1.6;
          targetGroup.add(head);
        } else {
          // Vehicle Box Model
          const vehGeo = new THREE.BoxGeometry(2.2, 1.0, 3.8);
          const vehMat = new THREE.MeshStandardMaterial({
            color: colorHex,
            emissive: colorHex,
            emissiveIntensity: 0.5,
          });
          const veh = new THREE.Mesh(vehGeo, vehMat);
          veh.position.y = 0.6;
          targetGroup.add(veh);
        }

        // Glowing Ground Ring
        const ringGeo = new THREE.RingGeometry(0.8, 1.1, 20);
        ringGeo.rotateX(-Math.PI / 2);
        const ringMat = new THREE.MeshBasicMaterial({
          color: colorHex,
          side: THREE.DoubleSide,
          transparent: true,
          opacity: 0.8,
        });
        const ring = new THREE.Mesh(ringGeo, ringMat);
        ring.name = 'pulseRing';
        ring.position.y = 0.05;
        targetGroup.add(ring);

        targetGroup.position.copy(pos3d);
        scene.add(targetGroup);
        targetMeshesMap.current[target.track_id] = targetGroup;

        // Initialize motion trail
        targetTrailsMap.current[target.track_id] = {
          points: [pos3d.clone()],
          line: new THREE.Line(),
        };
      } else {
        // Smoothly interpolate position
        targetGroup.position.lerp(pos3d, 0.4);

        // Update colors if threat level changed
        targetGroup.children.forEach((child) => {
          if (child instanceof THREE.Mesh && child.material) {
            if (child.material.color) child.material.color.setHex(colorHex);
            if (child.material.emissive) child.material.emissive.setHex(colorHex);
          }
        });

        // Update Trajectory Trail in 3D space
        const trailInfo = targetTrailsMap.current[target.track_id];
        if (trailInfo) {
          const lastPoint = trailInfo.points[trailInfo.points.length - 1];
          if (!lastPoint || lastPoint.distanceTo(pos3d) > 0.8) {
            trailInfo.points.push(pos3d.clone());
            if (trailInfo.points.length > 25) trailInfo.points.shift();

            if (trailInfo.line.parent) scene.remove(trailInfo.line);

            const trailGeo = new THREE.BufferGeometry().setFromPoints(trailInfo.points);
            const trailMat = new THREE.LineBasicMaterial({
              color: colorHex,
              transparent: true,
              opacity: 0.6,
            });
            trailInfo.line = new THREE.Line(trailGeo, trailMat);
            scene.add(trailInfo.line);
          }
        }
      }

      // Check distance to Virtual Fence (Custom or Default Z=8)
      const fenceZ = customFenceStart ? (customFenceStart.z + (customFenceEnd?.z || 8)) / 2 : 8;
      const distToFence = Math.abs(pos3d.z - fenceZ);
      if (distToFence < minDist) {
        minDist = Math.round(distToFence * 3.5);
        computedTTF = Math.max(4, Math.round(minDist / 1.5));
      }
    });

    if (liveTargets.length > 0 && minDist < 900) {
      setClosestTargetDistance(minDist);
      setClosestTargetTTF(computedTTF);
    }
  }, [liveTargets, customFenceStart, customFenceEnd]);

  const resetView = () => {
    if (!cameraRef.current) return;
    cameraRef.current.position.set(0, 34, 46);
    cameraRef.current.lookAt(0, 0, 0);
    setViewMode('3D');
  };

  const setTopView = () => {
    if (!cameraRef.current) return;
    cameraRef.current.position.set(0, 56, 0.1);
    cameraRef.current.lookAt(0, 0, 0);
    setViewMode('TOP');
  };

  return (
    <div className="relative w-full h-full flex flex-col bg-[#060913] border border-slate-800/80 rounded-2xl overflow-hidden shadow-xl">
      {/* 1. Header Toolbar */}
      <div className="absolute top-3 left-3 z-10 flex items-center space-x-2">
        <div className="flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-slate-950/90 border border-slate-700/80 text-slate-200 text-xs font-mono">
          <Layers className="w-3.5 h-3.5 text-cyan-400" />
          <span className="font-semibold">LIVE 3D RECONSTRUCTION</span>
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse ml-1" />
        </div>

        {liveTargets.length > 0 && (
          <div className="px-2.5 py-1 rounded-lg bg-sky-950/85 border border-sky-700/80 text-sky-300 text-[11px] font-mono font-semibold">
            <span>{liveTargets.length} TARGETS IN 3D</span>
          </div>
        )}

        {closestTargetTTF !== null && (
          <div className="px-2.5 py-1 rounded-lg bg-red-950/85 border border-red-800/80 text-red-300 text-[11px] font-mono flex items-center space-x-1.5 font-semibold">
            <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-ping" />
            <span>FENCE PROXIMITY: {closestTargetTTF}s ({closestTargetDistance}m)</span>
          </div>
        )}
      </div>

      {/* 2. Action Controls & Interactive Virtual Fence Creation */}
      <div className="absolute top-3 right-3 z-10 flex items-center space-x-1.5 text-xs font-mono">
        {/* Draw Virtual Fence Button */}
        {!isDrawingFence && !customFenceStart && (
          <button
            onClick={() => {
              setIsDrawingFence(true);
              setFenceCreationStep(0);
              setFenceNotice('Click on 3D grid for Point 1');
            }}
            className="flex items-center space-x-1.5 px-3 py-1 rounded-lg bg-amber-500 hover:bg-amber-400 text-black font-bold transition text-xs cursor-pointer shadow-md shadow-amber-500/20"
            title="Draw custom Virtual Fence on 3D ground"
          >
            <PlusCircle className="w-3.5 h-3.5" />
            <span>Draw Fence</span>
          </button>
        )}

        {isDrawingFence && (
          <div className="flex items-center space-x-1.5 bg-amber-950/90 border border-amber-500 px-2.5 py-1 rounded-lg text-amber-300 text-[11px] font-bold animate-pulse">
            <Radio className="w-3 h-3 text-amber-400" />
            <span>{fenceNotice || 'Click 3D grid'}</span>
            <button
              onClick={handleClearFence}
              className="ml-1 text-slate-400 hover:text-white cursor-pointer"
            >
              Cancel
            </button>
          </div>
        )}

        {customFenceStart && (
          <button
            onClick={handleClearFence}
            className="flex items-center space-x-1 px-2.5 py-1 rounded-lg bg-slate-900/90 hover:bg-rose-950/80 border border-slate-700 hover:border-rose-500 text-slate-300 hover:text-rose-300 transition text-xs cursor-pointer"
            title="Clear custom Virtual Fence"
          >
            <Trash2 className="w-3 h-3 text-rose-400" />
            <span>Clear Fence</span>
          </button>
        )}

        {/* View Switchers */}
        <button
          onClick={resetView}
          className={`px-2.5 py-1 rounded-lg border text-xs transition cursor-pointer ${
            viewMode === '3D' ? 'bg-cyan-950 border-cyan-600 text-cyan-300 font-bold' : 'bg-slate-950/80 border-slate-800 text-slate-400 hover:text-white'
          }`}
        >
          3D
        </button>
        <button
          onClick={setTopView}
          className={`px-2.5 py-1 rounded-lg border text-xs transition cursor-pointer ${
            viewMode === 'TOP' ? 'bg-cyan-950 border-cyan-600 text-cyan-300 font-bold' : 'bg-slate-950/80 border-slate-800 text-slate-400 hover:text-white'
          }`}
        >
          TOP
        </button>
        <button
          onClick={resetView}
          className="flex items-center space-x-1 px-2.5 py-1 rounded-lg bg-slate-900/90 hover:bg-slate-800 border border-slate-700 text-slate-300 transition text-xs cursor-pointer"
          title="Reset Camera View"
        >
          <RotateCcw className="w-3 h-3 text-cyan-400" />
          <span>Reset</span>
        </button>
      </div>

      {/* WebGL Canvas Mount (Renders real 3D projected targets matching video) */}
      <div 
        ref={mountRef} 
        className={`w-full h-full flex-1 ${isDrawingFence ? 'cursor-crosshair' : 'cursor-grab active:cursor-grabbing'}`} 
      />

      {/* Bottom Status Legend */}
      <div className="absolute bottom-3 left-3 z-10 flex items-center space-x-4 text-[11px] font-mono text-slate-400 bg-slate-950/85 px-3 py-1 rounded-lg border border-slate-800 backdrop-blur-sm">
        <div className="flex items-center space-x-1.5">
          <span className="w-2.5 h-0.5 bg-red-500 inline-block" />
          <span>Virtual Fence</span>
        </div>
        <div className="flex items-center space-x-1.5">
          <span className="w-2 h-2 rounded-full bg-emerald-400 inline-block" />
          <span>Nominal Track (&lt;50)</span>
        </div>
        <div className="flex items-center space-x-1.5">
          <span className="w-2 h-2 rounded-full bg-red-500 inline-block" />
          <span>Alert Track (&ge;50)</span>
        </div>
      </div>
    </div>
  );
};
