from __future__ import annotations

from fastapi import APIRouter

from app.api import deps

router = APIRouter(tags=["analytics"])


@router.get("/analytics/summary")
def analytics_summary(project_id: str | None = None, show_id: str | None = None):
    target_id = project_id or show_id
    return {
        "summary": deps.analytics_service().summary(project_id=target_id),
        "insights": [
            insight.model_dump(mode="json")
            for insight in deps.analytics_service().generate_insights(project_id=target_id)
        ],
    }
