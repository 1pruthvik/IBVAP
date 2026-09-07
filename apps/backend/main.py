"""FastAPI Main Application Entry Point for IBVAP."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from apps.backend.api import cameras, events, websocket

app = FastAPI(
    title="IBVAP — Intelligent Border Video Analytics Platform API",
    description="Backend API and real-time streaming services for IBVAP border intelligence.",
    version="1.0.0"
)

# Enable CORS for dashboard UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(cameras.router, prefix="/api/v1/cameras", tags=["Cameras"])
app.include_router(events.router, prefix="/api/v1/events", tags=["Events"])
app.include_router(websocket.router, tags=["WebSocket"])


@app.get("/health", tags=["System"])
async def health_check():
    """System health status."""
    return {"status": "healthy", "service": "IBVAP Backend", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("apps.backend.main:app", host="0.0.0.0", port=8000, reload=True)
