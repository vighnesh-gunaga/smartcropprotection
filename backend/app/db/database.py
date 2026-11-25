"""
Database Connection and Session Management
Configured for PostgreSQL using SQLAlchemy 2.x and Psycopg 3.
"""
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from app.core.config import settings


def _validate_db_config() -> None:
    """
    Validates required database environment variables without exposing sensitive values.
    """
    missing = []
    if not settings.DB_HOST:
        missing.append("DB_HOST")
    if not settings.DB_PORT:
        missing.append("DB_PORT")
    if not settings.DB_NAME:
        missing.append("DB_NAME")
    if not settings.DB_USER:
        missing.append("DB_USER")
    if not settings.DB_PASSWORD:
        missing.append("DB_PASSWORD")

    if missing:
        raise ValueError(
            f"Missing required database environment variable(s): {', '.join(missing)}. "
            "Please check backend/.env configuration."
        )


# Validate presence of necessary database configuration
_validate_db_config()

# Construct Database URL securely using SQLAlchemy URL.create()
# Note: Never concatenate passwords directly into connection strings.
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=settings.DB_USER,
    password=settings.DB_PASSWORD,
    host=settings.DB_HOST,
    port=settings.DB_PORT,
    database=settings.DB_NAME,
)

# Initialize SQLAlchemy 2.x Engine
# pool_pre_ping=True checks connection liveness before executing queries
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    echo=False,  # Set to True only when debugging SQL statements locally
)

# Session factory for handling database transactions
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


class Base(DeclarativeBase):
    """
    Shared Declarative Base class for all future SQLAlchemy models.
    """
    pass


def get_db() -> Generator:
    """
    FastAPI dependency yielding an independent database session per request.
    Ensures connection is closed cleanly after request processing.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_db_connection() -> dict:
    """
    Verifies database connectivity by querying the current active database name.
    Does not expose passwords or sensitive credentials.
    """
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT current_database();")).scalar()
            
            if result != settings.DB_NAME:
                return {
                    "connected": False,
                    "expected_database": settings.DB_NAME,
                    "actual_database": result,
                    "error": "Connected database name does not match configured DB_NAME."
                }
                
            return {
                "connected": True,
                "database": result,
                "host": settings.DB_HOST,
                "port": settings.DB_PORT,
                "user": settings.DB_USER,
                "driver": engine.url.drivername,
            }
    except Exception as e:
        return {
            "connected": False,
            "expected_database": settings.DB_NAME,
            "error": str(e)
        }
