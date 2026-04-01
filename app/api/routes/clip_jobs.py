from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.api import deps
from app.api.schemas import ApproveClipJobRequest

router = APIRouter(prefix="/clip-jobs", tags=["clip-jobs"])


@router.get("/{clip_job_id}")
def get_clip_job(clip_job_id: str):
    clip_job = deps.clip_remix_service().get_clip_job(clip_job_id)
    if not clip_job:
        raise HTTPException(status_code=404, detail="Clip job not found")
    return clip_job


@router.post("/{clip_job_id}/approve")
def approve_clip_job(clip_job_id: str, payload: ApproveClipJobRequest):
    try:
        return deps.clip_remix_service().approve_clip_job(
            clip_job_id,
            candidate_ids=payload.candidate_ids,
        )
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            raise HTTPException(status_code=404, detail=message) from exc
        raise HTTPException(status_code=400, detail=message) from exc


@router.post("/{clip_job_id}/render")
def render_clip_job(clip_job_id: str):
    try:
        return deps.clip_remix_service().render_clip_job(clip_job_id)
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            raise HTTPException(status_code=404, detail=message) from exc
        raise HTTPException(status_code=400, detail=message) from exc

