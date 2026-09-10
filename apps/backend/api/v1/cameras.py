import asyncio
import os
import cv2
import time
import shutil
import re
import threading
import numpy as np
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Path, status, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from apps.backend.api.deps import get_db, verify_api_key, verify_read_api_key
from apps.backend.database.session import AsyncSessionLocal
from apps.backend.schemas.camera import CameraCreate, CameraUpdate, CameraResponse, CameraDetailResponse
from apps.backend.schemas.health import (
    CameraHealthCreate,
    CameraHealthResponse,
    CameraHealthSummaryResponse,
)
from apps.backend.services.camera_service import camera_service

router = APIRouter()


def _generate_standby_frame(camera_id: str, message: str = "STREAM CONNECTING...") -> bytes:
    """Generate clean formal standby frame."""
    img = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.putText(img, f"IBVAP FEED: {camera_id}", (40, 230), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180, 180, 180), 1, cv2.LINE_AA)
    cv2.putText(img, message or "ACQUIRING SIGNAL...", (40, 260), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (120, 120, 120), 1, cv2.LINE_AA)
    _, buffer = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return buffer.tobytes()


@router.post("/upload", summary="Upload a surveillance video file for playback and analysis")
async def upload_video(file: UploadFile = File(...)):
    """Upload an MP4 / AVI / MKV surveillance video file to the server data/videos directory."""
    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="No video file provided.")
    
    os.makedirs("data/videos", exist_ok=True)
    clean_name = re.sub(r'[^a-zA-Z0-9_.-]', '_', file.filename)
    dest_path = os.path.join("data", "videos", clean_name)
    
    with open(dest_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    source_url = f"data/videos/{clean_name}".replace("\\", "/")
    return {
        "success": True,
        "source": source_url,
        "filename": clean_name,
        "message": f"Successfully uploaded '{clean_name}'. Ready for surveillance playback."
    }


@router.post("/probe", summary="Test RTSP stream or webcam connection")
async def probe_stream(payload: dict):
    """Actively test if an RTSP URL or camera device is reachable and delivering frames."""
    source = payload.get("source", "")
    if source is None or not str(source).strip():
        return {"connected": False, "error": "No stream source provided."}

    def _test_connect():
        cap = _open_video_capture(str(source).strip())
        if not cap or not cap.isOpened():
            return {
                "connected": False,
                "error": f"Cannot connect to '{source}'. Ensure the device/server is online and reachable."
            }
        ret, frame = cap.read()
        cap.release()
        if ret and frame is not None:
            h, w = frame.shape[:2]
            return {
                "connected": True,
                "resolution": f"{w}x{h}",
                "message": f"Successfully connected! Receiving video ({w}x{h})."
            }
        return {
            "connected": False,
            "error": f"Connected to '{source}' but no video frames could be decoded."
        }

    try:
        return await asyncio.wait_for(asyncio.to_thread(_test_connect), timeout=10.0)
    except asyncio.TimeoutError:
        return {
            "connected": False,
            "error": f"Connection to '{source}' timed out (10s). The stream server or video host is taking too long to respond."
        }


@router.get("", response_model=List[CameraResponse], summary="List cameras")
async def list_cameras(
    status: Optional[str] = Query(None, description="Filter by camera status (online, offline, degraded)"),
    enabled: Optional[bool] = Query(None, description="Filter by enabled state"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve all registered camera nodes with their latest telemetry snapshots."""
    return await camera_service.list_cameras(db, status=status, enabled=enabled)


@router.get("/{camera_id}", response_model=CameraDetailResponse, summary="Get camera details")
async def get_camera(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Retrieve camera metadata, associated zones, fence geometry, and live status."""
    return await camera_service.get_camera_by_id(db, camera_id)


@router.post("", response_model=CameraResponse, status_code=status.HTTP_201_CREATED, summary="Create camera")
async def create_camera(
    cam_in: CameraCreate,
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Register a new camera edge node / RTSP stream into the platform."""
    return await camera_service.create_camera(db, cam_in)


@router.patch("/{camera_id}", response_model=CameraResponse, summary="Update camera")
@router.put("/{camera_id}", response_model=CameraResponse, summary="Update camera")
async def update_camera(
    cam_up: CameraUpdate,
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Update camera configuration, RTSP source URL, or enabled status."""
    return await camera_service.update_camera(db, camera_id, cam_up)


@router.delete("/{camera_id}", status_code=status.HTTP_200_OK, summary="Delete camera")
async def delete_camera(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Remove a camera node from the platform."""
    await camera_service.delete_camera(db, camera_id)
    return {"message": f"Camera {camera_id} successfully deleted."}


_streamer_pool: dict[str, "LowLatencyStreamer"] = {}
_streamer_pool_lock = threading.Lock()


def get_or_create_streamer(camera_id: str, source_str: str) -> "LowLatencyStreamer":
    """Get active persistent streamer or create one for the given source."""
    clean = str(source_str).strip()
    cam = str(camera_id).strip()
    with _streamer_pool_lock:
        if cam in _streamer_pool and _streamer_pool[cam].running and _streamer_pool[cam].source == clean:
            return _streamer_pool[cam]
        if clean in _streamer_pool and _streamer_pool[clean].running:
            st = _streamer_pool[clean]
            _streamer_pool[cam] = st
            return st
        st = LowLatencyStreamer(clean)
        _streamer_pool[clean] = st
        _streamer_pool[cam] = st
        return st


def find_streamer(camera_id: str, source_str: Optional[str] = None) -> Optional["LowLatencyStreamer"]:
    cam = str(camera_id).strip()
    with _streamer_pool_lock:
        if cam in _streamer_pool and _streamer_pool[cam].running:
            return _streamer_pool[cam]
        if source_str:
            clean = str(source_str).strip()
            if clean in _streamer_pool and _streamer_pool[clean].running:
                return _streamer_pool[clean]
        for st in _streamer_pool.values():
            if st.running:
                return st
        return None


class LowLatencyStreamer:
    """Zero-lag threaded frame grabber with persistent position, pause, resume, and step capabilities."""
    def __init__(self, source_str: str):
        self.source = str(source_str).strip()
        self.cap = None
        self.latest_frame = None
        self.latest_jpeg = None
        self.lock = threading.Lock()
        self.running = True
        self.is_paused = False
        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def _open_cap(self):
        try:
            src = self.source
            if src.isdigit():
                idx = int(src)
                cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
                if not cap or not cap.isOpened():
                    cap = cv2.VideoCapture(idx)
                if cap and cap.isOpened():
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                return cap
            elif src.startswith(("rtsp://", "rtsps://")):
                os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
                    "rtsp_transport;tcp|fflags;nobuffer|flags;low_delay|max_delay;0|timeout;8000000|analyzeduration;1000000|probesize;32768"
                )
                cap = cv2.VideoCapture(src, cv2.CAP_FFMPEG)
                if not cap or not cap.isOpened():
                    cap = cv2.VideoCapture(src)
                if cap and cap.isOpened():
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                return cap
            elif src.startswith(("http://", "https://")):
                os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
                    "timeout;8000000|user_agent;Mozilla/5.0 (Windows NT 10.0; Win64; x64)|fflags;nobuffer|flags;low_delay|analyzeduration;1000000|probesize;32768"
                )
                cap = cv2.VideoCapture(src, cv2.CAP_FFMPEG)
                if not cap or not cap.isOpened():
                    cap = cv2.VideoCapture(src)
                return cap
            else:
                if "OPENCV_FFMPEG_CAPTURE_OPTIONS" in os.environ:
                    del os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"]
                abs_path = os.path.abspath(src)
                cap = cv2.VideoCapture(abs_path)
                if not cap or not cap.isOpened():
                    cap = cv2.VideoCapture(src)
                return cap
        except Exception:
            return None

    def _encode_jpeg(self, frame) -> Optional[bytes]:
        if frame is None:
            return None
        h, w = frame.shape[:2]
        if w > 1920:
            scale = 1920 / w
            frame = cv2.resize(frame, (1920, int(h * scale)), interpolation=cv2.INTER_AREA)
        encode_params = [cv2.IMWRITE_JPEG_QUALITY, 75]
        ret, buf = cv2.imencode(".jpg", frame, encode_params)
        return buf.tobytes() if ret else None

    def _worker(self):
        self.cap = self._open_cap()
        is_file = not self.source.isdigit() and not self.source.startswith(("rtsp://", "rtsps://"))

        while self.running:
            if self.is_paused:
                time.sleep(0.04)
                continue

            if not self.cap or not self.cap.isOpened():
                time.sleep(0.5)
                if self.running and not self.is_paused:
                    self.cap = self._open_cap()
                continue

            ret, frame = self.cap.read()
            if ret and frame is not None:
                jpeg_bytes = self._encode_jpeg(frame)
                with self.lock:
                    self.latest_frame = frame
                    if jpeg_bytes:
                        self.latest_jpeg = jpeg_bytes
                if is_file:
                    time.sleep(0.033)  # ~30 FPS pacing for video files
            else:
                if is_file:
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ret2, frame2 = self.cap.read()
                    if not ret2 or frame2 is None:
                        try:
                            self.cap.release()
                        except Exception:
                            pass
                        self.cap = self._open_cap()
                    else:
                        jpeg_bytes = self._encode_jpeg(frame2)
                        with self.lock:
                            self.latest_frame = frame2
                            if jpeg_bytes:
                                self.latest_jpeg = jpeg_bytes
                    time.sleep(0.01)
                else:
                    try:
                        self.cap.release()
                    except Exception:
                        pass
                    self.cap = None
                    time.sleep(0.5)

    def pause(self):
        self.is_paused = True

    def resume(self):
        self.is_paused = False

    def restart(self):
        self.is_paused = False
        if self.cap and self.cap.isOpened():
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        else:
            self.cap = self._open_cap()

    def step(self):
        if not self.cap or not self.cap.isOpened():
            self.cap = self._open_cap()
        if self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret and frame is not None:
                jpeg_bytes = self._encode_jpeg(frame)
                with self.lock:
                    self.latest_frame = frame
                    if jpeg_bytes:
                        self.latest_jpeg = jpeg_bytes

    def get_latest_jpeg(self) -> Optional[bytes]:
        with self.lock:
            return self.latest_jpeg

    def stop(self):
        self.running = False
        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass


def _open_video_capture(source_str: str):
    """Safely open VideoCapture across Windows webcams, RTSP streams, and files."""
    try:
        src = str(source_str).strip()
        if src.isdigit():
            idx = int(src)
            cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
            if not cap or not cap.isOpened():
                cap = cv2.VideoCapture(idx)
            if cap and cap.isOpened():
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            return cap
        elif src.startswith(("rtsp://", "rtsps://")):
            os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
                "rtsp_transport;tcp|fflags;nobuffer|flags;low_delay|max_delay;0|timeout;8000000|analyzeduration;1000000|probesize;32768"
            )
            cap = cv2.VideoCapture(src, cv2.CAP_FFMPEG)
            if not cap or not cap.isOpened():
                cap = cv2.VideoCapture(src)
            if cap and cap.isOpened():
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            return cap
        elif src.startswith(("http://", "https://")):
            os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
                "timeout;8000000|user_agent;Mozilla/5.0 (Windows NT 10.0; Win64; x64)|fflags;nobuffer|flags;low_delay|analyzeduration;1000000|probesize;32768"
            )
            cap = cv2.VideoCapture(src, cv2.CAP_FFMPEG)
            if not cap or not cap.isOpened():
                cap = cv2.VideoCapture(src)
            return cap
        else:
            if "OPENCV_FFMPEG_CAPTURE_OPTIONS" in os.environ:
                del os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"]
            abs_path = os.path.abspath(src)
            cap = cv2.VideoCapture(abs_path)
            if not cap or not cap.isOpened():
                cap = cv2.VideoCapture(src)
            return cap
    except Exception:
        return None


@router.post("/{camera_id}/pause", summary="Pause video stream playback")
async def pause_stream(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    source: Optional[str] = Query(None),
):
    """Pause live frame advancement at current position."""
    st = find_streamer(camera_id, source)
    if st:
        st.pause()
        return {"status": "paused", "camera_id": camera_id}
    return {"status": "not_found", "camera_id": camera_id}


@router.post("/{camera_id}/resume", summary="Resume video stream playback")
async def resume_stream(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    source: Optional[str] = Query(None),
):
    """Resume live frame advancement from exact paused frame."""
    st = find_streamer(camera_id, source)
    if st:
        st.resume()
        return {"status": "resumed", "camera_id": camera_id}
    return {"status": "not_found", "camera_id": camera_id}


@router.post("/{camera_id}/restart", summary="Restart video stream playback from frame 0")
async def restart_stream(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    source: Optional[str] = Query(None),
):
    """Reset stream playback to beginning."""
    st = find_streamer(camera_id, source)
    if st:
        st.restart()
        return {"status": "restarted", "camera_id": camera_id}
    return {"status": "not_found", "camera_id": camera_id}


@router.post("/{camera_id}/step", summary="Step forward one frame in paused stream")
async def step_stream(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    source: Optional[str] = Query(None),
):
    """Advance exactly one frame forward while remaining paused."""
    st = find_streamer(camera_id, source)
    if st:
        st.step()
        return {"status": "stepped", "camera_id": camera_id}
    return {"status": "not_found", "camera_id": camera_id}


@router.get("/{camera_id}/stream", summary="Live MJPEG video stream")
async def stream_camera(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    source: Optional[str] = Query(None, description="Direct RTSP URL or device index override"),
):
    """Continuous ultra-low-latency real-time MJPEG live stream of camera feed for Dashboard."""
    stream_source = source
    if not stream_source:
        try:
            async with AsyncSessionLocal() as db:
                cam_detail = await camera_service.get_camera_by_id(db, camera_id)
                stream_source = cam_detail.source
        except Exception:
            stream_source = None

    if not stream_source and os.path.exists("configs/cameras.yaml"):
        try:
            import yaml
            with open("configs/cameras.yaml", "r") as f:
                cdata = yaml.safe_load(f) or {}
            for c in cdata.get("cameras", []):
                if c.get("camera_id") == camera_id:
                    stream_source = c.get("source")
                    break
        except Exception:
            pass

    async def _frame_stream():
        streamer = None
        if stream_source is not None and str(stream_source).strip():
            streamer = get_or_create_streamer(camera_id, str(stream_source))

        while True:
            frame_bytes = None
            if streamer:
                frame_bytes = await asyncio.to_thread(streamer.get_latest_jpeg)

            if frame_bytes is None:
                frame_bytes = _generate_standby_frame(camera_id)

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )
            await asyncio.sleep(0.033)

    return StreamingResponse(
        _frame_stream(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
            "Access-Control-Allow-Origin": "*",
        }
    )


@router.get("/{camera_id}/snapshot", summary="Instant JPEG snapshot")
async def snapshot_camera(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    source: Optional[str] = Query(None),
):
    """Retrieve instant high-resolution snapshot from camera."""
    st = find_streamer(camera_id, source)
    if st:
        jpeg = st.get_latest_jpeg()
        if jpeg:
            return Response(
                content=jpeg,
                media_type="image/jpeg",
                headers={
                    "Cache-Control": "no-cache, no-store, must-revalidate",
                    "Access-Control-Allow-Origin": "*",
                }
            )

    source_url = source
    if not source_url:
        try:
            async with AsyncSessionLocal() as db:
                cam_detail = await camera_service.get_camera_by_id(db, camera_id)
                source_url = cam_detail.source
        except Exception:
            pass

    if source_url:
        try:
            cap = _open_video_capture(str(source_url))
            if cap and cap.isOpened():
                ret, frame = cap.read()
                cap.release()
                if ret and frame is not None:
                    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    return Response(
                        content=buf.tobytes(),
                        media_type="image/jpeg",
                        headers={
                            "Cache-Control": "no-cache, no-store, must-revalidate",
                            "Access-Control-Allow-Origin": "*",
                        }
                    )
        except Exception:
            pass

    fallback_bytes = _generate_standby_frame(camera_id, "SNAPSHOT CAPTURED")
    return Response(
        content=fallback_bytes,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Access-Control-Allow-Origin": "*",
        }
    )


@router.get("/{camera_id}/health", response_model=CameraHealthSummaryResponse, summary="Get camera health summary")
async def get_camera_health(
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    window: str = Query("15m", description="Time window for aggregation e.g. 15m, 1h, 24h"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Calculate aggregated uptime percentage, average FPS, and dropped frames."""
    return await camera_service.get_health_summary(db, camera_id, window=window)


@router.post(
    "/{camera_id}/health",
    response_model=CameraHealthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record camera health telemetry"
)
async def record_camera_health(
    health_in: CameraHealthCreate,
    camera_id: str = Path(..., pattern=r"^CAM-[a-zA-Z0-9_-]+$"),
    db: AsyncSession = Depends(get_db),
    _auth: Optional[str] = Depends(verify_read_api_key),
):
    """Record live camera health metrics, update hot Redis cache, and persist historical record."""
    return await camera_service.record_health(db, camera_id, health_in)
