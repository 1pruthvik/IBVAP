"""Database session management with SQLAlchemy 2.0 async engine and session factory."""
import asyncio
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import text
from apps.backend.core.config import settings
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)

# Determine async connection string
database_url = settings.DATABASE_URL
if database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+asyncpg://", 1)

# Handle engine configuration
engine_kwargs = {"echo": settings.DATABASE_ECHO}
if "sqlite" in database_url:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_size"] = settings.DATABASE_POOL_SIZE
    engine_kwargs["max_overflow"] = settings.DATABASE_MAX_OVERFLOW

try:
    engine = create_async_engine(database_url, **engine_kwargs)
except Exception as e:
    logger.error("failed_to_create_async_engine", error=str(e), database_url=database_url)
    # Fallback to local async sqlite
    fallback_url = "sqlite+aiosqlite:///./data/ibvap_fallback.db"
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
            await asyncio.wait_for(conn.execute(text("SELECT 1")), timeout=2.0)
            return "ok"
    except Exception as e:
        logger.warning("database_health_check_failed", error=str(e))
        return "down"
