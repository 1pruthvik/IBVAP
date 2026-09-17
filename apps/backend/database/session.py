"""Database session management with SQLAlchemy 2.0 async engine and session factory."""
import os
import socket
import asyncio
from typing import AsyncGenerator
from urllib.parse import urlparse
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import text
from apps.backend.core.config import settings
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)

os.makedirs("data", exist_ok=True)
fallback_url = "sqlite+aiosqlite:///./data/ibvap_db.sqlite"

# Determine async connection string
database_url = settings.DATABASE_URL
if database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+asyncpg://", 1)

# Fast non-blocking socket pre-check if PostgreSQL is configured but offline
if "postgresql" in database_url:
    try:
        clean_url = database_url.replace("postgresql+asyncpg://", "http://").replace("postgresql://", "http://")
        p = urlparse(clean_url)
        host = p.hostname or "localhost"
        port = p.port or 5432
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.15)
        res = sock.connect_ex((host, port))
        sock.close()
        if res != 0:
            logger.info("postgres_offline_using_sqlite_database", fallback=fallback_url)
            database_url = fallback_url
    except Exception:
        database_url = fallback_url

# Handle engine configuration
engine_kwargs = {"echo": settings.DATABASE_ECHO}
if "sqlite" in database_url:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_size"] = settings.DATABASE_POOL_SIZE
    engine_kwargs["max_overflow"] = settings.DATABASE_MAX_OVERFLOW
    engine_kwargs["pool_pre_ping"] = True

try:
    engine = create_async_engine(database_url, **engine_kwargs)
except Exception as e:
    logger.error("failed_to_create_async_engine", error=str(e), database_url=database_url)
    engine = create_async_engine(fallback_url, connect_args={"check_same_thread": False})

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for providing an async database session per request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def check_db_health() -> str:
    """Check database liveness: returns 'ok', 'degraded', or 'down'."""
    try:
        async with engine.connect() as conn:
            await asyncio.wait_for(conn.execute(text("SELECT 1")), timeout=1.0)
            return "ok"
    except Exception as e:
        logger.warning("database_health_check_failed", error=str(e))
        return "degraded"
