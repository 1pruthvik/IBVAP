"""Database initialization and schema verification."""
from apps.backend.database.base import Base
from apps.backend.database.session import engine
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


async def init_db():
    """Initialize database tables and run automatic migrations for local/dev fallback environments."""
    logger.info("initializing_database_schema")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
        # Check SQLite table columns and add missing ones dynamically
        try:
            from sqlalchemy import text
            res = await conn.execute(text("PRAGMA table_info(cameras)"))
            cols = [row[1] for row in res.fetchall()]
            if cols:  # table exists
                if "source" not in cols:
                    await conn.execute(text("ALTER TABLE cameras ADD COLUMN source VARCHAR(512) DEFAULT '0'"))
                if "fps" not in cols:
                    await conn.execute(text("ALTER TABLE cameras ADD COLUMN fps FLOAT DEFAULT 25.0"))
                if "source_type" not in cols:
                    await conn.execute(text("ALTER TABLE cameras ADD COLUMN source_type VARCHAR(32) DEFAULT 'rtsp'"))
                if "geom" not in cols:
                    await conn.execute(text("ALTER TABLE cameras ADD COLUMN geom VARCHAR(100) DEFAULT NULL"))
                logger.info("Checked and verified cameras table schema.")
        except Exception as e:
            logger.debug(f"Schema upgrade check notice: {e}")

    logger.info("database_schema_initialized")
