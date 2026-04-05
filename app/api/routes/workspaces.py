from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.api import deps
from app.api.routes.projects import _create_episode_from_payload
from app.api.schemas import CreateProjectFromBriefRequest, CreateEpisodeRequest
from app.models.common import ProjectFeature, RecipeFamily
from app.models.project import ContentProject

router = APIRouter(tags=["workspaces"])


def _project_or_404(project_id: str) -> ContentProject:
    project = deps.project_service().get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Workspace item not found")
    return project


def _show_or_404(show_id: str) -> ContentProject:
    project = deps.show_service().get_project(show_id)
    if not project:
        raise HTTPException(status_code=404, detail="Show not found")
    return project


def _meme_lab_or_404(lab_id: str) -> ContentProject:
    project = deps.project_service().get_project(lab_id)
    if not project or project.recipe_family != RecipeFamily.MEME_VIDEO:
        raise HTTPException(status_code=404, detail="Meme lab not found")
    return project


def _clip_remix_mode(project: ContentProject) -> str:
    if project.recipe_family == RecipeFamily.CLIP_REMIX:
        return "clip_remix"
    return ""


def _output_origin_type(project: ContentProject) -> str:
    mapping = {
        RecipeFamily.SERIES_3D: "show",
        RecipeFamily.MEME_VIDEO: "meme_lab",
        RecipeFamily.CUSTOM_MODE: "custom_mode",
        RecipeFamily.AUTO_AI_MODE: "auto_ai_mode",
        RecipeFamily.CLIP_REMIX: _clip_remix_mode(project) or "clip_remix",
    }
    return mapping.get(project.recipe_family, "workspace_item")


def _project_output_rows(project: ContentProject) -> list[dict[str, object]]:
    outputs: list[dict[str, object]] = []
    episodes = {episode.episode_id: episode for episode in deps.episode_repository().list() if episode.project_id == project.project_id}

    for render_job in deps.render_job_repository().list():
        if render_job.project_id != project.project_id or not render_job.output_video_path:
            continue
        episode = episodes.get(render_job.episode_id)
        outputs.append(
            {
                "output_id": render_job.render_job_id,
                "kind": "render",
                "project_id": project.project_id,
                "project_name": project.name,
                "project_feature": project.project_feature,
                "recipe_family": project.recipe_family,
                "origin_type": _output_origin_type(project),
                "title": episode.title if episode else "Rendered clip",
                "subtitle": project.name,
                "path": render_job.output_video_path,
                "created_at": render_job.updated_at,
                "cost_usd": render_job.actual_cost_usd or render_job.estimated_cost_usd,
                "episode_id": render_job.episode_id,
            }
        )

    for clip_job in deps.clip_job_repository().list():
        if clip_job.project_id != project.project_id:
            continue
        rendered_outputs = clip_job.metadata.get("rendered_outputs") if isinstance(clip_job.metadata, dict) else None
        if isinstance(rendered_outputs, list) and rendered_outputs:
            for index, item in enumerate(rendered_outputs, start=1):
                if not isinstance(item, dict):
                    continue
                output_path = str(item.get("path") or "").strip()
                if not output_path:
                    continue
                outputs.append(
                    {
                        "output_id": str(item.get("output_id") or f"{clip_job.clip_job_id}:{index - 1}"),
                        "kind": "remix_export",
                        "project_id": project.project_id,
                        "project_name": project.name,
                        "project_feature": project.project_feature,
                        "recipe_family": project.recipe_family,
                        "origin_type": _output_origin_type(project),
                        "title": str(item.get("title") or f"Export {index}"),
                        "subtitle": str(item.get("caption_preview") or item.get("source_title") or project.name),
                        "path": output_path,
                        "created_at": clip_job.updated_at,
                        "cost_usd": 0.0,
                        "clip_job_id": clip_job.clip_job_id,
                        "source_id": item.get("source_id"),
                    }
                )
            continue

        for index, output_path in enumerate(clip_job.output_video_paths):
            outputs.append(
                {
                    "output_id": f"{clip_job.clip_job_id}:{index}",
                    "kind": "remix_export",
                    "project_id": project.project_id,
                    "project_name": project.name,
                    "project_feature": project.project_feature,
                    "recipe_family": project.recipe_family,
                    "origin_type": _output_origin_type(project),
                    "title": f"Export {index + 1}",
                    "subtitle": project.name,
                    "path": output_path,
                    "created_at": clip_job.updated_at,
                    "cost_usd": 0.0,
                    "clip_job_id": clip_job.clip_job_id,
                }
            )
    return outputs


@router.post("/shows/from-brief")
def create_show_from_brief(payload: CreateProjectFromBriefRequest):
    result = deps.briefing_service().create_project_from_brief(
        name=payload.name,
        project_feature=ProjectFeature.GENERATIVE_STUDIO,
        recipe_family=RecipeFamily.SERIES_3D,
        master_brief=payload.master_brief,
        attachment_asset_ids=payload.attachment_asset_ids,
        reference_urls=payload.reference_urls,
        feature_defaults=payload.feature_defaults,
        overrides=payload.overrides,
        initial_idea_count=payload.initial_idea_count,
    )
    project = result["project"]
    return {
        "show_id": project.project_id,
        "show": deps.show_service().get_show(project.project_id),
        **result,
    }


@router.post("/shows/{show_id}/episodes")
def create_show_episode(show_id: str, payload: CreateEpisodeRequest):
    project = _show_or_404(show_id)
    return _create_episode_from_payload(project, payload)


@router.post("/meme-labs/from-brief")
def create_meme_lab_from_brief(payload: CreateProjectFromBriefRequest):
    result = deps.briefing_service().create_project_from_brief(
        name=payload.name,
        project_feature=ProjectFeature.GENERATIVE_STUDIO,
        recipe_family=RecipeFamily.MEME_VIDEO,
        master_brief=payload.master_brief,
        attachment_asset_ids=payload.attachment_asset_ids,
        reference_urls=payload.reference_urls,
        feature_defaults=payload.feature_defaults,
        overrides=payload.overrides,
        initial_idea_count=payload.initial_idea_count,
    )
    project = result["project"]
    return {
        "lab_id": project.project_id,
        "lab": project,
        **result,
    }


@router.post("/meme-labs/{lab_id}/drafts")
def create_meme_draft(lab_id: str, payload: CreateEpisodeRequest):
    project = _meme_lab_or_404(lab_id)
    return _create_episode_from_payload(project, payload)


@router.post("/custom-studios/from-brief")
def create_custom_studio_from_brief(payload: CreateProjectFromBriefRequest):
    result = deps.briefing_service().create_project_from_brief(
        name=payload.name,
        project_feature=ProjectFeature.GENERATIVE_STUDIO,
        recipe_family=RecipeFamily.CUSTOM_MODE,
        master_brief=payload.master_brief,
        attachment_asset_ids=payload.attachment_asset_ids,
        reference_urls=payload.reference_urls,
        feature_defaults=payload.feature_defaults,
        overrides=payload.overrides,
        initial_idea_count=payload.initial_idea_count,
    )
    project = result["project"]
    return {
        "custom_studio_id": project.project_id,
        "custom_studio": project,
        **result,
    }


@router.post("/auto-ai-labs/from-brief")
def create_auto_ai_lab_from_brief(payload: CreateProjectFromBriefRequest):
    result = deps.briefing_service().create_project_from_brief(
        name=payload.name,
        project_feature=ProjectFeature.GENERATIVE_STUDIO,
        recipe_family=RecipeFamily.AUTO_AI_MODE,
        master_brief=payload.master_brief,
        attachment_asset_ids=payload.attachment_asset_ids,
        reference_urls=payload.reference_urls,
        feature_defaults=payload.feature_defaults,
        overrides=payload.overrides,
        initial_idea_count=payload.initial_idea_count,
    )
    project = result["project"]
    return {
        "auto_ai_lab_id": project.project_id,
        "auto_ai_lab": project,
        **result,
    }


@router.post("/remix/editorial-projects")
def create_editorial_remix_project(payload: CreateProjectFromBriefRequest):
    feature_defaults = dict(payload.feature_defaults)
    feature_defaults["clip_remix_mode"] = "clip_remix"
    result = deps.briefing_service().create_project_from_brief(
        name=payload.name,
        project_feature=ProjectFeature.CLIP_REMIX_STUDIO,
        recipe_family=RecipeFamily.CLIP_REMIX,
        master_brief=payload.master_brief,
        attachment_asset_ids=payload.attachment_asset_ids,
        reference_urls=payload.reference_urls,
        feature_defaults=feature_defaults,
        overrides=payload.overrides,
        initial_idea_count=0,
    )
    project = result["project"]
    return {
        "editorial_project_id": project.project_id,
        "editorial_project": project,
        **result,
    }


@router.post("/remix/sessions")
async def create_remix_session(
    title: str = Form(default="Source Session"),
    youtube_url: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    rights_confirmed: bool = Form(default=False),
    preferred_clip_count: int = Form(default=5),
    analysis_mode: str = Form(default="viral_intelligence"),
    framing_mode: str = Form(default="auto"),
    subtitle_preset: str = Form(default="clean"),
    min_clip_seconds: float = Form(default=10.0),
    max_clip_seconds: float = Form(default=24.0),
):
    has_real_file = bool(file and getattr(file, "filename", None))
    if not rights_confirmed:
        raise HTTPException(status_code=400, detail="rights_confirmed must be true before analyzing a source.")
    if not has_real_file and not youtube_url:
        raise HTTPException(status_code=400, detail="Provide either a source file or a YouTube URL.")
    if has_real_file and youtube_url:
        raise HTTPException(status_code=400, detail="Provide a file or a YouTube URL, not both.")

    result = deps.briefing_service().create_project_from_brief(
        name=title or "Source Session",
        project_feature=ProjectFeature.CLIP_REMIX_STUDIO,
        recipe_family=RecipeFamily.CLIP_REMIX,
        master_brief="Direct cutter session.",
        attachment_asset_ids=[],
        reference_urls=[youtube_url] if youtube_url else [],
        feature_defaults={
            "clip_remix_mode": "clip_remix",
            "clip_remix_defaults": {
                "analysis_mode": analysis_mode,
                "framing_mode": framing_mode,
                "subtitle_preset": subtitle_preset,
            },
        },
        overrides={},
        initial_idea_count=0,
    )
    project = result["project"]

    asset_id: str | None = None
    if has_real_file and file:
        content = await file.read()
        asset = deps.clip_remix_service().store_project_upload(
            project_id=project.project_id,
            filename=file.filename or "source.bin",
            content=content,
            media_type=file.content_type,
            label=title or Path(file.filename or "upload").stem,
        )
        asset_id = asset.asset_id

    try:
        source = deps.clip_remix_service().create_source(
            project_id=project.project_id,
            title=title or "Source Session",
            rights_confirmed=rights_confirmed,
            asset_id=asset_id,
            youtube_url=youtube_url,
        )
        clip_job = deps.clip_remix_service().analyze_source(
            project_id=project.project_id,
            source_id=source.source_id,
            preferred_clip_count=preferred_clip_count,
            analysis_mode=analysis_mode,
            framing_mode=framing_mode,
            subtitle_preset=subtitle_preset,
            min_clip_seconds=min_clip_seconds,
            max_clip_seconds=max_clip_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "session_id": project.project_id,
        "session": project,
        "source": source,
        "clip_job": clip_job,
    }


@router.get("/outputs")
def list_outputs(include_dev: bool = False):
    outputs: list[dict[str, object]] = []
    for project in deps.project_service().list_projects(include_dev=include_dev):
        outputs.extend(_project_output_rows(project))
    outputs.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
    return {"outputs": outputs}


@router.get("/publish-queue")
def list_publish_queue(include_dev: bool = False):
    projects = {project.project_id: project for project in deps.project_service().list_projects(include_dev=include_dev)}
    episodes = {episode.episode_id: episode for episode in deps.episode_repository().list()}
    publish_jobs = []
    for job in deps.publish_job_repository().list():
        project = projects.get(job.project_id)
        if not project:
            continue
        episode = episodes.get(job.episode_id) if job.episode_id else None
        publish_jobs.append(
            {
                "publish_job_id": job.publish_job_id,
                "project_id": project.project_id,
                "project_name": project.name,
                "recipe_family": project.recipe_family,
                "project_feature": project.project_feature,
                "episode_id": job.episode_id,
                "output_id": job.output_id,
                "output_kind": job.output_kind,
                "output_title": job.output_title or (episode.title if episode else "Rendered clip"),
                "episode_title": episode.title if episode else None,
                "platform": job.platform,
                "provider_name": job.provider_name,
                "status": job.status,
                "state": job.state,
                "caption": job.caption,
                "scheduled_at": job.scheduled_at,
                "published_at": job.published_at,
                "updated_at": job.updated_at,
                "error": job.error,
            }
        )
    publish_jobs.sort(key=lambda item: str(item.get("updated_at") or ""), reverse=True)
    return {"publish_jobs": publish_jobs}
