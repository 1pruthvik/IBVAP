"""IBVAP Application Configuration."""
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    PROJECT_NAME: str = "IBVAP — Intelligent Border Video Analytics Platform"
    API_V1_STR: str = "/api/v1"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "production"

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://ibvap_user:ibvap_secure_password@localhost:5432/ibvap_db",
        description="Async PostgreSQL connection URL. E.g. sqlite+aiosqlite:///./ibvap.db for testing/local fallback."
    )
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_ECHO: bool = False

    # Redis
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis URL for caching, pub/sub, and real-time streams"
    )
    REDIS_CHANNEL_EVENTS: str = "ibvap:events"
    REDIS_CHANNEL_CAMERAS: str = "ibvap:cameras"
    REDIS_STREAM_EVENTS: str = "ibvap:stream:events"
    REDIS_CACHE_TTL_SECONDS: int = 300

    # Storage
    STORAGE_BACKEND: str = Field(default="local", description="minio or local")
    LOCAL_STORAGE_PATH: str = Field(default="data/evidence", description="Local path for evidence storage fallback")
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "ibvap_minio_admin"
    MINIO_SECRET_KEY: str = "ibvap_minio_secret_key"
    MINIO_BUCKET: str = "ibvap-evidence"
    MINIO_SECURE: bool = False
    MINIO_REGION: str = "us-east-1"

    # Security & Auth
    API_KEY: str = Field(default="ibvap-secure-api-key-edge-node-01", description="Default edge API key")
    REQUIRE_AUTH_FOR_READ: bool = False
    DASHBOARD_CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000", "http://127.0.0.1:3000", "http://127.0.0.1:8000"]

    # WebSocket & Real-time
    WS_HEARTBEAT_SECONDS: int = 15
    WS_SNAPSHOT_LIMIT: int = 20
    WS_MAX_QUEUE_SIZE: int = 100

    # Outbox & Resilience
    OUTBOX_DIR: str = "data/outbox"
    OUTBOX_RETRY_INTERVAL_SECONDS: int = 5

    # Retention
    EVIDENCE_RETENTION_DAYS: int = 30
    HEALTH_RETENTION_DAYS: int = 7

    # Logging
    LOG_LEVEL: str = "INFO"


settings = Settings()
