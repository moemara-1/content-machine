from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes.analytics import router as analytics_router
from app.api.routes.clip_jobs import router as clip_jobs_router
from app.api.routes.episodes import router as episodes_router
from app.api.routes.experiments import router as experiments_router
from app.api.routes.metrics import router as metrics_router
from app.api.routes.projects import router as projects_router
from app.api.routes.settings import router as settings_router
from app.api.routes.shows import router as shows_router
from app.api.routes.workspaces import router as workspaces_router
from app.config.logging import configure_logging
from app.config.settings import get_settings

configure_logging()
settings = get_settings()
web_dir = Path(__file__).resolve().parents[1] / "web"
NO_CACHE_HEADERS = {
    "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}

app = FastAPI(title=settings.app_name)
app.include_router(projects_router, prefix=settings.api_prefix)
app.include_router(settings_router, prefix=settings.api_prefix)
app.include_router(shows_router, prefix=settings.api_prefix)
app.include_router(workspaces_router, prefix=settings.api_prefix)
app.include_router(episodes_router, prefix=settings.api_prefix)
app.include_router(clip_jobs_router, prefix=settings.api_prefix)
app.include_router(metrics_router, prefix=settings.api_prefix)
app.include_router(analytics_router, prefix=settings.api_prefix)
app.include_router(experiments_router, prefix=settings.api_prefix)
if web_dir.exists():
    app.mount("/ui", StaticFiles(directory=web_dir), name="ui")
app.mount("/media/output", StaticFiles(directory=settings.output_dir.resolve()), name="output-media")
app.mount("/media/data", StaticFiles(directory=settings.data_dir.resolve()), name="data-media")


@app.get("/")
@app.get("/generative")
@app.get("/remix")
def operator_console():
    if not web_dir.exists():
        return {"message": "Operator UI is not available yet.", "docs": "/docs"}
    return FileResponse(web_dir / "index.html", headers=NO_CACHE_HEADERS)


@app.get("/generative/series-3d")
@app.get("/generative/meme")
@app.get("/generative/custom")
@app.get("/generative/auto-ai")
@app.get("/remix/cut")
@app.get("/remix/editorial")
@app.get("/outputs")
@app.get("/publish")
@app.get("/settings")
def operator_console_routes():
    if not web_dir.exists():
        return {"message": "Operator UI is not available yet.", "docs": "/docs"}
    return FileResponse(web_dir / "index.html", headers=NO_CACHE_HEADERS)


@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.app_name}
