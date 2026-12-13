from collections import deque
from datetime import datetime, timezone
import logging
import threading
import time
from typing import Callable, Optional

import cv2

from app.core.config import settings


logger = logging.getLogger(__name__)


def _decode_fourcc(fourcc_value: float) -> str:
    """Decode an OpenCV numeric FOURCC value into a readable 4-char code."""
    code = int(fourcc_value)
    if code <= 0:
        return "UNKNOWN"
    chars = [chr((code >> (8 * i)) & 0xFF) for i in range(4)]
    decoded = "".join(c if 32 <= ord(c) <= 126 else "?" for c in chars)
    return decoded.strip() or "UNKNOWN"


def _default_capture_factory(camera_index: int, backend_id: int):
    return cv2.VideoCapture(camera_index, backend_id)


class CameraService:
    def __init__(
        self,
        camera_index: int | None = None,
        width: int | None = None,
        height: int | None = None,
        reconnect_interval: float | None = None,
        max_read_failures: int = 5,
        capture_factory: Optional[Callable[[int, int], object]] = None,
    ):
        self.camera_index = (
            settings.CAMERA_INDEX if camera_index is None else camera_index
        )
        self._requested_width = settings.CAMERA_WIDTH if width is None else width
        self._requested_height = settings.CAMERA_HEIGHT if height is None else height
        self._reconnect_interval = (
            settings.CAMERA_RECONNECT_INTERVAL_SECONDS
            if reconnect_interval is None
            else reconnect_interval
        )
        self._max_read_failures = max(1, int(max_read_failures))
        self._capture_factory = capture_factory or _default_capture_factory

        self.width: Optional[int] = None
        self.height: Optional[int] = None

        self._latest_frame = None
        self._frame_id = 0
        self._frames_captured = 0
        self._last_frame_at: Optional[str] = None
        self._frame_timestamps: deque[float] = deque(maxlen=60)

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._startup_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self._running = False
        self._status = "stopped"
        self._error: Optional[str] = None
        self._fps: Optional[float] = None
        self._reported_fps: Optional[float] = None
        self._fourcc: Optional[str] = None
        self._backend: Optional[str] = None
        self._reconnect_count = 0

    def start(self, raise_on_error: bool = False):
        if self._thread and self._thread.is_alive():
            return self.get_status()

        self._stop_event.clear()
        self._startup_event.clear()

        with self._lock:
            self._error = None
            self._status = "initializing"
            self._running = False
            self._frame_timestamps.clear()

        self._thread = threading.Thread(
            target=self._capture_loop,
            name="USB-Camera-Thread",
            daemon=True,
        )
        self._thread.start()

        if not self._startup_event.wait(timeout=30):
            with self._lock:
                self._error = "Camera startup timed out after 30 seconds."
                self._status = "disconnected"
            if raise_on_error:
                self.stop()
                raise RuntimeError(self._error)
            logger.warning(
                "Camera index %s initial startup timed out; continuing reconnect loop.",
                self.camera_index,
            )
            return self.get_status()

        with self._lock:
            running = self._running
            err = self._error

        if not running and raise_on_error:
            self.stop()
            raise RuntimeError(err or "Unable to start the camera.")

        return self.get_status()

    def _open_capture(self):
        """Attempt MSMF first, then DSHOW, releasing any failed capture objects."""
        backends = [
            (cv2.CAP_MSMF, "CAP_MSMF"),
            (cv2.CAP_DSHOW, "CAP_DSHOW"),
        ]
        errors = []

        for backend_id, backend_name in backends:
            candidate = None
            try:
                logger.info(
                    "Attempting to open camera index %s using %s...",
                    self.camera_index,
                    backend_name,
                )
                candidate = self._capture_factory(self.camera_index, backend_id)

                if not candidate.isOpened():
                    errors.append(f"{backend_name}: isOpened() returned False")
                    logger.warning(
                        "Camera index %s failed to open with %s.",
                        self.camera_index,
                        backend_name,
                    )
                    candidate.release()
                    continue

                try:
                    mjpg_fourcc = cv2.VideoWriter_fourcc(*"MJPG")
                    if not candidate.set(cv2.CAP_PROP_FOURCC, mjpg_fourcc):
                        logger.warning(
                            "Camera index %s (%s) did not report acceptance of MJPG FOURCC.",
                            self.camera_index,
                            backend_name,
                        )
                except Exception as exc:
                    logger.warning(
                        "Unable to configure MJPG FOURCC on camera index %s (%s): %s",
                        self.camera_index,
                        backend_name,
                        exc,
                    )

                try:
                    if not candidate.set(cv2.CAP_PROP_BUFFERSIZE, 1):
                        logger.debug(
                            "Camera index %s (%s) did not report support for CAP_PROP_BUFFERSIZE=1.",
                            self.camera_index,
                            backend_name,
                        )
                except Exception as exc:
                    logger.debug(
                        "Unable to set CAP_PROP_BUFFERSIZE=1 on camera index %s (%s): %s",
                        self.camera_index,
                        backend_name,
                        exc,
                    )

                candidate.set(cv2.CAP_PROP_FRAME_WIDTH, self._requested_width)
                candidate.set(cv2.CAP_PROP_FRAME_HEIGHT, self._requested_height)

                success, frame = candidate.read()
                if not success or frame is None or getattr(frame, "size", 1) == 0:
                    errors.append(f"{backend_name}: unable to read first frame")
                    logger.warning(
                        "Camera index %s opened with %s but failed to read first frame.",
                        self.camera_index,
                        backend_name,
                    )
                    candidate.release()
                    continue

                return candidate, backend_name, frame

            except Exception as exc:
                errors.append(f"{backend_name}: {exc}")
                logger.warning(
                    "Camera index %s initialization error with %s: %s",
                    self.camera_index,
                    backend_name,
                    exc,
                )
                if candidate is not None:
                    try:
                        candidate.release()
                    except Exception:
                        pass

        raise RuntimeError(
            f"External USB camera (index {self.camera_index}) is unavailable "
            f"({'; '.join(errors)}). Verify the external USB webcam is connected "
            f"and not in use by another application."
        )

    def _compute_capture_fps(self, now_mono: float) -> Optional[float]:
        self._frame_timestamps.append(now_mono)
        if len(self._frame_timestamps) < 2:
            return self._reported_fps
        elapsed = self._frame_timestamps[-1] - self._frame_timestamps[0]
        if elapsed <= 0:
            return self._reported_fps
        return round((len(self._frame_timestamps) - 1) / elapsed, 2)

    def _mark_offline(self, status: str, error: Optional[str]):
        with self._lock:
            self._latest_frame = None
            self._running = False
            self._status = status
            self._error = error
            self.width = None
            self.height = None
            self._fps = None
            self._reported_fps = None
            self._fourcc = None
            self._backend = None
            self._frame_timestamps.clear()

    def _capture_loop(self):
        has_connected_once = False

        try:
            while not self._stop_event.is_set():
                capture = None
                try:
                    capture, backend_name, frame = self._open_capture()

                    actual_height, actual_width = frame.shape[:2]
                    raw_fps = capture.get(cv2.CAP_PROP_FPS)
                    reported_fps = (
                        round(float(raw_fps), 2)
                        if raw_fps and raw_fps > 0
                        else None
                    )
                    actual_fourcc = _decode_fourcc(
                        capture.get(cv2.CAP_PROP_FOURCC)
                    )
                    now_mono = time.monotonic()
                    now_iso = datetime.now(timezone.utc).isoformat()

                    with self._lock:
                        self._latest_frame = frame
                        self._frame_id += 1
                        self._frames_captured += 1
                        self._last_frame_at = now_iso
                        self.width = actual_width
                        self.height = actual_height
                        self._reported_fps = reported_fps
                        self._fps = self._compute_capture_fps(now_mono)
                        self._fourcc = actual_fourcc
                        self._backend = backend_name
                        self._running = True
                        self._status = "online"
                        self._error = None
                        if has_connected_once:
                            self._reconnect_count += 1

                    has_connected_once = True
                    self._startup_event.set()

                    if (
                        actual_width != self._requested_width
                        or actual_height != self._requested_height
                    ):
                        logger.warning(
                            "Camera index %s accepted %sx%s instead of requested %sx%s.",
                            self.camera_index,
                            actual_width,
                            actual_height,
                            self._requested_width,
                            self._requested_height,
                        )

                    logger.info(
                        "Camera online (index=%s, backend=%s): actual=%sx%s (requested=%sx%s), reported_fps=%s, fourcc=%s",
                        self.camera_index,
                        backend_name,
                        actual_width,
                        actual_height,
                        self._requested_width,
                        self._requested_height,
                        reported_fps if reported_fps is not None else "unavailable",
                        actual_fourcc,
                    )

                    consecutive_failures = 0
                    while not self._stop_event.is_set():
                        success, frame = capture.read()

                        if not success or frame is None or getattr(frame, "size", 1) == 0:
                            consecutive_failures += 1
                            if consecutive_failures >= self._max_read_failures:
                                err_msg = (
                                    f"Camera index {self.camera_index} disconnected "
                                    f"after {consecutive_failures} consecutive read failures."
                                )
                                logger.error(err_msg)
                                self._mark_offline("disconnected", err_msg)
                                break
                            logger.warning(
                                "Camera frame capture failed (%s/%s).",
                                consecutive_failures,
                                self._max_read_failures,
                            )
                            self._stop_event.wait(0.05)
                            continue

                        consecutive_failures = 0
                        now_mono = time.monotonic()
                        now_iso = datetime.now(timezone.utc).isoformat()
                        frame_height, frame_width = frame.shape[:2]

                        with self._lock:
                            self._latest_frame = frame
                            self._frame_id += 1
                            self._frames_captured += 1
                            self._last_frame_at = now_iso
                            self.width = frame_width
                            self.height = frame_height
                            self._fps = self._compute_capture_fps(now_mono)

                except Exception as exc:
                    err_msg = str(exc)
                    log_fn = logger.warning if has_connected_once else logger.error
                    log_fn(
                        "Camera index %s unavailable: %s",
                        self.camera_index,
                        err_msg,
                    )
                    self._mark_offline("reconnecting", err_msg)
                    self._startup_event.set()

                finally:
                    if capture is not None:
                        try:
                            capture.release()
                        except Exception:
                            pass

                if not self._stop_event.is_set():
                    with self._lock:
                        if self._status == "disconnected":
                            self._status = "reconnecting"
                    self._stop_event.wait(self._reconnect_interval)

        finally:
            self._mark_offline("stopped", self._error if not self._stop_event.is_set() else None)
            self._startup_event.set()
            logger.info("Camera service stopped and resources released.")

    def get_latest_frame(self):
        with self._lock:
            if self._latest_frame is None:
                return None
            return self._latest_frame.copy()

    def get_latest_frame_with_meta(self):
        with self._lock:
            if self._latest_frame is None:
                return None, 0, None
            return self._latest_frame.copy(), self._frame_id, self._last_frame_at

    def get_latest_frame_info(self):
        with self._lock:
            if self._latest_frame is None:
                return 0, None
            return self._frame_id, self._last_frame_at

    def get_status(self):
        with self._lock:
            resolution_matched = (
                self.width == self._requested_width
                and self.height == self._requested_height
                if self.width is not None and self.height is not None
                else None
            )
            return {
                "running": self._running,
                "connected": self._running,
                "status": self._status,
                "camera_index": self.camera_index,
                "width": self.width,
                "height": self.height,
                "requested_width": self._requested_width,
                "requested_height": self._requested_height,
                "resolution_matched": resolution_matched,
                "fps": self._fps,
                "reported_fps": self._reported_fps,
                "fourcc": self._fourcc,
                "backend": self._backend,
                "frame_id": self._frame_id,
                "frames_captured": self._frames_captured,
                "last_frame_at": self._last_frame_at,
                "reconnect_count": self._reconnect_count,
                "error": self._error,
            }

    def stop(self):
        self._stop_event.set()

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=10)

            if self._thread.is_alive():
                logger.error("Camera thread did not stop within 10 seconds.")
            else:
                self._thread = None

        return self.get_status()


camera_service = CameraService()
