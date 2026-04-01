from __future__ import annotations

from fastapi import APIRouter

from app.api import deps
from app.models.analytics import PerformanceMetric

router = APIRouter(tags=["metrics"])


@router.post("/metrics/ingest")
def ingest_metric(payload: PerformanceMetric):
    metric = deps.analytics_service().ingest_metric(payload)
    insights = deps.analytics_service().generate_insights(project_id=payload.project_id)
    return {"metric": metric, "insights": insights}
