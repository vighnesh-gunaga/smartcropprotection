import asyncio
import re
import threading

import cv2
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse

from app.services.background_detection_service import (
    DETECTION_SNAPSHOT_DIR,
    annotate_detections,
)


router = APIRouter()

_SAFE_SNAPSHOT_RE = re.compile(r"^[A-Za-z0-9_.-]+\.jpg$")


def draw_detections(frame, detections):
    """Draw YOLO wildlife detection boxes and labels on a camera frame."""
    return annotate_detections(frame, detections)


class _SharedFrameEncoder:
    """
    Caches the latest annotated JPEG frame keyed by (frame_id, detections_version)
    so multiple concurrent MJPEG clients share one annotate + encode pass.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._cache_key: tuple[int, int] | None = None
        self._cached_jpeg: bytes | None = None

    def get_encoded_jpeg(self, camera, detector) -> bytes | None:
        frame_info = getattr(camera, "get_latest_frame_info", None)
        if callable(frame_info):
            frame_id, _ = frame_info()
            if frame_id == 0:
                return None
            detections, det_version = detector.get_latest_detections_with_version()
            key = (frame_id, det_version)
            with self._lock:
                if self._cache_key == key and self._cached_jpeg is not None:
                    return self._cached_jpeg

        frame, frame_id, _ = camera.get_latest_frame_with_meta()
        if frame is None:
            return None

        detections, det_version = detector.get_latest_detections_with_version()
        key = (frame_id, det_version)

        with self._lock:
            if self._cache_key == key and self._cached_jpeg is not None:
                return self._cached_jpeg

        annotated = annotate_detections(frame, detections)
        success, encoded_frame = cv2.imencode(
            ".jpg",
            annotated,
            [int(cv2.IMWRITE_JPEG_QUALITY), 80],
        )
        if not success:
            return None

        jpeg_bytes = encoded_frame.tobytes()
        with self._lock:
            self._cache_key = key
            self._cached_jpeg = jpeg_bytes
        return jpeg_bytes


_frame_encoder = _SharedFrameEncoder()


async def camera_frame_generator(request: Request):
    camera = request.app.state.camera_service
    detector = request.app.state.background_detection_service
    last_sent_key = None

    while not await request.is_disconnected():
        if not camera.get_status()["running"]:
            break

        frame_info = getattr(camera, "get_latest_frame_info", None)
        if callable(frame_info):
            frame_id, _ = frame_info()
        else:
            _, frame_id, _ = camera.get_latest_frame_with_meta()
        _, det_version = detector.get_latest_detections_with_version()
        current_key = (frame_id, det_version)

        if frame_id == 0:
            await asyncio.sleep(0.05)
            continue

        if current_key == last_sent_key:
            await asyncio.sleep(0.03)
            continue

        jpeg_bytes = await asyncio.to_thread(
            _frame_encoder.get_encoded_jpeg,
            camera,
            detector,
        )

        if jpeg_bytes:
            last_sent_key = current_key
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n"
                + f"Content-Length: {len(jpeg_bytes)}\r\n\r\n".encode("ascii")
                + jpeg_bytes
                + b"\r\n"
            )

        await asyncio.sleep(0.03)


@router.get("/stream", summary="Live Annotated USB Camera Stream")
async def live_camera_stream(request: Request):
    camera = request.app.state.camera_service
    status = camera.get_status()
    if not status.get("running"):
        raise HTTPException(
            status_code=503,
            detail=status.get("error") or "Camera is offline.",
        )

    return StreamingResponse(
        camera_frame_generator(request),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/snapshot", summary="Latest Annotated Camera Snapshot")
async def live_camera_snapshot(request: Request):
    camera = request.app.state.camera_service
    detector = request.app.state.background_detection_service
    status = camera.get_status()
    if not status.get("running"):
        raise HTTPException(
            status_code=503,
            detail=status.get("error") or "Camera is offline.",
        )

    jpeg_bytes = await asyncio.to_thread(
        _frame_encoder.get_encoded_jpeg,
        camera,
        detector,
    )
    if not jpeg_bytes:
        raise HTTPException(
            status_code=503,
            detail="No camera frame available yet.",
        )

    return Response(
        content=jpeg_bytes,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


@router.get("/status", summary="Live Camera and AI Worker Status")
def live_monitoring_status(request: Request):
    return {
        "camera": request.app.state.camera_service.get_status(),
        "background_detection": request.app.state.background_detection_service.get_status(),
    }


@router.get("/snapshots/{filename}", summary="Saved Detection Snapshot Image")
def get_saved_detection_snapshot(filename: str):
    if not _SAFE_SNAPSHOT_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid snapshot filename.")

    target = (DETECTION_SNAPSHOT_DIR / filename).resolve()
    root = DETECTION_SNAPSHOT_DIR.resolve()
    if root not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail="Snapshot not found.")

    return FileResponse(target, media_type="image/jpeg")
