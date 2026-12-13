from pathlib import Path
from typing import Dict, List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ENV_PATH = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    PROJECT_NAME: str = "Smart Crop Protection System API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    CAMERA_INDEX: int = 1
    CAMERA_WIDTH: int = 1280
    CAMERA_HEIGHT: int = 720
    CAMERA_RECONNECT_INTERVAL_SECONDS: float = 3.0

    @field_validator("CAMERA_INDEX")
    @classmethod
    def validate_camera_index(cls, v: int) -> int:
        if v < 0:
            raise ValueError("CAMERA_INDEX must be a non-negative integer.")
        return v

    @field_validator("CAMERA_WIDTH", "CAMERA_HEIGHT")
    @classmethod
    def validate_camera_dimensions(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("CAMERA_WIDTH and CAMERA_HEIGHT must be positive integers.")
        return v
    DETECTION_CONFIDENCE_THRESHOLD: float = 0.35
    CLASS_CONFIDENCE_THRESHOLDS: Dict[str, float] = {
        "elephant": 0.35,
        "monkey": 0.35,
        "wild_boar": 0.30,
        "cattle": 0.40,
    }
    DETECTION_IMGSZ: int = 640
    DETECTION_AUGMENT: bool = False
    DETECTION_NMS_IOU_THRESHOLD: float = 0.40
    DETECTION_AGNOSTIC_NMS: bool = False
    DETECTION_WILDLIFE_CROSS_CLASS_NMS_IOU: float = 0.50
    DETECTION_LOW_LIGHT_PREPROCESS: bool = True
    DETECTION_VERY_DARK_MEAN_THRESHOLD: float = 50.0
    DETECTION_LOW_LIGHT_MEAN_THRESHOLD: float = 82.0
    DETECTION_LOW_LIGHT_STD_THRESHOLD: float = 45.0
    DETECTION_CLAHE_CLIP_LIMIT: float = 1.5
    DETECTION_INTERVAL_SECONDS: float = 1.0
    DETECTION_COOLDOWN_SECONDS: int = 5
    ENABLE_TOY_MODEL: bool = False
    ESP32_BASE_URL: str = "http://192.168.1.50"
    # Enable only after confirming the ESP32 firmware command behavior.
    ESP32_AUTO_ACTIVATE: bool = False
    
    # JWT Authentication Configuration
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Database Configuration (PostgreSQL)
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_NAME: str = "smart_crop_protection"
    DB_USER: str = "postgres"
    DB_PASSWORD: str = ""

    # CORS origins allowed to communicate with this backend
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            if v.startswith("[") and v.endswith("]"):
                import json
                try:
                    return json.loads(v)
                except Exception:
                    pass
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    model_config = SettingsConfigDict(
        env_file=(str(ENV_PATH), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


settings = Settings()
