"""Database initialization and schema verification."""
from apps.backend.database.base import Base
from apps.backend.database.session import engine
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


async def init_db():
    """Initialize database tables for local/dev fallback environments."""
    logger.info("initializing_database_schema")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("database_schema_initialized")
