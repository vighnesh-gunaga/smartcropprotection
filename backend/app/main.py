import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.v1.router import api_router
from app.services.camera_service import camera_service
from app.services.background_detection_service import (
    BackgroundDetectionService,
)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Initialize background YOLO detection worker.
background_detection_service = BackgroundDetectionService(
    camera_service=camera_service,
    interval_seconds=settings.DETECTION_INTERVAL_SECONDS,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # STARTUP
    logger.info("Starting Smart Crop Protection backend...")

    try:
        logger.info(
            "Initializing external USB camera (configured index=%s, target=%sx%s)...",
            settings.CAMERA_INDEX,
            settings.CAMERA_WIDTH,
            settings.CAMERA_HEIGHT,
        )
        camera_status = camera_service.start()
        if camera_status.get("running"):
            logger.info(
                "External USB camera initialized (index=%s, resolution=%sx%s, backend=%s): %s",
                camera_status.get("camera_index"),
                camera_status.get("width"),
                camera_status.get("height"),
                camera_status.get("backend"),
                camera_status,
            )
        else:
            logger.error(
                "External USB camera initialization failed (index=%s, status=%s): %s",
                camera_status.get("camera_index"),
                camera_status.get("status"),
                camera_status.get("error") or "Camera unavailable.",
            )
    except Exception:
        logger.exception("Backend camera startup failed.")

    try:
        detection_status = background_detection_service.start()
        logger.info("Background YOLO worker started: %s", detection_status)
    except Exception:
        logger.exception("Background detection worker startup failed.")

    yield

    # SHUTDOWN
    logger.info("Shutting down Smart Crop Protection backend...")

    try:
        detection_status = background_detection_service.stop()
        logger.info("Background YOLO worker stopped: %s", detection_status)
    finally:
        camera_status = camera_service.stop()
        logger.info("USB webcam stopped: %s", camera_status)


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Backend API for AI-Powered Smart Crop Protection System",
    lifespan=lifespan,
)


# Configure CORS for local and network frontend-backend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS
    if isinstance(settings.CORS_ORIGINS, list)
    else [settings.CORS_ORIGINS],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Share existing services with live streaming endpoints
app.state.camera_service = camera_service
app.state.background_detection_service = background_detection_service


# Include API v1 router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", summary="Root Endpoint")
def root():
    return {
        "status": "online",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs": "/docs",
        "health": f"{settings.API_V1_STR}/health",
    }


@app.get("/monitoring/status", summary="Background Monitoring Status")
def monitoring_status():
    return {
        "camera": camera_service.get_status(),
        "background_detection": background_detection_service.get_status(),
    }
