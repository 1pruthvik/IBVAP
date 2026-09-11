import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import {
  Edit3,
  Trash2,
  ShieldAlert,
} from 'lucide-react';
import { DetectedTarget } from '../../App';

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
  activeCameraId?: string;
  onSelectTarget?: (trackId: string) => void;
  selectedTargetId?: string | null;
  className?: string;
}

interface TrackHistoryPoint {
  x: number;
  z: number;
  time: number;
}

export const TacticalMap3D: React.FC<TacticalMap3DProps> = ({
  targets,
  activeCameraId = 'CAM-01',
  onSelectTarget,
  selectedTargetId,
  className = '',
}) => {
  const mountRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const animFrameRef = useRef<number | null>(null);

  // Drawing mode & Selection states
  const [isDrawingFence, setIsDrawingFence] = useState<boolean>(false);
  const [drawStep, setDrawStep] = useState<0 | 1 | 2>(0); // 0: idle, 1: point A set, drawing line to cursor
  const [fencePointA, setFencePointA] = useState<VirtualFencePoint | null>(null);
  const [selectedFenceId, setSelectedFenceId] = useState<string | null>(null);
  const [isHoveringFence, setIsHoveringFence] = useState<boolean>(false);
  const [viewPreset, setViewPreset] = useState<'3d' | '2d'>('3d');

  const [fences, setFences] = useState<VirtualFence[]>([
    {
      id: 'default-fence',
      p1: { x: -22, z: 6 },
      p2: { x: 22, z: 6 },
      name: 'Virtual Barrier #1',
    },
  ]);

  // Synchronized refs for capture-phase event handling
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

  // Dragging state ref for smooth real-time performance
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

  const [activeBreachAlert, setActiveBreachAlert] = useState<{
    trackId: string;
    distance: number;
    ttf: number;
  } | null>(null);

  // Track histories for motion trails
  const trackHistories = useRef<Map<string, TrackHistoryPoint[]>>(new Map());
  const previousPositions = useRef<Map<string, { x: number; z: number; time: number }>>(new Map());
  const desiredPositions = useRef<Map<string, THREE.Vector3>>(new Map());
  const entityMeshes = useRef<Map<string, THREE.Group>>(new Map());
  const trailLines = useRef<Map<string, THREE.Line>>(new Map());
  const fenceObjects = useRef<Map<string, THREE.Group>>(new Map());
  const previewFenceGroup = useRef<THREE.Group>(new THREE.Group());
  const groundPlaneRef = useRef<THREE.Mesh | null>(null);
  const groundMathPlane = useRef(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0));
  const intersectPointRef = useRef(new THREE.Vector3());
  const raycaster = useRef(new THREE.Raycaster());
  const mouseVec = useRef(new THREE.Vector2());

  // Convert 2D Video Detection Bounding Box to 3D World Ground Coordinates (from pruthvik branch)
  const project2DTo3D = useCallback((bbox: [number, number, number, number]): { x: number; z: number } => {
    let [x1, y1, x2, y2] = bbox;
    const W = 1280;
    const H = 720;
    if (x2 <= 1.0 && y2 <= 1.0) {
      x1 *= W;
      x2 *= W;
      y1 *= H;
      y2 *= H;
    }
    const cx = (x1 + x2) / 2.0;
    const bottomY = y2;

    const u = (cx / W) * 2.0 - 1.0; // [-1.0, 1.0]
    const v = Math.max(0.05, Math.min(1.0, bottomY / H)); // [0.05, 1.0]

    // Ground plane transformation from pruthvik branch
    const z = -24 + v * 32.0; // Perspective depth
    const spread = 12.0 + v * 16.0;
    const x = u * spread;

    return { x, z };
  }, []);

  // Compute distance from point (x0, z0) to line segment (x1, z1) -> (x2, z2)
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

  // Helper: Reliable Ground Raycasting (Math Plane Intersection)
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

  // Setup Three.js Scene, Controls & Capture Listeners
  useEffect(() => {
    if (!mountRef.current) return;
    const container = mountRef.current;
    const width = container.clientWidth || 800;
    const height = container.clientHeight || 600;

    // 1. Scene
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x000000);
    scene.fog = new THREE.FogExp2(0x000000, 0.015);
    sceneRef.current = scene;

    // 2. Camera
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 500);
    camera.position.set(0, 26, 32);
    camera.lookAt(0, 0, 0);
    cameraRef.current = camera;

    // 3. Renderer
    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance',
    });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    container.innerHTML = '';
    container.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    // 4. OrbitControls
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.05;
    controls.screenSpacePanning = true;
    controls.maxPolarAngle = Math.PI / 2 - 0.05;
    controls.minDistance = 6;
    controls.maxDistance = 120;
    controlsRef.current = controls;

    // 5. Lighting
    const ambientLight = new THREE.AmbientLight(0x222630, 2.0);
    scene.add(ambientLight);

    const dirLight = new THREE.DirectionalLight(0x06b6d4, 2.2);
    dirLight.position.set(20, 40, 20);
    dirLight.castShadow = true;
    scene.add(dirLight);

    const pointLight = new THREE.PointLight(0x38bdf8, 1.5, 60);
    pointLight.position.set(0, 15, 0);
    scene.add(pointLight);

    // 6. Ground Tactical Grid
    const groundGeo = new THREE.PlaneGeometry(120, 120, 40, 40);
    const groundMat = new THREE.MeshBasicMaterial({
      color: 0x030712,
      depthWrite: true,
    });
    const groundMesh = new THREE.Mesh(groundGeo, groundMat);
    groundMesh.rotation.x = -Math.PI / 2;
    groundMesh.position.y = -0.01;
    scene.add(groundMesh);
    groundPlaneRef.current = groundMesh;

    // Cyber tactical grid
    const gridHelper = new THREE.GridHelper(120, 60, 0x0ea5e9, 0x111827);
    gridHelper.position.y = 0.01;
    scene.add(gridHelper);

    // Sub-grid fine lines
    const fineGrid = new THREE.GridHelper(120, 120, 0x0284c7, 0x0b1120);
    fineGrid.position.y = 0.005;
    scene.add(fineGrid);

    // 7. Tactical Frustum of Surveillance Camera CAM-01
    const camOrigin = new THREE.Vector3(0, 8, -24);
    const frustumTarget = new THREE.Vector3(0, 0, 4);

    const poleGeo = new THREE.CylinderGeometry(0.2, 0.25, 8, 8);
    const poleMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.8, roughness: 0.2 });
    const pole = new THREE.Mesh(poleGeo, poleMat);
    pole.position.set(camOrigin.x, camOrigin.y / 2, camOrigin.z);
    scene.add(pole);

    const camHeadGeo = new THREE.BoxGeometry(0.8, 0.6, 1.2);
    const camHeadMat = new THREE.MeshStandardMaterial({ color: 0x0284c7, emissive: 0x0369a1, emissiveIntensity: 0.6 });
    const camHead = new THREE.Mesh(camHeadGeo, camHeadMat);
    camHead.position.copy(camOrigin);
    camHead.lookAt(frustumTarget);
    scene.add(camHead);

    const fHeight = 32;
    const fRadius = 22;
    const coneGeo = new THREE.ConeGeometry(fRadius, fHeight, 4, 1, true);
    const coneMat = new THREE.MeshBasicMaterial({
      color: 0x0ea5e9,
      wireframe: true,
      transparent: true,
      opacity: 0.12,
    });
    const fCone = new THREE.Mesh(coneGeo, coneMat);
    fCone.position.set(camOrigin.x, camOrigin.y / 2, camOrigin.z + fHeight / 2);
    fCone.rotation.x = Math.PI / 2.6;
    scene.add(fCone);

    scene.add(previewFenceGroup.current);

    // 8. Animation Loop
    let clock = new THREE.Clock();
    const animate = () => {
      animFrameRef.current = requestAnimationFrame(animate);
      const time = clock.getElapsedTime();

      scene.traverse((obj) => {
        if (obj.userData?.isFenceLaser) {
          const mat = obj as THREE.Mesh;
          if (mat.material && 'opacity' in mat.material) {
            const isSel = obj.userData?.isSelected;
            (mat.material as THREE.Material).opacity = (isSel ? 0.7 : 0.45) + Math.sin(time * 6) * 0.15;
          }
        }
        if (obj.userData?.isPulseRing) {
          const s = 1.0 + Math.sin(time * 5 + (obj.userData.phase || 0)) * 0.25;
          obj.scale.set(s, 1, s);
        }
      });

      // Smooth 60 FPS continuous pin synchronization with video tracking
      desiredPositions.current.forEach((targetPos, trackId) => {
        const mesh = entityMeshes.current.get(trackId);
        if (mesh) {
          mesh.position.lerp(targetPos, 0.25);
        }
      });

      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    // 9. Resize Observer
    const handleResize = () => {
      if (!container || !rendererRef.current || !cameraRef.current) return;
      const w = container.clientWidth;
      const h = container.clientHeight;
      if (w <= 0 || h <= 0) return;
      cameraRef.current.aspect = w / h;
      cameraRef.current.updateProjectionMatrix();
      rendererRef.current.setSize(w, h);
    };

    handleResize();
    const resizeObserver = new ResizeObserver(() => {
      handleResize();
    });
    resizeObserver.observe(container);
    window.addEventListener('resize', handleResize);

    // 10. Native Event Listeners in Capture Phase to prevent OrbitControls from rotating map when dragging fence
    const handleCapturePointerDown = (e: PointerEvent) => {
      if (e.button !== 0) return; // Only intercept left click

      const pt = getGroundPoint(e);
      if (!pt) return;

      // A. If drawing fence
      if (isDrawingFenceRef.current) {
        e.stopImmediatePropagation();
        e.preventDefault();
        controls.enabled = false;

        if (drawStepRef.current === 0) {
          setFencePointA({ x: pt.x, z: pt.z });
          setDrawStep(1);
        } else if (drawStepRef.current === 1 && fencePointARef.current) {
          const newFence: VirtualFence = {
            id: `fence-${Date.now()}`,
            p1: fencePointARef.current,
            p2: { x: pt.x, z: pt.z },
            name: `Virtual Barrier #${fencesRef.current.length + 1}`,
          };
          setFences((prev) => [...prev, newFence]);
          setSelectedFenceId(newFence.id);
          previewFenceGroup.current.clear();
          setIsDrawingFence(false);
          setDrawStep(0);
          setFencePointA(null);
        }
        return;
      }

      // B. Check direct fence collider hit
      let hitFenceId: string | null = null;
      let hitHandleType: 'all' | 'p1' | 'p2' = 'all';

      const fenceChildren: THREE.Object3D[] = [];
      fenceObjects.current.forEach((grp) => fenceChildren.push(...grp.children));
      const fenceHits = raycaster.current.intersectObjects(fenceChildren);

      if (fenceHits.length > 0) {
        hitFenceId = fenceHits[0].object.userData?.fenceId || null;
        hitHandleType = fenceHits[0].object.userData?.handleType || 'all';
      }

      // C. Check ground proximity hit (generous 3.5m radius)
      if (!hitFenceId) {
        for (const fence of fencesRef.current) {
          const dist = computeDistanceToSegment(pt.x, pt.z, fence.p1.x, fence.p1.z, fence.p2.x, fence.p2.z);
          if (dist <= 3.5) {
            hitFenceId = fence.id;
            const distA = Math.hypot(pt.x - fence.p1.x, pt.z - fence.p1.z);
            const distB = Math.hypot(pt.x - fence.p2.x, pt.z - fence.p2.z);
            if (distA <= 2.2) hitHandleType = 'p1';
            else if (distB <= 2.2) hitHandleType = 'p2';
            else hitHandleType = 'all';
            break;
          }
        }
      }

      // D. If a fence was ALREADY selected, give it sticky grab area (up to 5.0m)
      if (!hitFenceId && selectedFenceIdRef.current) {
        const selFence = fencesRef.current.find((f) => f.id === selectedFenceIdRef.current);
        if (selFence) {
          const dist = computeDistanceToSegment(pt.x, pt.z, selFence.p1.x, selFence.p1.z, selFence.p2.x, selFence.p2.z);
          if (dist <= 5.0) {
            hitFenceId = selFence.id;
            const distA = Math.hypot(pt.x - selFence.p1.x, pt.z - selFence.p1.z);
            const distB = Math.hypot(pt.x - selFence.p2.x, pt.z - selFence.p2.z);
            if (distA <= 2.5) hitHandleType = 'p1';
            else if (distB <= 2.5) hitHandleType = 'p2';
            else hitHandleType = 'all';
          }
        }
      }

      // If clicked on or near fence: intercept event, stop OrbitControls, initiate drag
      if (hitFenceId) {
        e.stopImmediatePropagation();
        e.preventDefault();
        controls.enabled = false;

        setSelectedFenceId(hitFenceId);
        const targetFence = fencesRef.current.find((f) => f.id === hitFenceId);
        if (targetFence) {
          draggingFence.current = {
            fenceId: hitFenceId,
            dragType: hitHandleType,
            initialGroundPoint: pt.clone(),
            initialP1: { ...targetFence.p1 },
            initialP2: { ...targetFence.p2 },
          };
          try {
            container.setPointerCapture(e.pointerId);
          } catch (err) {}
        }
        return;
      }

      // E. Check target entity click
      const entityObjects: THREE.Object3D[] = [];
      entityMeshes.current.forEach((grp) => entityObjects.push(...grp.children));
      const entityHits = raycaster.current.intersectObjects(entityObjects);
      if (entityHits.length > 0) {
        let parentGrp: THREE.Object3D | null = entityHits[0].object;
        while (parentGrp && !parentGrp.userData?.trackId && parentGrp.parent) {
          parentGrp = parentGrp.parent;
        }
        if (parentGrp && parentGrp.userData?.trackId && onSelectTarget) {
          e.stopImmediatePropagation();
          onSelectTarget(parentGrp.userData.trackId);
          return;
        }
      }

      // Empty space clicked: deselect fence
      setSelectedFenceId(null);
    };

    const handleCapturePointerMove = (e: PointerEvent) => {
      const pt = getGroundPoint(e);

      // 1. If currently dragging a fence: move the fence, NOT the map
      if (draggingFence.current && pt) {
        e.stopImmediatePropagation();
        e.preventDefault();
        controls.enabled = false;

        const { fenceId, dragType, initialGroundPoint, initialP1, initialP2 } = draggingFence.current;

        setFences((prev) =>
          prev.map((f) => {
            if (f.id !== fenceId) return f;
            if (dragType === 'p1') {
              return { ...f, p1: { x: pt.x, z: pt.z } };
            } else if (dragType === 'p2') {
              return { ...f, p2: { x: pt.x, z: pt.z } };
            } else {
              const deltaX = pt.x - initialGroundPoint.x;
              const deltaZ = pt.z - initialGroundPoint.z;
              return {
                ...f,
                p1: { x: initialP1.x + deltaX, z: initialP1.z + deltaZ },
                p2: { x: initialP2.x + deltaX, z: initialP2.z + deltaZ },
              };
            }
          })
        );
        return;
      }

      // 2. Fence drawing preview
      if (isDrawingFenceRef.current && drawStepRef.current === 1 && fencePointARef.current && pt) {
        const previewGrp = previewFenceGroup.current;
        previewGrp.clear();

        const p1 = new THREE.Vector3(fencePointARef.current.x, 0, fencePointARef.current.z);
        const p2 = new THREE.Vector3(pt.x, 0, pt.z);

        const lineGeo = new THREE.BufferGeometry().setFromPoints([p1, p2]);
        const lineMat = new THREE.LineDashedMaterial({ color: 0x38bdf8, dashSize: 0.8, gapSize: 0.3 });
        const line = new THREE.Line(lineGeo, lineMat);
        line.computeLineDistances();
        previewGrp.add(line);

        const postGeo = new THREE.CylinderGeometry(0.12, 0.12, 3, 6);
        const postMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
        const post = new THREE.Mesh(postGeo, postMat);
        post.position.set(pt.x, 1.5, pt.z);
        previewGrp.add(post);
        return;
      }

      // 3. Hover state check
      if (!isDrawingFenceRef.current && pt) {
        let isOverFence = false;
        for (const fence of fencesRef.current) {
          const d = computeDistanceToSegment(pt.x, pt.z, fence.p1.x, fence.p1.z, fence.p2.x, fence.p2.z);
          if (d <= 2.8) {
            isOverFence = true;
            break;
          }
        }
        if (!isOverFence) {
          const fenceChildren: THREE.Object3D[] = [];
          fenceObjects.current.forEach((grp) => fenceChildren.push(...grp.children));
          const fenceHits = raycaster.current.intersectObjects(fenceChildren);
          isOverFence = fenceHits.length > 0;
        }
        setIsHoveringFence(isOverFence);

        // If hovering fence, temporarily disable orbit controls to ensure immediate response
        if (isOverFence && !draggingFence.current) {
          controls.enabled = false;
        } else if (!isOverFence && !draggingFence.current) {
          controls.enabled = true;
        }

        // Entity hover tooltip
        const entityObjects: THREE.Object3D[] = [];
        entityMeshes.current.forEach((grp) => entityObjects.push(...grp.children));
        const entityHits = raycaster.current.intersectObjects(entityObjects);

        if (entityHits.length > 0) {
          let parentGrp: THREE.Object3D | null = entityHits[0].object;
          while (parentGrp && !parentGrp.userData?.trackId && parentGrp.parent) {
            parentGrp = parentGrp.parent;
          }

          if (parentGrp && parentGrp.userData?.targetData && mountRef.current) {
            const data: DetectedTarget = parentGrp.userData.targetData;
            const pos = project2DTo3D(data.bbox);
            let minD = Infinity;
            fencesRef.current.forEach((f) => {
              const d = computeDistanceToSegment(pos.x, pos.z, f.p1.x, f.p1.z, f.p2.x, f.p2.z);
              if (d < minD) minD = d;
            });

            const rect = mountRef.current.getBoundingClientRect();
            setHoveredTrack({
              id: data.track_id,
              type: data.object_type,
              threat: data.threat_score,
              speed: 2.4,
              distanceToFence: minD,
              ttf: minD < 30 ? +(minD / 1.8).toFixed(1) : null,
              screenX: e.clientX - rect.left,
              screenY: e.clientY - rect.top,
            });
            return;
          }
        }
        setHoveredTrack(null);
      }
    };

    const handleCapturePointerUp = (e: PointerEvent) => {
      if (draggingFence.current) {
        e.stopImmediatePropagation();
        e.preventDefault();
        draggingFence.current = null;
        controls.enabled = true;
        try {
          container.releasePointerCapture(e.pointerId);
        } catch (err) {}
      }
    };

    container.addEventListener('pointerdown', handleCapturePointerDown, { capture: true });
    window.addEventListener('pointermove', handleCapturePointerMove, { capture: true });
    window.addEventListener('pointerup', handleCapturePointerUp, { capture: true });
    window.addEventListener('pointercancel', handleCapturePointerUp, { capture: true });

    return () => {
      container.removeEventListener('pointerdown', handleCapturePointerDown, { capture: true });
      window.removeEventListener('pointermove', handleCapturePointerMove, { capture: true });
      window.removeEventListener('pointerup', handleCapturePointerUp, { capture: true });
      window.removeEventListener('pointercancel', handleCapturePointerUp, { capture: true });

      resizeObserver.disconnect();
      window.removeEventListener('resize', handleResize);
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
      renderer.dispose();
      container.innerHTML = '';
    };
  }, [getGroundPoint, onSelectTarget, project2DTo3D]);

  // Re-render Virtual Fences in 3D scene with interactive selection & handles
  useEffect(() => {
    if (!sceneRef.current) return;
    const scene = sceneRef.current;

    // Remove existing fence objects
    fenceObjects.current.forEach((grp) => scene.remove(grp));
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

      // 1. Thick Invisible Collider Box for 100% reliable raycast clicking in 3D and 2D Top view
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

      // 2. Large Colliders for End Posts
      const postAColliderGeo = new THREE.CylinderGeometry(2.0, 2.0, 4.5, 8);
      const postACollider = new THREE.Mesh(postAColliderGeo, colliderMat);
      postACollider.position.set(p1.x, 2.0, p1.z);
      postACollider.userData = { isFenceHitbox: true, fenceId: fence.id, handleType: 'p1' };
      fenceGrp.add(postACollider);

      const postBColliderGeo = new THREE.CylinderGeometry(2.0, 2.0, 4.5, 8);
      const postBCollider = new THREE.Mesh(postBColliderGeo, colliderMat);
      postBCollider.position.set(p2.x, 2.0, p2.z);
      postBCollider.userData = { isFenceHitbox: true, fenceId: fence.id, handleType: 'p2' };
      fenceGrp.add(postBCollider);

      // 3. Ground Glow Strip under Fence
      const groundGlowGeo = new THREE.PlaneGeometry(dist, 1.4);
      const groundGlowMat = new THREE.MeshBasicMaterial({
        color: fenceColor,
        transparent: true,
        opacity: isSelected ? 0.35 : 0.15,
        side: THREE.DoubleSide,
        depthWrite: false,
      });
      const groundGlow = new THREE.Mesh(groundGlowGeo, groundGlowMat);
      groundGlow.rotation.x = -Math.PI / 2;
      groundGlow.position.set(midPoint.x, 0.02, midPoint.z);
      groundGlow.lookAt(new THREE.Vector3(midPoint.x, 1, midPoint.z));
      groundGlow.rotation.z = Math.atan2(dir.z, dir.x);
      fenceGrp.add(groundGlow);

      // 4. Vertical Posts with pulsating LEDs
      for (let i = 0; i < numPosts; i++) {
        const t = i / (numPosts - 1);
        const postPos = new THREE.Vector3().lerpVectors(p1, p2, t);
        const isEndPostA = i === 0;
        const isEndPostB = i === numPosts - 1;

        // Metallic Pole
        const postGeo = new THREE.CylinderGeometry(
          isEndPostA || isEndPostB ? 0.22 : 0.12,
          isEndPostA || isEndPostB ? 0.28 : 0.15,
          3.2,
          8
        );
        const postMat = new THREE.MeshStandardMaterial({
          color: isSelected ? 0x0284c7 : 0x475569,
          metalness: 0.9,
          roughness: 0.2,
        });
        const postMesh = new THREE.Mesh(postGeo, postMat);
        postMesh.position.set(postPos.x, 1.6, postPos.z);
        postMesh.userData = {
          fenceId: fence.id,
          isFenceHandle: true,
          handleType: isEndPostA ? 'p1' : isEndPostB ? 'p2' : 'all',
        };
        fenceGrp.add(postMesh);

        // LED Emitter Top
        const ledGeo = new THREE.SphereGeometry(isEndPostA || isEndPostB ? 0.3 : 0.18, 8, 8);
        const ledMat = new THREE.MeshBasicMaterial({ color: fenceColor });
        const ledMesh = new THREE.Mesh(ledGeo, ledMat);
        ledMesh.position.set(postPos.x, 3.3, postPos.z);
        ledMesh.userData = {
          isPulseRing: true,
          phase: i * 0.4,
          fenceId: fence.id,
          isFenceHandle: true,
          handleType: isEndPostA ? 'p1' : isEndPostB ? 'p2' : 'all',
        };
        fenceGrp.add(ledMesh);

        // Selection handle target disc at ground for endpoints
        if (isSelected && (isEndPostA || isEndPostB)) {
          const handleDiscGeo = new THREE.CircleGeometry(1.0, 24);
          const handleDiscMat = new THREE.MeshBasicMaterial({
            color: 0x38bdf8,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: 0.45,
          });
          const handleDisc = new THREE.Mesh(handleDiscGeo, handleDiscMat);
          handleDisc.rotation.x = -Math.PI / 2;
          handleDisc.position.set(postPos.x, 0.08, postPos.z);
          fenceGrp.add(handleDisc);

          const handleRingGeo = new THREE.RingGeometry(1.0, 1.25, 24);
          const handleRingMat = new THREE.MeshBasicMaterial({
            color: 0x38bdf8,
            side: THREE.DoubleSide,
          });
          const handleRing = new THREE.Mesh(handleRingGeo, handleRingMat);
          handleRing.rotation.x = -Math.PI / 2;
          handleRing.position.set(postPos.x, 0.09, postPos.z);
          handleRing.userData = { isPulseRing: true, phase: isEndPostA ? 0 : Math.PI };
          fenceGrp.add(handleRing);
        }
      }

      // 5. Glowing Laser Plane Mesh Barrier
      const laserGeo = new THREE.PlaneGeometry(dist, fenceHeight);
      const laserMat = new THREE.MeshBasicMaterial({
        color: fenceColor,
        transparent: true,
        opacity: isSelected ? 0.7 : 0.45,
        side: THREE.DoubleSide,
        depthWrite: false,
      });
      const laserMesh = new THREE.Mesh(laserGeo, laserMat);
      laserMesh.userData = { isFenceLaser: true, isSelected, fenceId: fence.id, handleType: 'all' };

      laserMesh.position.set(midPoint.x, fenceHeight / 2, midPoint.z);
      laserMesh.lookAt(new THREE.Vector3(midPoint.x - dir.z, fenceHeight / 2, midPoint.z + dir.x));
      fenceGrp.add(laserMesh);

      // 6. Top & Mid Laser Beams
      const topBeamGeo = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(p1.x, 3.2, p1.z),
        new THREE.Vector3(p2.x, 3.2, p2.z),
      ]);
      const topBeamMat = new THREE.LineBasicMaterial({ color: isSelected ? 0x7dd3fc : 0xff4d4d, linewidth: 3 });
      const topBeam = new THREE.Line(topBeamGeo, topBeamMat);
      fenceGrp.add(topBeam);

      const midBeamGeo = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(p1.x, 1.6, p1.z),
        new THREE.Vector3(p2.x, 1.6, p2.z),
      ]);
      const midBeamMat = new THREE.LineBasicMaterial({ color: isSelected ? 0x0284c7 : 0xff0000, linewidth: 2 });
      const midBeam = new THREE.Line(midBeamGeo, midBeamMat);
      fenceGrp.add(midBeam);

      scene.add(fenceGrp);
      fenceObjects.current.set(fence.id, fenceGrp);
    });
  }, [fences, selectedFenceId]);

  // Update Dynamic 3D Entities & Motion Trails from live Targets
  useEffect(() => {
    if (!sceneRef.current) return;
    const scene = sceneRef.current;
    const now = Date.now();

    const currentTrackIds = new Set<string>();
    let closestBreach: { trackId: string; distance: number; ttf: number } | null = null;

    targets.forEach((target) => {
      currentTrackIds.add(target.track_id);
      const pos = project2DTo3D(target.bbox);
      const isThreat = target.threat_score >= 50;

      let speed = 1.8;
      let approachVelocity = 0.5;
      const prev = previousPositions.current.get(target.track_id);
      if (prev) {
        const dt = (now - prev.time) / 1000;
        if (dt > 0.05) {
          const distMoved = Math.hypot(pos.x - prev.x, pos.z - prev.z);
          speed = Math.min(distMoved / dt, 12.0);
        }
      }
      previousPositions.current.set(target.track_id, { x: pos.x, z: pos.z, time: now });

      let minFenceDist = Infinity;
      fences.forEach((f) => {
        const d = computeDistanceToSegment(pos.x, pos.z, f.p1.x, f.p1.z, f.p2.x, f.p2.z);
        if (d < minFenceDist) minFenceDist = d;
      });

      let ttf: number | null = null;
      if (minFenceDist < 40 && speed > 0.1) {
        approachVelocity = Math.max(speed * 0.7, 0.4);
        ttf = minFenceDist / approachVelocity;
        if ((ttf < 10 || minFenceDist < 5.0) && isThreat) {
          if (!closestBreach || minFenceDist < closestBreach.distance) {
            closestBreach = { trackId: target.track_id, distance: minFenceDist, ttf };
          }
        }
      }

      let history = trackHistories.current.get(target.track_id) || [];
      history.push({ x: pos.x, z: pos.z, time: now });
      history = history.filter((p) => now - p.time < 8000).slice(-25);
      trackHistories.current.set(target.track_id, history);

      if (history.length >= 2) {
        const points = history.map((p) => new THREE.Vector3(p.x, 0.08, p.z));
        let trailLine = trailLines.current.get(target.track_id);
        if (!trailLine) {
          const trailGeo = new THREE.BufferGeometry().setFromPoints(points);
          const trailMat = new THREE.LineBasicMaterial({
            color: isThreat ? 0xef4444 : 0x10b981,
            transparent: true,
            opacity: 0.6,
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

      let entityGrp = entityMeshes.current.get(target.track_id);
      const isPerson = target.object_type.toLowerCase() === 'person';
      const entityColor = isThreat ? 0xef4444 : 0x10b981;
      const isSelected = selectedTargetId === target.track_id;

      if (!entityGrp) {
        entityGrp = new THREE.Group();

        const ringGeo = new THREE.RingGeometry(0.6, 0.85, 24);
        const ringMat = new THREE.MeshBasicMaterial({
          color: entityColor,
          side: THREE.DoubleSide,
          transparent: true,
          opacity: 0.75,
        });
        const ringMesh = new THREE.Mesh(ringGeo, ringMat);
        ringMesh.rotation.x = -Math.PI / 2;
        ringMesh.position.y = 0.05;
        ringMesh.userData = { isPulseRing: true, phase: Math.random() * Math.PI };
        entityGrp.add(ringMesh);

        if (isPerson) {
          const bodyGeo = new THREE.CapsuleGeometry(0.35, 1.1, 4, 8);
          const bodyMat = new THREE.MeshStandardMaterial({
            color: entityColor,
            emissive: entityColor,
            emissiveIntensity: 0.4,
            metalness: 0.3,
            roughness: 0.4,
          });
          const bodyMesh = new THREE.Mesh(bodyGeo, bodyMat);
          bodyMesh.position.y = 1.0;
          entityGrp.add(bodyMesh);

          const headGeo = new THREE.SphereGeometry(0.24, 8, 8);
          const headMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
          const headMesh = new THREE.Mesh(headGeo, headMat);
          headMesh.position.y = 1.85;
          entityGrp.add(headMesh);
        } else {
          const vGeo = new THREE.BoxGeometry(1.6, 0.8, 2.8);
          const vMat = new THREE.MeshStandardMaterial({
            color: entityColor,
            emissive: entityColor,
            emissiveIntensity: 0.3,
            metalness: 0.6,
            roughness: 0.2,
          });
          const vMesh = new THREE.Mesh(vGeo, vMat);
          vMesh.position.y = 0.5;
          entityGrp.add(vMesh);
        }

        const pinGeo = new THREE.ConeGeometry(0.2, 0.5, 4);
        const pinMat = new THREE.MeshBasicMaterial({ color: isThreat ? 0xff4d4d : 0x34d399 });
        const pinMesh = new THREE.Mesh(pinGeo, pinMat);
        pinMesh.rotation.x = Math.PI;
        pinMesh.position.y = isPerson ? 2.4 : 1.6;
        entityGrp.add(pinMesh);

        entityGrp.position.set(pos.x, 0, pos.z);
        entityGrp.userData = { trackId: target.track_id, targetData: target };
        scene.add(entityGrp);
        entityMeshes.current.set(target.track_id, entityGrp);
      }

      desiredPositions.current.set(target.track_id, new THREE.Vector3(pos.x, 0, pos.z));

      if (history.length >= 2) {
        const lastP = history[history.length - 1];
        const prevP = history[history.length - 2];
        const dx = lastP.x - prevP.x;
        const dz = lastP.z - prevP.z;
        if (Math.hypot(dx, dz) > 0.05) {
          entityGrp.rotation.y = Math.atan2(dx, dz);
        }
      }

      entityGrp.scale.setScalar(isSelected ? 1.25 : 1.0);
    });

    entityMeshes.current.forEach((mesh, trackId) => {
      if (!currentTrackIds.has(trackId)) {
        scene.remove(mesh);
        entityMeshes.current.delete(trackId);
        desiredPositions.current.delete(trackId);
      }
    });

    trailLines.current.forEach((line, trackId) => {
      if (!currentTrackIds.has(trackId)) {
        scene.remove(line);
        line.geometry.dispose();
        trailLines.current.delete(trackId);
        trackHistories.current.delete(trackId);
        previousPositions.current.delete(trackId);
      }
    });

    setActiveBreachAlert(closestBreach);
  }, [targets, project2DTo3D, fences, selectedTargetId]);

  // Delete selected fence
  const handleDeleteSelectedFence = () => {
    if (!selectedFenceIdRef.current) return;
    setFences((prev) => prev.filter((f) => f.id !== selectedFenceIdRef.current));
    setSelectedFenceId(null);
  };

  // Switch View Presets (2D vs 3D)
  const applyViewPreset = (preset: '3d' | '2d') => {
    setViewPreset(preset);
    if (!cameraRef.current || !controlsRef.current) return;
    const cam = cameraRef.current;
    const ctrl = controlsRef.current;

    if (preset === '3d') {
      cam.position.set(0, 24, 32);
      ctrl.target.set(0, 0, 0);
    } else if (preset === '2d') {
      cam.position.set(0, 44, 0.01);
      ctrl.target.set(0, 0, 0);
    }
    ctrl.update();
  };

  return (
    <div className={`relative w-full h-full bg-black overflow-hidden select-none ${className}`}>
      {/* 3D WebGL Canvas Surface */}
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

      {/* Top Controls: Kept strictly 2D, 3D and Draw Fence (+ Delete if fence is selected) */}
      <div className="absolute top-4 right-5 flex items-center space-x-2 z-20">
        {/* 2D / 3D Mode Toggle */}
        <div className="bg-black/80 backdrop-blur-md rounded-full border border-white/10 p-1 flex items-center space-x-1 text-xs shadow-lg">
          <button
            type="button"
            onClick={() => applyViewPreset('2d')}
            className={`px-3.5 py-1 rounded-full font-medium transition cursor-pointer ${
              viewPreset === '2d'
                ? 'bg-white text-black font-semibold shadow'
                : 'text-neutral-400 hover:text-white'
            }`}
          >
            2D
          </button>
          <button
            type="button"
            onClick={() => applyViewPreset('3d')}
            className={`px-3.5 py-1 rounded-full font-medium transition cursor-pointer ${
              viewPreset === '3d'
                ? 'bg-white text-black font-semibold shadow'
                : 'text-neutral-400 hover:text-white'
            }`}
          >
            3D
          </button>
        </div>

        {/* Draw Virtual Fence Tool Button */}
        <button
          type="button"
          onClick={() => {
            setIsDrawingFence(!isDrawingFence);
            setDrawStep(0);
            setFencePointA(null);
            setSelectedFenceId(null);
            previewFenceGroup.current.clear();
          }}
          className={`px-4 py-1.5 rounded-full text-xs font-semibold transition cursor-pointer flex items-center space-x-1.5 shadow-lg ${
            isDrawingFence
              ? 'bg-cyan-400 text-black animate-pulse'
              : 'bg-white/10 hover:bg-white/20 text-white border border-white/10'
          }`}
        >
          <Edit3 className="w-3.5 h-3.5" />
          <span>{isDrawingFence ? (drawStep === 0 ? 'Click Post A' : 'Click Post B') : 'Draw Fence'}</span>
        </button>

        {/* Delete Selected Fence Button (Visible when a fence is selected) */}
        {selectedFenceId && (
          <button
            type="button"
            onClick={handleDeleteSelectedFence}
            className="px-3.5 py-1.5 rounded-full bg-rose-950/80 hover:bg-rose-900 border border-rose-500/60 text-rose-200 text-xs font-semibold transition cursor-pointer flex items-center space-x-1.5 shadow-lg animate-fade-in"
            title="Delete Selected Fence (or press Delete key)"
          >
            <Trash2 className="w-3.5 h-3.5 text-rose-400" />
            <span>Delete Fence</span>
          </button>
        )}
      </div>

      {/* Emergency Virtual Fence Breach Alert Banner */}
      {activeBreachAlert && (
        <div className="absolute top-16 left-1/2 -translate-x-1/2 bg-rose-950/80 border border-rose-500/60 backdrop-blur-md px-5 py-2 rounded-full text-xs text-rose-200 font-medium flex items-center space-x-2.5 shadow-2xl z-30 animate-bounce">
          <ShieldAlert className="w-4 h-4 text-rose-400 animate-pulse" />
          <span className="font-bold text-white">VIRTUAL FENCE PROXIMITY ALERT:</span>
          <span>Target {activeBreachAlert.trackId}</span>
          <span className="text-rose-300 font-mono">
            {activeBreachAlert.distance.toFixed(1)}m away • TTF: {activeBreachAlert.ttf.toFixed(0)}s
          </span>
        </div>
      )}

      {/* Floating Billboard Tooltip on Hover */}
      {hoveredTrack && (
        <div
          style={{
            position: 'absolute',
            left: `${hoveredTrack.screenX + 16}px`,
            top: `${hoveredTrack.screenY - 24}px`,
          }}
          className="pointer-events-none z-30 bg-black/90 backdrop-blur-md border border-white/20 rounded-lg p-2.5 text-xs text-white shadow-2xl min-w-44 space-y-1"
        >
          <div className="flex items-center justify-between border-b border-white/10 pb-1">
            <span className="font-bold font-mono text-cyan-400">{hoveredTrack.id}</span>
            <span className="text-[10px] uppercase text-neutral-400">{hoveredTrack.type}</span>
          </div>
          <div className="flex items-center justify-between text-[11px] font-mono">
            <span className="text-neutral-400">Threat Score:</span>
            <span className={`font-bold ${hoveredTrack.threat >= 50 ? 'text-rose-400' : 'text-emerald-400'}`}>
              {hoveredTrack.threat} PTS
            </span>
          </div>
          <div className="flex items-center justify-between text-[11px] font-mono">
            <span className="text-neutral-400">Fence Dist:</span>
            <span>{hoveredTrack.distanceToFence.toFixed(1)}m</span>
          </div>
          {hoveredTrack.ttf !== null && (
            <div className="flex items-center justify-between text-[11px] font-mono text-amber-300">
              <span>Time-To-Fence:</span>
              <span className="font-bold">{hoveredTrack.ttf}s</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
