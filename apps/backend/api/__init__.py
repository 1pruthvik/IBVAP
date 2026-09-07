"""API Routers Package."""
from .cameras import router as cameras_router
from .events import router as events_router
from .websocket import router as ws_router

__all__ = ["cameras_router", "events_router", "ws_router"]
