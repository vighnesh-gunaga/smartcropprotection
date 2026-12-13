"""
Unit Tests for External USB Camera Selection (Index 1 @ 1280x720) and Live Streaming.
Uses a mock capture factory so no physical camera hardware or database is required.
"""
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient

backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.api.v1.router import api_router
from app.core.config import settings
from app.services.camera_service import CameraService


class _FakeCapture:
    def __init__(self, should_open: bool = True, width: int = 1280, height: int = 720):
        self._opened = should_open
        self._width = width
        self._height = height
        self.released = False
        self.props = {}

    def isOpened(self):
        return self._opened

    def set(self, prop, value):
        self.props[prop] = value
        if prop == cv2.CAP_PROP_FRAME_WIDTH:
            self._width = int(value)
        elif prop == cv2.CAP_PROP_FRAME_HEIGHT:
            self._height = int(value)
        return True

    def get(self, prop):
        if prop == cv2.CAP_PROP_FPS:
            return 30.0
        if prop == cv2.CAP_PROP_FOURCC:
            return float(cv2.VideoWriter_fourcc(*"MJPG"))
        return self.props.get(prop, 0.0)

    def read(self):
        if not self._opened:
            return False, None
        frame = np.zeros((self._height, self._width, 3), dtype=np.uint8)
        return True, frame

    def release(self):
        self.released = True
        self._opened = False


class _FakeDetector:
    def get_latest_detections_with_version(self):
        return [], 0

    def get_status(self):
        return {"running": True, "status": "idle"}


class TestCameraSelection(unittest.TestCase):
    def test_settings_default_to_external_camera_index_1_hd(self):
        self.assertEqual(settings.CAMERA_INDEX, 1)
        self.assertEqual(settings.CAMERA_WIDTH, 1280)
        self.assertEqual(settings.CAMERA_HEIGHT, 720)

    def test_camera_service_opens_index_1_at_1280x720_and_releases_on_stop(self):
        calls = []
        captures = []

        def factory(index, backend_id):
            calls.append((index, backend_id))
            cap = _FakeCapture(should_open=True)
            captures.append(cap)
            return cap

        service = CameraService(capture_factory=factory)
        status = service.start(raise_on_error=True)

        self.assertTrue(status["running"])
        self.assertEqual(status["camera_index"], 1)
        self.assertEqual(status["width"], 1280)
        self.assertEqual(status["height"], 720)
        self.assertTrue(status["resolution_matched"])
        self.assertTrue(all(idx == 1 for idx, _ in calls))
        self.assertEqual(captures[0].props[cv2.CAP_PROP_FRAME_WIDTH], 1280)
        self.assertEqual(captures[0].props[cv2.CAP_PROP_FRAME_HEIGHT], 720)

        stopped_status = service.stop()
        self.assertFalse(stopped_status["running"])
        self.assertEqual(stopped_status["status"], "stopped")
        self.assertTrue(captures[0].released)

    def test_camera_service_never_falls_back_to_index_0_and_reports_clear_error(self):
        attempted_indices = []

        def failing_factory(index, backend_id):
            attempted_indices.append(index)
            return _FakeCapture(should_open=False)

        service = CameraService(reconnect_interval=0.1, capture_factory=failing_factory)
        with self.assertRaises(RuntimeError) as ctx:
            service.start(raise_on_error=True)

        self.assertIn("index 1", str(ctx.exception))
        self.assertTrue(len(attempted_indices) > 0)
        self.assertTrue(all(idx == 1 for idx in attempted_indices))
        self.assertNotIn(0, attempted_indices)

    def test_live_endpoints_and_removed_webcam_frame_endpoint(self):
        app = FastAPI()
        app.include_router(api_router, prefix=settings.API_V1_STR)

        def failing_factory(index, backend_id):
            return _FakeCapture(should_open=False)

        offline_camera = CameraService(reconnect_interval=5.0, capture_factory=failing_factory)
        offline_camera.start(raise_on_error=False)
        app.state.camera_service = offline_camera
        app.state.background_detection_service = _FakeDetector()

        try:
            with TestClient(app) as client:
                stream_resp = client.get("/api/v1/live/stream")
                self.assertEqual(stream_resp.status_code, 503)
                self.assertIn("index 1", stream_resp.json()["detail"])

                webcam_resp = client.post("/api/v1/detections/webcam-frame")
                self.assertEqual(webcam_resp.status_code, 404)
        finally:
            offline_camera.stop()

        online_camera = CameraService(
            capture_factory=lambda idx, backend: _FakeCapture(should_open=True)
        )
        online_camera.start(raise_on_error=True)
        app.state.camera_service = online_camera
        try:
            with TestClient(app) as client:
                status_resp = client.get("/api/v1/live/status")
                self.assertEqual(status_resp.status_code, 200)
                cam = status_resp.json()["camera"]
                self.assertTrue(cam["running"])
                self.assertEqual(cam["camera_index"], 1)
                self.assertEqual(cam["width"], 1280)
                self.assertEqual(cam["height"], 720)

                snap_resp = client.get("/api/v1/live/snapshot")
                self.assertEqual(snap_resp.status_code, 200)
                self.assertEqual(snap_resp.headers["content-type"], "image/jpeg")
                self.assertTrue(snap_resp.content.startswith(b"\xff\xd8\xff"))
        finally:
            online_camera.stop()


if __name__ == "__main__":
    unittest.main()
