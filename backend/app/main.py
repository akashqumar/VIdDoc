"""
VidDoc AI — FastAPI Application Entry Point
"""
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response

from app.config import settings
from app.database import init_db
from app.routers import auth, api
from app import metrics as m


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database tables on startup."""
    await init_db()
    yield


app = FastAPI(
    title="VidDoc AI",
    description="AI-powered video to structured PDF converter",
    version="1.0.0",
    lifespan=lifespan,
)


# ─── Prometheus metrics middleware ──────────────────────────────
@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    """Track HTTP request count, latency, and in-flight gauge."""
    # Skip the /metrics endpoint itself to avoid recursion
    if request.url.path == "/metrics":
        return await call_next(request)

    method = request.method
    # Normalize path: remove IDs to keep cardinality low
    path = request.url.path
    for segment in path.split("/"):
        if len(segment) > 30 or (len(segment) > 8 and "-" in segment):
            path = path.replace(segment, "{id}")

    m.HTTP_ACTIVE_REQUESTS.inc()
    start = time.monotonic()
    try:
        response = await call_next(request)
        status = str(response.status_code)
        return response
    except Exception:
        status = "500"
        raise
    finally:
        duration = time.monotonic() - start
        m.HTTP_REQUEST_TOTAL.labels(method=method, endpoint=path, status=status).inc()
        m.HTTP_REQUEST_DURATION.labels(method=method, endpoint=path).observe(duration)
        m.HTTP_ACTIVE_REQUESTS.dec()


# ─── Prometheus metrics endpoint ────────────────────────────────
@app.get("/metrics", include_in_schema=False)
async def metrics_endpoint():
    """Prometheus scrape target."""
    return Response(
        content=m.get_metrics(),
        media_type=m.get_content_type(),
    )


# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routers
app.include_router(auth.router)
app.include_router(api.router)

# Serve frontend static files
# Try local development path first (parent of backend folder)
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "frontend")
if not os.path.isdir(frontend_dir):
    # Try Docker path (sibling to app folder since backend is copied to /app)
    frontend_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")

if os.path.isdir(frontend_dir):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dir, "assets")), name="assets")
    app.mount("/css", StaticFiles(directory=os.path.join(frontend_dir, "css")), name="css")
    app.mount("/js", StaticFiles(directory=os.path.join(frontend_dir, "js")), name="js")

    @app.get("/")
    async def serve_frontend():
        return FileResponse(os.path.join(frontend_dir, "index.html"))

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        """Serve the SPA for all non-API routes."""
        file_path = os.path.join(frontend_dir, full_path)
        if os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(frontend_dir, "index.html"))


@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "service": "VidDoc AI", "version": "1.0.0"}
