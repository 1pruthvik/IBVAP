"""Main API v1 Router Definition."""
from fastapi import APIRouter
from apps.backend.api.v1 import cameras, events, tracks, evidence, health

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health & Metrics"])
api_router.include_router(cameras.router, prefix="/cameras", tags=["Cameras"])
api_router.include_router(events.router, prefix="/events", tags=["Events"])
api_router.include_router(tracks.router, prefix="/tracks", tags=["Tracks"])
api_router.include_router(evidence.router, prefix="/evidence", tags=["Evidence"])
