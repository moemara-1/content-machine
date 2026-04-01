from __future__ import annotations

from fastapi import APIRouter

from app.api import deps

router = APIRouter(tags=["experiments"])


@router.get("/experiments/summary")
def experiments_summary(project_id: str | None = None, show_id: str | None = None):
    return deps.experiment_service().summary(project_id=project_id or show_id)
