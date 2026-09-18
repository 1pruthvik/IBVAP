"""FastAPI Main Application Entry Point for IBVAP."""
import time
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from apps.backend.core.config import settings
from apps.backend.core.logging import setup_logging, get_logger
from apps.backend.core.ids import generate_request_id
from apps.backend.core.exceptions import (
    IBVAPException,
    ibvap_exception_handler,
    validation_exception_handler,
    http_exception_handler,
    unhandled_exception_handler,
)
from apps.backend.database.init_db import init_db
from apps.backend.api.v1.router import api_router
from apps.backend.api.v1 import ws
from apps.backend.services.outbox import outbox_service
from apps.backend.services.retention import retention_service
from apps.backend.services.cache import cache_service
from apps.backend.services.metrics import metrics_collector

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager handling startup and shutdown background tasks."""
    logger.info("ibvap_backend_starting_up", version=settings.VERSION, env=settings.ENVIRONMENT)
    try:
        from apps.backend.services.broadcaster import broadcaster
        broadcaster.loop = asyncio.get_running_loop()
    except Exception:
        pass

    # Initialize tables if necessary (e.g. SQLite test fallback or fresh install)
    try:
        await init_db()
    except Exception as e:
        logger.warning("database_initialization_warning", error=str(e))

    # Initialize Redis connection probe
    try:
        await cache_service.get_client()
    except Exception as e:
        logger.warning("initial_redis_probe_warning", error=str(e))

    # Start background workers
    outbox_task = asyncio.create_task(outbox_service.run_worker())
    retention_task = asyncio.create_task(retention_service.run_worker())

    yield

    # Shutdown
    logger.info("ibvap_backend_shutting_down")
    outbox_service.stop_worker()
    retention_service.stop_worker()
    outbox_task.cancel()
    retention_task.cancel()
    await cache_service.close()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="High-performance, offline-first backend service for border surveillance video analytics.",
    version=settings.VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS configuration supporting localhost, 127.0.0.1, and all local area network IPs
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://.*$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def telemetry_and_request_id_middleware(request: Request, call_next):
    """Injects unique Request ID, tracks request execution latency, and accumulates Prometheus metrics."""
    req_id = request.headers.get("X-Request-ID") or generate_request_id()
    request.state.request_id = req_id

    start_time = time.perf_counter()
    response = await call_next(request)
    process_time = time.perf_counter() - start_time

    response.headers["X-Request-ID"] = req_id
    response.headers["X-Process-Time"] = f"{process_time * 1000:.2f}ms"

    # Track metrics
    metrics_collector.record_http_request(
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_seconds=process_time,
    )

    return response


# Register Centralized Exception Handlers
app.add_exception_handler(IBVAPException, ibvap_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

# Include API Routers
app.include_router(api_router, prefix=settings.API_V1_STR)
app.include_router(ws.router)


@app.get("/health", tags=["System"])
async def root_health():
    """Root health endpoint."""
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "offline_ready": True,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("apps.backend.main:app", host="0.0.0.0", port=8000, workers=1)
