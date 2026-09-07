import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { RotateCcw, Box, Eye, Layers } from 'lucide-react';
import { ThreatEvent } from '../../types/threat';

interface BorderSceneProps {
  activeCameraId: string;
  threatEvent?: ThreatEvent | null;
  onSelectCamera?: (cameraId: string) => void;
}

export const BorderScene: React.FC<BorderSceneProps> = ({
  activeCameraId,
  threatEvent,
  onSelectCamera,
}) => {
  const mountRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const animationFrameId = useRef<number | null>(null);

  // Dynamic mesh references for interactive updates
  const trackMarkerRef = useRef<THREE.Mesh | null>(null);
  const associationLineRef = useRef<THREE.Line | null>(null);
  const cameraNodesMap = useRef<{ [key: string]: THREE.Group }>({});
  const interactiveObjects = useRef<THREE.Object3D[]>([]);

  const [viewMode, setViewMode] = useState<'3D' | 'TOP'>('3D');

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
    camera.position.set(0, 32, 44);
    camera.lookAt(0, 0, 0);
    cameraRef.current = camera;

    // 3. Renderer with performance optimizations
    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: false,
      powerPreference: 'high-performance',
    });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    mountRef.current.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    // 4. Subtle Ambient & Directional Lighting
    const ambientLight = new THREE.AmbientLight(0x64748b, 1.0);
    scene.add(ambientLight);

    const dirLight = new THREE.DirectionalLight(0x06b6d4, 1.8);
    dirLight.position.set(15, 35, 25);
    scene.add(dirLight);

    // 5. Grid Ground & Terrain Sector Plane
    const gridHelper = new THREE.GridHelper(64, 32, 0x0891b2, 0x1e293b);
    gridHelper.position.y = -0.05;
    scene.add(gridHelper);

    // 6. Virtual Fence 3D Boundary (Glowing red line at Z = 8)
    const fenceGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-30, 0, 8),
      new THREE.Vector3(30, 0, 8),
    ]);
    const fenceMat = new THREE.LineDashedMaterial({
      color: 0xef4444,
      dashSize: 1.5,
      gapSize: 0.5,
      linewidth: 3,
    });
    const fenceLine = new THREE.Line(fenceGeo, fenceMat);
    fenceLine.computeLineDistances();
    scene.add(fenceLine);

    // Fence Vertical Boundary Posts
    for (let x = -30; x <= 30; x += 6) {
      const postGeo = new THREE.CylinderGeometry(0.12, 0.12, 3.5, 6);
      const postMat = new THREE.MeshBasicMaterial({ color: 0xef4444 });
      const post = new THREE.Mesh(postGeo, postMat);
      post.position.set(x, 1.75, 8);
      scene.add(post);
    }

    // 7. Restricted Buffer Zone Outline Polygon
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

    // 8. Physical Camera Nodes Setup
    const cameraLocations: { [key: string]: [number, number, number] } = {
      'CAM-01': [-20, 0, -14],
      'CAM-02': [-7, 0, -16],
      'CAM-03': [7, 0, -16],
      'CAM-04': [20, 0, -14],
      'CAM-05': [26, 0, -6],
    };

    const nodesMap: { [key: string]: THREE.Group } = {};
    const clickableObjects: THREE.Object3D[] = [];

    // Shared Geometries & Materials for low overhead
    const poleGeo = new THREE.CylinderGeometry(0.18, 0.18, 5, 8);
    const poleMat = new THREE.MeshStandardMaterial({ color: 0x334155 });
    const headGeo = new THREE.BoxGeometry(0.9, 0.6, 1.2);

    Object.entries(cameraLocations).forEach(([camId, [cx, cy, cz]]) => {
      const camGroup = new THREE.Group();
      camGroup.position.set(cx, cy, cz);
      camGroup.userData = { cameraId: camId, type: 'camera' };

      // Camera Pole
      const pole = new THREE.Mesh(poleGeo, poleMat);
      pole.position.y = 2.5;
      camGroup.add(pole);

      // Camera Housing Head
      const headMat = new THREE.MeshStandardMaterial({
        color: camId === activeCameraId ? 0x06b6d4 : 0x64748b,
      });
      const head = new THREE.Mesh(headGeo, headMat);
      head.position.set(0, 5, 0);
      head.rotation.x = 0.3;
      head.userData = { cameraId: camId, type: 'camera' };
      camGroup.add(head);

      // Coverage Cones / Frustums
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
      clickableObjects.push(head);
    });

    cameraNodesMap.current = nodesMap;
    interactiveObjects.current = clickableObjects;

    // 9. Tracked Person Marker (P-104)
    const markerGroup = new THREE.Group();
    const markerCoreGeo = new THREE.SphereGeometry(0.75, 12, 12);
    const markerCoreMat = new THREE.MeshStandardMaterial({
      color: 0xef4444,
      emissive: 0xef4444,
      emissiveIntensity: 0.6,
    });
    const markerCore = new THREE.Mesh(markerCoreGeo, markerCoreMat);
    markerCore.position.y = 1.0;
    markerGroup.add(markerCore);

    // Directional Motion Arrow Vector
    const arrowDir = new THREE.Vector3(0, 0, 1).normalize();
    const arrowOrigin = new THREE.Vector3(0, 1.0, 0);
    const arrowHelper = new THREE.ArrowHelper(arrowDir, arrowOrigin, 3.8, 0xef4444, 0.8, 0.5);
    markerGroup.add(arrowHelper);

    // Track path trajectory points (Historical trail)
    const trailPoints = [
      new THREE.Vector3(1, 0.1, -8),
      new THREE.Vector3(2.5, 0.1, -4),
      new THREE.Vector3(3.2, 0.1, 0),
      new THREE.Vector3(4, 0.1, 3.5),
    ];
    const trailGeo = new THREE.BufferGeometry().setFromPoints(trailPoints);
    const trailMat = new THREE.LineDashedMaterial({
      color: 0xf97316,
      dashSize: 0.8,
      gapSize: 0.4,
      linewidth: 2,
    });
    const trailLine = new THREE.Line(trailGeo, trailMat);
    trailLine.computeLineDistances();
    scene.add(trailLine);

    // Projected Time-to-Fence vector to boundary (Z=8)
    const ttfPoints = [
      new THREE.Vector3(4, 0.1, 3.5),
      new THREE.Vector3(4, 0.1, 8.0),
    ];
    const ttfGeo = new THREE.BufferGeometry().setFromPoints(ttfPoints);
    const ttfMat = new THREE.LineDashedMaterial({
      color: 0xef4444,
      dashSize: 0.6,
      gapSize: 0.3,
      linewidth: 3,
    });
    const ttfLine = new THREE.Line(ttfGeo, ttfMat);
    ttfLine.computeLineDistances();
    scene.add(ttfLine);

    // Set Initial Track Position
    markerGroup.position.set(4, 0, 3.5);
    scene.add(markerGroup);
    trackMarkerRef.current = markerCore;

    // 10. Multi-Camera Corroboration Connection Line (CAM-02 -> Target -> CAM-04)
    const assocPoints = [
      new THREE.Vector3(-7, 5, -16),
      new THREE.Vector3(4, 1.0, 3.5),
      new THREE.Vector3(20, 5, -14),
    ];
    const assocGeo = new THREE.BufferGeometry().setFromPoints(assocPoints);
    const assocMat = new THREE.LineDashedMaterial({
      color: 0x38bdf8,
      dashSize: 1.0,
      gapSize: 0.5,
      linewidth: 2,
    });
    const assocLine = new THREE.Line(assocGeo, assocMat);
    assocLine.computeLineDistances();
    scene.add(assocLine);
    associationLineRef.current = assocLine;

    // Orbit Controls & Raycasting for Interactive Selection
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

      camera.position.x += deltaX * 0.08;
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
        const intersects = raycaster.intersectObjects(clickableObjects, true);

        if (intersects.length > 0) {
          const hit = intersects[0].object;
          if (hit.userData && hit.userData.cameraId) {
            onSelectCamera?.(hit.userData.cameraId);
          }
        }
      }
      isDragging = false;
    };

    const onWheel = (e: WheelEvent) => {
      if (!cameraRef.current) return;
      camera.position.z = Math.max(15, Math.min(70, camera.position.z + e.deltaY * 0.03));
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
      angle += 0.012;
      if (markerCoreMat) {
        markerCoreMat.emissiveIntensity = 0.5 + Math.sin(angle * 3) * 0.4;
      }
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

  // Update active camera highlight in 3D scene
  useEffect(() => {
    Object.entries(cameraNodesMap.current).forEach(([camId, group]) => {
      const isSelected = camId === activeCameraId;
      group.children.forEach((child) => {
        if (child instanceof THREE.Mesh && child.geometry instanceof THREE.ConeGeometry) {
          (child.material as THREE.MeshBasicMaterial).opacity = isSelected ? 0.22 : 0.06;
          (child.material as THREE.MeshBasicMaterial).color.set(isSelected ? 0x06b6d4 : 0x0284c7);
        }
        if (child instanceof THREE.Mesh && child.geometry instanceof THREE.BoxGeometry) {
          (child.material as THREE.MeshStandardMaterial).color.set(isSelected ? 0x06b6d4 : 0x64748b);
        }
      });
    });
  }, [activeCameraId]);

  const resetView = () => {
    if (!cameraRef.current) return;
    cameraRef.current.position.set(0, 32, 44);
    cameraRef.current.lookAt(0, 0, 0);
    setViewMode('3D');
  };

  const setTopView = () => {
    if (!cameraRef.current) return;
    cameraRef.current.position.set(0, 52, 0.1);
    cameraRef.current.lookAt(0, 0, 0);
    setViewMode('TOP');
  };

  return (
    <div className="cmd-panel relative w-full h-full min-h-[220px] flex flex-col bg-[#060913] border border-slate-800/90 rounded-md overflow-hidden">
      {/* 3D Viewport Controls Header */}
      <div className="absolute top-2 left-3 z-10 flex items-center space-x-2">
        <div className="flex items-center space-x-1.5 px-2 py-0.5 rounded bg-slate-950/90 border border-slate-700 text-slate-200 text-xs font-mono">
          <Layers className="w-3.5 h-3.5 text-cyan-400" />
          <span className="font-semibold">TACTICAL SECTOR HUD</span>
        </div>

        {threatEvent?.direction && (
          <div className="px-2 py-0.5 rounded bg-red-950/85 border border-red-800/80 text-red-300 text-[10px] font-mono flex items-center space-x-1 font-semibold">
            <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-ping" />
            <span>P-104 → FENCE: {threatEvent.ttf_seconds || 22}s</span>
          </div>
        )}
      </div>

      {/* Camera & Reset Action Buttons */}
      <div className="absolute top-2 right-3 z-10 flex items-center space-x-1 text-xs font-mono">
        <button
          onClick={resetView}
          className={`px-2 py-0.5 rounded border text-[11px] transition ${
            viewMode === '3D' ? 'bg-cyan-950 border-cyan-600 text-cyan-300 font-bold' : 'bg-slate-950 border-slate-800 text-slate-400'
          }`}
        >
          3D
        </button>
        <button
          onClick={setTopView}
          className={`px-2 py-0.5 rounded border text-[11px] transition ${
            viewMode === 'TOP' ? 'bg-cyan-950 border-cyan-600 text-cyan-300 font-bold' : 'bg-slate-950 border-slate-800 text-slate-400'
          }`}
        >
          TOP
        </button>
        <button
          onClick={resetView}
          className="flex items-center space-x-1 px-2 py-0.5 rounded bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-300 transition text-[11px]"
          title="Reset Camera Position"
        >
          <RotateCcw className="w-3 h-3 text-cyan-400" />
          <span>Reset</span>
        </button>
      </div>

      {/* WebGL Canvas Mount */}
      <div ref={mountRef} className="w-full h-full flex-1 cursor-grab active:cursor-grabbing" />

      {/* Footer Legend */}
      <div className="absolute bottom-2 left-3 z-10 flex items-center space-x-3 text-[10px] font-mono text-slate-400 bg-slate-950/85 px-2 py-0.5 rounded border border-slate-800">
        <div className="flex items-center space-x-1">
          <span className="w-2 h-0.5 bg-red-500 inline-block" />
          <span>Virtual Fence</span>
        </div>
        <div className="flex items-center space-x-1">
          <span className="w-2 h-2 rounded-full bg-red-500 inline-block" />
          <span>Track P-104</span>
        </div>
        <div className="flex items-center space-x-1">
          <span className="w-2 h-0.5 bg-cyan-400 inline-block" />
          <span>Cross-Cam Re-ID</span>
        </div>
      </div>
    </div>
  );
};
