"""Database initialization and schema verification."""
import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from apps.backend.database.base import Base
from apps.backend.database import session as sess_module
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


async def init_db():
    """Initialize database tables and run automatic migrations for local/dev fallback environments."""
    logger.info("initializing_database_schema")
    
    # Try initializing with primary engine (PostgreSQL or SQLite) with short timeout
    initialized = False
    try:
        async with asyncio.timeout(3.0):
            async with sess_module.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                initialized = True
    except Exception as e:
        logger.warning("Primary database unavailable, activating offline SQLite database...")
        fallback_url = "sqlite+aiosqlite:///./data/ibvap_db.sqlite"
        sess_module.engine = create_async_engine(fallback_url, connect_args={"check_same_thread": False})
        sess_module.AsyncSessionLocal = async_sessionmaker(
            bind=sess_module.engine,
            class_=AsyncSession,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
        async with sess_module.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        initialized = True

    if initialized:
        try:
            async with sess_module.engine.begin() as conn:
                from sqlalchemy import text
                res = await conn.execute(text("PRAGMA table_info(cameras)"))
                cols = [row[1] for row in res.fetchall()]
                if cols:
                    if "source" not in cols:
                        await conn.execute(text("ALTER TABLE cameras ADD COLUMN source VARCHAR(512) DEFAULT '0'"))
                    if "fps" not in cols:
                        await conn.execute(text("ALTER TABLE cameras ADD COLUMN fps FLOAT DEFAULT 25.0"))
                    if "source_type" not in cols:
                        await conn.execute(text("ALTER TABLE cameras ADD COLUMN source_type VARCHAR(32) DEFAULT 'rtsp'"))
                    if "geom" not in cols:
                        await conn.execute(text("ALTER TABLE cameras ADD COLUMN geom VARCHAR(100) DEFAULT NULL"))
        except Exception:
            pass

    logger.info("database_schema_initialized")
