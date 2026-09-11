import React, { useEffect, useRef, useState, useCallback } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import {
  Edit3,
  Trash2,
  ShieldAlert,
  Radio,
  Compass,
  Layers,
  Eye,
  Check,
  AlertTriangle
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
  const [drawStep, setDrawStep] = useState<0 | 1 | 2>(0);
  const [fencePointA, setFencePointA] = useState<VirtualFencePoint | null>(null);
  const [selectedFenceId, setSelectedFenceId] = useState<string | null>(null);
  const [isHoveringFence, setIsHoveringFence] = useState<boolean>(false);
  const [viewPreset, setViewPreset] = useState<'3d' | '2d'>('3d');

  const [fences, setFences] = useState<VirtualFence[]>([
    {
      id: 'default-fence',
      p1: { x: -28, z: 8 },
      p2: { x: 28, z: 8 },
      name: 'Virtual Perimeter Barrier',
    },
  ]);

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

  const [activeBreachAlert, setActiveBreachAlert] = useState<{
    trackId: string;
    distance: number;
    ttf: number;
  } | null>(null);

  // Track histories for motion trails & persistence
  const trackHistories = useRef<Map<string, TrackHistoryPoint[]>>(new Map());
  const previousPositions = useRef<Map<string, { x: number; z: number; time: number }>>(new Map());
  const desiredPositions = useRef<Map<string, THREE.Vector3>>(new Map());
  const lastSeenMap = useRef<Map<string, number>>(new Map());
  const entityMeshes = useRef<Map<string, THREE.Group>>(new Map());
  const trailLines = useRef<Map<string, THREE.Line>>(new Map());
  const fenceObjects = useRef<Map<string, THREE.Group>>(new Map());
  const previewFenceGroup = useRef<THREE.Group>(new THREE.Group());
  const groundPlaneRef = useRef<THREE.Mesh | null>(null);
  const groundMathPlane = useRef(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0));
  const intersectPointRef = useRef(new THREE.Vector3());
  const raycaster = useRef(new THREE.Raycaster());
  const mouseVec = useRef(new THREE.Vector2());

  // Convert 2D Video Detection Bounding Box to 3D World Ground Coordinates
  const project2DTo3D = useCallback((bbox?: number[]): { x: number; z: number } => {
    let [x1, y1, x2, y2] = bbox && bbox.length >= 4 ? bbox : [640, 360, 680, 420];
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

    const u = (cx / W) * 2.0 - 1.0; // [-1.0, 1.0] from Left to Right
    const v = Math.max(0.02, Math.min(1.0, bottomY / H)); // [0.02, 1.0] from Horizon to Foreground

    // Perspective depth & lateral camera spread
    const z = -26 + v * 36.0; // Distant targets at -26, foreground targets at +10
    const spread = 14.0 + v * 20.0; // Frustum expands towards camera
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

  // Setup Three.js Scene, Controls & Environment
  useEffect(() => {
    if (!mountRef.current) return;
    const container = mountRef.current;
    const width = container.clientWidth || 800;
    const height = container.clientHeight || 600;

    // 1. Scene
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x02040a);
    scene.fog = new THREE.FogExp2(0x02040a, 0.012);
    sceneRef.current = scene;

    // 2. Camera: Positioned with tactical perspective matching CCTV angle
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 500);
    camera.position.set(0, 28, 30);
    camera.lookAt(0, 0, -4);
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
    controls.maxDistance = 140;
    controlsRef.current = controls;

    // 5. Tactical Lighting
    const ambientLight = new THREE.AmbientLight(0x1e293b, 2.5);
    scene.add(ambientLight);

    const dirLight = new THREE.DirectionalLight(0x38bdf8, 2.5);
    dirLight.position.set(20, 45, 20);
    dirLight.castShadow = true;
    scene.add(dirLight);

    const pointLight = new THREE.PointLight(0x0284c7, 2.0, 80);
    pointLight.position.set(0, 18, 0);
    scene.add(pointLight);

    // 6. Ground Tactical Grid & Road Markings
    const groundGeo = new THREE.PlaneGeometry(140, 140, 40, 40);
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
    const gridHelper = new THREE.GridHelper(140, 70, 0x0284c7, 0x0f172a);
    gridHelper.position.y = 0.01;
    scene.add(gridHelper);

    // Sub-grid fine lines
    const fineGrid = new THREE.GridHelper(140, 140, 0x0369a1, 0x080e1a);
    fineGrid.position.y = 0.005;
    scene.add(fineGrid);

    // Simulated Road intersection markings matching camera view
    const roadLineMat = new THREE.LineDashedMaterial({
      color: 0xeab308,
      dashSize: 2,
      gapSize: 1.5,
      opacity: 0.4,
      transparent: true,
    });
    const roadPoints = [
      new THREE.Vector3(-35, 0.02, 0),
      new THREE.Vector3(35, 0.02, 0),
    ];
    const roadGeo = new THREE.BufferGeometry().setFromPoints(roadPoints);
    const roadLine = new THREE.Line(roadGeo, roadLineMat);
    roadLine.computeLineDistances();
    scene.add(roadLine);

    // 7. Tactical Frustum of Surveillance Camera CAM-01
    const camOrigin = new THREE.Vector3(0, 10, -28);
    const frustumTarget = new THREE.Vector3(0, 0, 6);

    const poleGeo = new THREE.CylinderGeometry(0.25, 0.35, 10, 8);
    const poleMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.8, roughness: 0.2 });
    const pole = new THREE.Mesh(poleGeo, poleMat);
    pole.position.set(camOrigin.x, camOrigin.y / 2, camOrigin.z);
    scene.add(pole);

    const camHeadGeo = new THREE.BoxGeometry(1.0, 0.7, 1.4);
    const camHeadMat = new THREE.MeshStandardMaterial({ color: 0x0284c7, emissive: 0x0369a1, emissiveIntensity: 0.8 });
    const camHead = new THREE.Mesh(camHeadGeo, camHeadMat);
    camHead.position.copy(camOrigin);
    camHead.lookAt(frustumTarget);
    scene.add(camHead);

    const fHeight = 38;
    const fRadius = 26;
    const coneGeo = new THREE.ConeGeometry(fRadius, fHeight, 4, 1, true);
    const coneMat = new THREE.MeshBasicMaterial({
      color: 0x38bdf8,
      wireframe: true,
      transparent: true,
      opacity: 0.14,
    });
    const fCone = new THREE.Mesh(coneGeo, coneMat);
    fCone.position.set(camOrigin.x, camOrigin.y / 2, camOrigin.z + fHeight / 2);
    fCone.rotation.x = Math.PI / 2.6;
    scene.add(fCone);

    scene.add(previewFenceGroup.current);

    // 8. Animation Loop with smooth 60 FPS physics interpolation
    let clock = new THREE.Clock();
    const animate = () => {
      animFrameRef.current = requestAnimationFrame(animate);
      const time = clock.getElapsedTime();

      scene.traverse((obj) => {
        if (obj.userData?.isFenceLaser) {
          const mat = obj as THREE.Mesh;
          if (mat.material && 'opacity' in mat.material) {
            const isSel = obj.userData?.isSelected;
            (mat.material as THREE.Material).opacity = (isSel ? 0.75 : 0.45) + Math.sin(time * 6) * 0.15;
          }
        }
        if (obj.userData?.isPulseRing) {
          const s = 1.0 + Math.sin(time * 5 + (obj.userData.phase || 0)) * 0.25;
          obj.scale.set(s, 1, s);
        }
        if (obj.userData?.isHeadlight) {
          const hMesh = obj as THREE.Mesh;
          if (hMesh.material && 'opacity' in hMesh.material) {
            (hMesh.material as THREE.Material).opacity = 0.35 + Math.sin(time * 4) * 0.05;
          }
        }
      });

      // Smooth 60 FPS continuous vehicle & person synchronization with video tracking
      desiredPositions.current.forEach((targetPos, trackId) => {
        const mesh = entityMeshes.current.get(trackId);
        if (mesh) {
          mesh.position.lerp(targetPos, 0.22);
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
    window.addEventListener('resize', handleResize);

    // 10. Mouse Move Listener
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

          const postGeo = new THREE.CylinderGeometry(0.2, 0.25, 3.2, 8);
          const postMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.8 });

          const post1 = new THREE.Mesh(postGeo, postMat);
          post1.position.set(p1.x, 1.6, p1.z);
          previewFenceGroup.current.add(post1);

          const post2 = new THREE.Mesh(postGeo, postMat);
          post2.position.set(p2.x, 1.6, p2.z);
          previewFenceGroup.current.add(post2);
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

      // C. Hovering over 3D tracked entity (Person or Car)
      if (mountRef.current && cameraRef.current && !isDrawingFenceRef.current && !draggingFence.current) {
        const rect = mountRef.current.getBoundingClientRect();
        const mouseNorm = new THREE.Vector2(
          ((e.clientX - rect.left) / rect.width) * 2 - 1,
          -(((e.clientY - rect.top) / rect.height) * 2 - 1)
        );
        raycaster.current.setFromCamera(mouseNorm, cameraRef.current);

        const meshesArray = Array.from(entityMeshes.current.values());
        const entityHits = raycaster.current.intersectObjects(meshesArray, true);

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

    // 11. Mouse Down Handler
    const onPointerDown = (e: MouseEvent) => {
      if (e.button !== 0) return;
      const gPt = getGroundPoint(e);
      if (!gPt) return;

      // Handle Fence Drawing Step 0 -> Step 1 -> Step 2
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

      // Raycast against existing Virtual Fences for Selection & Dragging
      if (mountRef.current && cameraRef.current) {
        const rect = mountRef.current.getBoundingClientRect();
        const mouseNorm = new THREE.Vector2(
          ((e.clientX - rect.left) / rect.width) * 2 - 1,
          -(((e.clientY - rect.top) / rect.height) * 2 - 1)
        );
        raycaster.current.setFromCamera(mouseNorm, cameraRef.current);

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
          // Deselect fence if clicked empty ground
          setSelectedFenceId(null);
        }
      }
    };

    // 12. Mouse Up Handler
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
      container.removeEventListener('pointermove', onPointerMove);
      container.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointerup', onPointerUp);
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
      renderer.dispose();
    };
  }, [getGroundPoint]);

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

      // 1. Collider Box for raycasting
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

      // 2. Ground Glow Strip under Fence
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

      // 3. Vertical Barrier Posts with Pulsating LEDs
      for (let i = 0; i < numPosts; i++) {
        const t = i / (numPosts - 1);
        const postPos = new THREE.Vector3().lerpVectors(p1, p2, t);
        const isEndPost = i === 0 || i === numPosts - 1;

        const postGeo = new THREE.CylinderGeometry(
          isEndPost ? 0.22 : 0.12,
          isEndPost ? 0.28 : 0.15,
          3.2,
          12
        );
        const postMat = new THREE.MeshStandardMaterial({
          color: isSelected ? 0x0284c7 : 0x475569,
          metalness: 0.8,
          roughness: 0.2,
        });
        const postMesh = new THREE.Mesh(postGeo, postMat);
        postMesh.position.set(postPos.x, 1.6, postPos.z);
        fenceGrp.add(postMesh);

        // Pulsating LED beacon on top of post
        const beaconGeo = new THREE.SphereGeometry(isEndPost ? 0.28 : 0.18, 12, 12);
        const beaconMat = new THREE.MeshBasicMaterial({
          color: isSelected ? 0x38bdf8 : 0xff3333,
        });
        const beacon = new THREE.Mesh(beaconGeo, beaconMat);
        beacon.position.set(postPos.x, 3.3, postPos.z);
        fenceGrp.add(beacon);
      }

      // 4. Glowing Neon Laser Plane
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

  // Update Dynamic 3D Entities (Cars/Persons), Continuous Paths, & Headlight Beams from live Video Targets
  useEffect(() => {
    if (!sceneRef.current) return;
    const scene = sceneRef.current;
    const now = Date.now();

    const currentTrackIds = new Set<string>();
    let closestBreach: { trackId: string; distance: number; ttf: number } | null = null;

    targets.forEach((target) => {
      currentTrackIds.add(target.track_id);
      lastSeenMap.current.set(target.track_id, now);
      const pos = project2DTo3D(target.bbox);
      const isThreat = (target.threat_score || 0) >= 50;

      let speed = 2.4;
      let approachVelocity = 0.6;
      const prev = previousPositions.current.get(target.track_id);
      if (prev) {
        const dt = (now - prev.time) / 1000;
        if (dt > 0.05) {
          const distMoved = Math.hypot(pos.x - prev.x, pos.z - prev.z);
          speed = Math.min(distMoved / dt, 18.0);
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
        approachVelocity = Math.max(speed * 0.7, 0.5);
        ttf = minFenceDist / approachVelocity;
        if ((ttf < 10 || minFenceDist < 5.0) && isThreat) {
          if (!closestBreach || minFenceDist < closestBreach.distance) {
            closestBreach = { trackId: target.track_id, distance: minFenceDist, ttf };
          }
        }
      }

      // Record continuous path history
      let history = trackHistories.current.get(target.track_id) || [];
      const lastPoint = history[history.length - 1];
      if (!lastPoint || Math.hypot(pos.x - lastPoint.x, pos.z - lastPoint.z) > 0.15 || now - lastPoint.time > 150) {
        history.push({ x: pos.x, z: pos.z, time: now });
      }
      // Retain trajectory history for up to 12 seconds
      history = history.filter((p) => now - p.time < 12000).slice(-40);
      trackHistories.current.set(target.track_id, history);

      // Render glowing continuous motion trail line on the ground
      if (history.length >= 2) {
        const points = history.map((p) => new THREE.Vector3(p.x, 0.08, p.z));
        let trailLine = trailLines.current.get(target.track_id);
        if (!trailLine) {
          const trailGeo = new THREE.BufferGeometry().setFromPoints(points);
          const trailMat = new THREE.LineBasicMaterial({
            color: isThreat ? 0xef4444 : 0x10b981,
            transparent: true,
            opacity: 0.8,
            linewidth: 3,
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

      // Build or update 3D Avatar (Cyber Vehicle / Humanoid)
      let entityGrp = entityMeshes.current.get(target.track_id);
      const isPerson = (target.object_type || '').toLowerCase() === 'person';
      const entityColor = isThreat ? 0xef4444 : 0x10b981;
      const isSelected = selectedTargetId === target.track_id;

      if (!entityGrp) {
        entityGrp = new THREE.Group();

        // A. Pulsing Ground Underglow Beacon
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
        ringMesh.userData = { isPulseRing: true, phase: Math.random() * Math.PI };
        entityGrp.add(ringMesh);

        if (isPerson) {
          // Sleek Humanoid Model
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
          // Sleek Cyber Vehicle Model with Headlight Beams
          const carBodyGrp = new THREE.Group();

          // Main Chassis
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

          // Cabin / Windshield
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

          // Glowing Forward Headlights Projector Beams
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
          leftBeam.userData = { isHeadlight: true };
          carBodyGrp.add(leftBeam);

          const rightBeam = new THREE.Mesh(lightBeamGeo, lightBeamMat);
          rightBeam.rotation.x = Math.PI / 2;
          rightBeam.position.set(0.8, 0.4, 4.2);
          rightBeam.userData = { isHeadlight: true };
          carBodyGrp.add(rightBeam);

          // Rear Red Tail Lights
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

        // Overhead Tactical Pin Marker
        const pinGeo = new THREE.ConeGeometry(0.25, 0.6, 4);
        const pinMat = new THREE.MeshBasicMaterial({ color: isThreat ? 0xff4d4d : 0x34d399 });
        const pinMesh = new THREE.Mesh(pinGeo, pinMat);
        pinMesh.rotation.x = Math.PI;
        pinMesh.position.y = isPerson ? 2.6 : 2.2;
        entityGrp.add(pinMesh);

        entityGrp.position.set(pos.x, 0, pos.z);
        entityGrp.userData = { trackId: target.track_id, targetData: target };
        scene.add(entityGrp);
        entityMeshes.current.set(target.track_id, entityGrp);
      }

      desiredPositions.current.set(target.track_id, new THREE.Vector3(pos.x, 0, pos.z));
      entityGrp.userData.targetData = target;

      // Automatically align heading rotation in 3D to match trajectory motion
      if (history.length >= 2) {
        const lastP = history[history.length - 1];
        const prevP = history[history.length - 2];
        const dx = lastP.x - prevP.x;
        const dz = lastP.z - prevP.z;
        if (Math.hypot(dx, dz) > 0.05) {
          entityGrp.rotation.y = Math.atan2(dx, dz);
        }
      }

      entityGrp.scale.setScalar(isSelected ? 1.3 : 1.0);
    });

    // Graceful Track Expiration: Keep tracks alive for up to 3.5s to avoid flickering
    entityMeshes.current.forEach((mesh, trackId) => {
      const lastSeen = lastSeenMap.current.get(trackId) || 0;
      if (now - lastSeen > 3500 && !currentTrackIds.has(trackId)) {
        scene.remove(mesh);
        entityMeshes.current.delete(trackId);
        desiredPositions.current.delete(trackId);
        lastSeenMap.current.delete(trackId);
      }
    });

    trailLines.current.forEach((line, trackId) => {
      const lastSeen = lastSeenMap.current.get(trackId) || 0;
      if (now - lastSeen > 3500 && !currentTrackIds.has(trackId)) {
        scene.remove(line);
        line.geometry.dispose();
        trailLines.current.delete(trackId);
        trackHistories.current.delete(trackId);
        previousPositions.current.delete(trackId);
      }
    });

    setActiveBreachAlert(closestBreach);
  }, [targets, project2DTo3D, fences, selectedTargetId]);

  // Switch View Presets (2D vs 3D)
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

      {/* Top HUD Controls: 2D/3D Mode & Draw Fence */}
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
            2D Top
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
            3D Tactical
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
          }}
          className={`px-4 py-1.5 rounded-full text-xs font-semibold transition cursor-pointer flex items-center space-x-2 shadow-lg ${
            isDrawingFence
              ? 'bg-sky-500 text-white animate-pulse'
              : 'bg-black/80 backdrop-blur-md text-white border border-white/10 hover:bg-white/10'
          }`}
        >
          <Edit3 className="w-3.5 h-3.5" />
          <span>{isDrawingFence ? (drawStep === 0 ? 'Click Start Post' : 'Click End Post') : 'Draw Fence'}</span>
        </button>

        {/* Delete Selected Fence Button */}
        {selectedFenceId && (
          <button
            type="button"
            onClick={() => {
              setFences((prev) => prev.filter((f) => f.id !== selectedFenceId));
              setSelectedFenceId(null);
            }}
            className="p-1.5 rounded-full bg-rose-500/80 hover:bg-rose-600 text-white transition cursor-pointer shadow-lg"
            title="Delete Selected Fence"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        )}
      </div>

      {/* Drawing Mode Helper Banner */}
      {isDrawingFence && (
        <div className="absolute top-16 left-1/2 -translate-x-1/2 bg-sky-950/90 border border-sky-400/40 text-sky-200 px-4 py-2 rounded-xl text-xs font-medium backdrop-blur-md shadow-2xl flex items-center space-x-2.5 z-20 animate-fade-in">
          <Edit3 className="w-4 h-4 text-sky-400 animate-spin" />
          <span>
            {drawStep === 0
              ? 'Step 1: Click anywhere on the 3D ground grid to place the Start Post'
              : 'Step 2: Move mouse and click to place the End Post'}
          </span>
        </div>
      )}

      {/* Active Breach Warning Banner */}
      {activeBreachAlert && (
        <div className="absolute top-4 left-5 bg-rose-950/90 border border-rose-500/80 text-rose-200 px-4 py-2 rounded-xl text-xs font-bold backdrop-blur-md shadow-2xl flex items-center space-x-2.5 z-20 animate-pulse">
          <AlertTriangle className="w-4 h-4 text-rose-400" />
          <span>
            PERIMETER BREACH ALERT: Track {activeBreachAlert.trackId} is {activeBreachAlert.distance.toFixed(1)}m from Fence (TTF: {activeBreachAlert.ttf.toFixed(0)}s)
          </span>
        </div>
      )}

      {/* Hovered Target HUD Card */}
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

      {/* Bottom Live Synchronized Target Count HUD */}
      <div className="absolute bottom-4 left-5 bg-black/70 backdrop-blur-md px-3.5 py-1.5 rounded-lg border border-white/10 text-[11px] font-mono text-neutral-300 flex items-center space-x-2 z-20">
        <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
        <span>3D Ground Synchronization: {targets.length} Target(s) Active</span>
      </div>
    </div>
  );
};
