from __future__ import annotations

from hmac import compare_digest

from fastapi import APIRouter, Header, HTTPException, status

from app.api import deps
from app.api.schemas import (
    ApprovePlanRequest,
    ApprovePreviewRequest,
    PublishEpisodeRequest,
    RenderEpisodeRequest,
    UpdatePublishJobStatusRequest,
)

router = APIRouter(tags=["episodes"])


@router.post("/episodes/{episode_id}/render")
def render_episode(episode_id: str, payload: RenderEpisodeRequest):
    return render_episode_preview(episode_id, payload)


@router.post("/episodes/{episode_id}/render-preview")
def render_episode_preview(episode_id: str, payload: RenderEpisodeRequest):
    episode = deps.episode_repository().get(episode_id)
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    if payload.visual_mode:
        episode.visual_mode = payload.visual_mode
        deps.episode_repository().save(episode)

    job = deps.video_assembler().render_episode(episode, provider_name=payload.provider_name)
    return job


@router.post("/render-jobs/{render_job_id}/approve-plan")
def approve_render_plan(render_job_id: str, payload: ApprovePlanRequest):
    try:
        return deps.video_assembler().approve_plan(
            render_job_id,
            approved_unit_ids=payload.approved_unit_ids,
        )
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            raise HTTPException(status_code=404, detail=message) from exc
        raise HTTPException(status_code=400, detail=message) from exc


@router.post("/render-jobs/{render_job_id}/approve-preview")
def approve_render_preview(render_job_id: str, payload: ApprovePreviewRequest):
    try:
        return deps.video_assembler().approve_preview(
            render_job_id,
            approved_unit_ids=payload.approved_unit_ids,
            selected_stills=payload.selected_stills,
            premium_unit_ids=payload.premium_unit_ids,
        )
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            raise HTTPException(status_code=404, detail=message) from exc
        raise HTTPException(status_code=400, detail=message) from exc


@router.post("/render-jobs/{render_job_id}/retry-blocked")
def retry_blocked_render_units(render_job_id: str):
    try:
        return deps.video_assembler().retry_blocked_units(render_job_id)
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            raise HTTPException(status_code=404, detail=message) from exc
        raise HTTPException(status_code=400, detail=message) from exc


@router.get("/render-jobs/{render_job_id}")
def get_render_job(render_job_id: str):
    job = deps.video_assembler().get_job(render_job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Render job not found")
    return job


@router.post("/render-jobs/{render_job_id}/refresh")
def refresh_render_job(render_job_id: str):
    try:
        return deps.video_assembler().refresh_job(render_job_id)
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            raise HTTPException(status_code=404, detail=message) from exc
        raise HTTPException(status_code=400, detail=message) from exc


@router.get("/episodes/{episode_id}/render-jobs/latest")
def get_latest_render_job(episode_id: str):
    job = deps.video_assembler().latest_job_for_episode(episode_id)
    if not job:
        raise HTTPException(status_code=404, detail="Render job not found for episode")
    return job


@router.post("/episodes/{episode_id}/publish")
def publish_episode(episode_id: str, payload: PublishEpisodeRequest):
    episode = deps.episode_repository().get(episode_id)
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")

    try:
        return deps.publishing_service().publish_episode(
            episode,
            provider_name=payload.provider_name,
            caption_override=payload.caption_override,
            scheduled_at=payload.schedule_at,
            upload_options={
                "account_alias": payload.tiktok_account_alias,
                "visibility": payload.tiktok_visibility,
                "allow_comment": payload.tiktok_allow_comment,
                "allow_duet": payload.tiktok_allow_duet,
                "allow_stitch": payload.tiktok_allow_stitch,
                "brand_organic": payload.tiktok_brand_organic,
                "branded_content": payload.tiktok_branded_content,
                "ai_label": payload.tiktok_ai_label,
                "proxy": payload.tiktok_proxy,
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/publish-jobs/{publish_job_id}")
def get_publish_job(publish_job_id: str):
    job = deps.publishing_service().get_job(publish_job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Publish job not found")
    return job


@router.get("/episodes/{episode_id}/publish-jobs/latest")
def get_latest_publish_job(episode_id: str):
    job = deps.publishing_service().latest_job_for_episode(episode_id)
    if not job:
        raise HTTPException(status_code=404, detail="Publish job not found for episode")
    return job


@router.post("/publish-jobs/{publish_job_id}/refresh")
def refresh_publish_job(publish_job_id: str):
    try:
        return deps.publishing_service().refresh_job(publish_job_id)
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            raise HTTPException(status_code=404, detail=message) from exc
        raise HTTPException(status_code=400, detail=message) from exc


@router.post("/publish-jobs/{publish_job_id}/status")
def update_publish_job_status(
    publish_job_id: str,
    payload: UpdatePublishJobStatusRequest,
    x_n8n_secret: str | None = Header(default=None, alias="X-N8N-Secret"),
):
    expected_secret = deps.settings().n8n_publish_shared_secret
    if expected_secret and not (x_n8n_secret and compare_digest(x_n8n_secret, expected_secret)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid n8n publish secret.",
        )
    try:
        return deps.publishing_service().apply_external_update(
            publish_job_id,
            provider_status=payload.status,
            external_id=payload.external_id,
            scheduled_at=payload.scheduled_at,
            published_at=payload.published_at,
            error=payload.error,
            metadata=payload.metadata,
            note=payload.note,
        )
    except ValueError as exc:
        message = str(exc)
        if "not found" in message.lower():
            raise HTTPException(status_code=404, detail=message) from exc
        raise HTTPException(status_code=400, detail=message) from exc
