from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.api import deps
from app.api.schemas import (
    AnalyzeClipJobRequest,
    CreateEpisodeRequest,
    GenerateCharacterSetRequest,
    CreateProjectFromBriefRequest,
    CreateProjectRequest,
    CreateProjectSourceRequest,
    CreateVariantsRequest,
    RefineProjectBriefRequest,
    GenerateIdeasRequest,
    HeroCastGenerateRequest,
    HeroCastPlanRequest,
    PublishOutputRequest,
    UpdateProjectAssetRequest,
    UpdateProjectIdentityRequest,
    UpdateProjectSourceRequest,
)
from app.models.assets import HeroCharacterAssetBlueprint
from app.models.common import ProjectFeature, RecipeFamily, VisualMode, VisualStyle
from app.models.episode import EpisodeIdea, EpisodeVariant
from app.models.experiments import ExperimentConfig
from app.models.project import ContentProject, VisualIdentityPack

router = APIRouter(prefix="/projects", tags=["projects"])


def _get_project_or_404(project_id: str) -> ContentProject:
    project = deps.project_service().get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _resolve_effective_idea(
    project_id: str,
    payload: CreateEpisodeRequest,
) -> tuple[EpisodeIdea, EpisodeVariant | None]:
    variant: EpisodeVariant | None = None
    if payload.variant_id:
        variant = deps.variant_repository().get(payload.variant_id)
        if not variant:
            raise HTTPException(status_code=404, detail="Episode variant not found")
        if variant.project_id != project_id:
            raise HTTPException(status_code=400, detail="Episode variant does not belong to this project")
        idea_id = variant.episode_idea_id
    else:
        idea_id = payload.idea_id

    if not idea_id:
        raise HTTPException(status_code=400, detail="Either idea_id or variant_id is required")

    idea = deps.idea_repository().get(idea_id)
    if not idea:
        raise HTTPException(status_code=404, detail="Episode idea not found")
    if idea.project_id != project_id:
        raise HTTPException(status_code=400, detail="Episode idea does not belong to this project")

    if not variant:
        return idea, None

    effective_idea = idea.model_copy(
        update={
            "format_type": variant.format_type,
            "narrator_mode": variant.narrator_mode,
            "tone_mode": variant.tone_mode,
            "duration_band": variant.duration_band,
            "hook_style": variant.hook_style,
            "visual_pipeline": variant.visual_pipeline,
            "experiment_tags": [*idea.experiment_tags, *variant.experiment_tags],
            "analytics_tags": [*idea.analytics_tags, *variant.analytics_tags],
            "score_breakdown": variant.score_breakdown or idea.score_breakdown,
        }
    )
    return effective_idea, variant


def _create_episode_from_payload(project: ContentProject, payload: CreateEpisodeRequest):
    selected_variant: EpisodeVariant | None = None
    if payload.idea_id or payload.variant_id:
        selected_idea, selected_variant = _resolve_effective_idea(project.project_id, payload)
    else:
        generated = deps.story_engine_service().generate_episode_ideas(project, count=payload.count_if_missing)
        for idea in generated:
            deps.idea_repository().save(idea)
        selected_idea = deps.story_engine_service().select_best_idea(generated) if payload.auto_select_best else generated[0]

    visual_mode = payload.visual_mode or (
        selected_variant.visual_mode if selected_variant else VisualMode.CHEAP
    )
    visual_style = payload.visual_style or (
        selected_variant.visual_style if selected_variant else VisualStyle.GLOSSY_STYLIZED
    )

    episode = deps.story_engine_service().create_episode(
        project,
        selected_idea,
        visual_mode=visual_mode,
        visual_style=visual_style,
        variant_id=selected_variant.variant_id if selected_variant else None,
    )
    deps.episode_repository().save(episode)
    project = deps.continuity_service().register_project_episode(project, episode)
    deps.project_service().save_project(project)
    return episode


@router.post("")
def create_project(payload: CreateProjectRequest):
    return deps.project_service().create_project(
        name=payload.name,
        content_mode=payload.content_mode,
        project_feature=payload.project_feature,
        recipe_family=payload.recipe_family,
        preset_id=payload.preset_id,
        bootstrap_sample=payload.bootstrap_sample,
        overrides=payload.overrides,
    )


@router.post("/from-brief")
def create_project_from_brief(payload: CreateProjectFromBriefRequest):
    return deps.briefing_service().create_project_from_brief(
        name=payload.name,
        project_feature=payload.project_feature,
        recipe_family=payload.recipe_family or RecipeFamily.SERIES_3D,
        master_brief=payload.master_brief,
        attachment_asset_ids=payload.attachment_asset_ids,
        reference_urls=payload.reference_urls,
        feature_defaults=payload.feature_defaults,
        overrides=payload.overrides,
        initial_idea_count=payload.initial_idea_count,
    )


@router.get("")
def list_projects(include_dev: bool = False):
    return {"projects": deps.project_service().list_projects(include_dev=include_dev)}


@router.get("/{project_id}")
def get_project(project_id: str):
    return _get_project_or_404(project_id)


@router.delete("/{project_id}")
def delete_project(project_id: str):
    _get_project_or_404(project_id)
    return deps.project_service().delete_project(project_id)


@router.get("/{project_id}/ideas")
def list_project_ideas(project_id: str):
    _get_project_or_404(project_id)
    ideas = [idea for idea in deps.idea_repository().list() if idea.project_id == project_id]
    return {"project_id": project_id, "ideas": ideas}


@router.get("/{project_id}/episodes")
def list_project_episodes(project_id: str):
    _get_project_or_404(project_id)
    episodes = [episode for episode in deps.episode_repository().list() if episode.project_id == project_id]
    return {"project_id": project_id, "episodes": episodes}


@router.get("/{project_id}/recipe")
def get_project_recipe(project_id: str):
    project = _get_project_or_404(project_id)
    return {
        "project_id": project_id,
        "recipe_family": project.recipe_family,
        "recipe": project.recipe_profile,
    }


@router.post("/{project_id}/briefs/refine")
def refine_project_brief(project_id: str, payload: RefineProjectBriefRequest):
    project = _get_project_or_404(project_id)
    return deps.briefing_service().refine_project_brief(
        project,
        master_brief=payload.master_brief,
        attachment_asset_ids=payload.attachment_asset_ids,
        reference_urls=payload.reference_urls,
        note=payload.note,
        regenerate_ideas=payload.regenerate_ideas,
        initial_idea_count=payload.initial_idea_count,
    )


@router.get("/{project_id}/identity")
def get_project_identity(project_id: str):
    project = _get_project_or_404(project_id)
    return {"project_id": project_id, "visual_identity_pack": project.visual_identity_pack}


@router.post("/{project_id}/identity")
def update_project_identity(project_id: str, payload: UpdateProjectIdentityRequest):
    project = _get_project_or_404(project_id)
    if payload.merge:
        merged_pack = VisualIdentityPack(
            style_reference_paths=payload.style_reference_paths or project.visual_identity_pack.style_reference_paths,
            character_references=payload.character_references or project.visual_identity_pack.character_references,
            environment_references=payload.environment_references or project.visual_identity_pack.environment_references,
            shot_seed_paths=payload.shot_seed_paths or project.visual_identity_pack.shot_seed_paths,
            notes=payload.notes or project.visual_identity_pack.notes,
        )
    else:
        merged_pack = VisualIdentityPack(
            style_reference_paths=payload.style_reference_paths,
            character_references=payload.character_references,
            environment_references=payload.environment_references,
            shot_seed_paths=payload.shot_seed_paths,
            notes=payload.notes,
        )
    project.visual_identity_pack = merged_pack
    deps.project_service().save_project(project)
    return {"project_id": project_id, "visual_identity_pack": project.visual_identity_pack}


@router.get("/{project_id}/assets")
def list_project_assets(project_id: str):
    _get_project_or_404(project_id)
    return {
        "project_id": project_id,
        "summary": deps.asset_service().summarize_project_assets(project_id),
        "uploaded_assets": deps.clip_remix_service().list_project_assets(project_id),
        **deps.asset_service().list_project_assets(project_id),
    }


@router.post("/{project_id}/assets/upload")
async def upload_project_asset(
    project_id: str,
    file: UploadFile = File(...),
    label: str | None = Form(default=None),
):
    _get_project_or_404(project_id)
    content = await file.read()
    asset = deps.clip_remix_service().store_project_upload(
        project_id=project_id,
        filename=file.filename or "upload.bin",
        content=content,
        media_type=file.content_type,
        label=label,
    )
    return {"project_id": project_id, "asset": asset}


@router.patch("/{project_id}/assets/{asset_id}")
def update_project_asset(project_id: str, asset_id: str, payload: UpdateProjectAssetRequest):
    _get_project_or_404(project_id)
    try:
        asset = deps.clip_remix_service().update_project_asset(
            project_id=project_id,
            asset_id=asset_id,
            label=payload.label,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"project_id": project_id, "asset": asset}


@router.delete("/{project_id}/assets/{asset_id}")
def delete_project_asset(project_id: str, asset_id: str):
    _get_project_or_404(project_id)
    try:
        result = deps.clip_remix_service().delete_project_asset(project_id=project_id, asset_id=asset_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"project_id": project_id, **result}


@router.post("/{project_id}/assets/bootstrap")
def bootstrap_project_assets(project_id: str, force: bool = False):
    project = _get_project_or_404(project_id)
    return deps.asset_service().bootstrap_project_assets(project, force=force)


@router.post("/{project_id}/assets/hero-cast/plan")
def plan_hero_cast(project_id: str, payload: HeroCastPlanRequest):
    project = _get_project_or_404(project_id)
    return deps.hero_asset_planning_service().plan_hero_cast(
        project=project,
        reference_image_paths=payload.reference_image_paths,
        character_reference_image_paths=payload.character_reference_image_paths,
        style_notes=payload.style_notes,
        provider_name=payload.provider_name,
        assign_references=payload.assign_references,
    )


@router.post("/{project_id}/assets/hero-cast/generate")
def generate_hero_cast(project_id: str, payload: HeroCastGenerateRequest):
    project = _get_project_or_404(project_id)
    return deps.hero_asset_planning_service().generate_hero_cast(
        project=project,
        reference_image_paths=payload.reference_image_paths,
        character_reference_image_paths=payload.character_reference_image_paths,
        style_notes=payload.style_notes,
        provider_name=payload.provider_name,
        assign_references=payload.assign_references,
    )


@router.post("/{project_id}/assets/hero-character/bootstrap")
def bootstrap_hero_character_asset(project_id: str, payload: HeroCharacterAssetBlueprint, force: bool = False):
    project = _get_project_or_404(project_id)
    return deps.asset_service().bootstrap_hero_character_asset(project, payload, force=force)


@router.post("/{project_id}/characters/generate")
def generate_project_character_set(project_id: str, payload: GenerateCharacterSetRequest):
    project = _get_project_or_404(project_id)
    if project.project_feature != ProjectFeature.GENERATIVE_STUDIO:
        raise HTTPException(status_code=400, detail="Character generation is only available in Generative Studio.")
    try:
        return deps.character_studio_service().generate_character_set(
            project,
            count=payload.count,
            style_note=payload.style_note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{project_id}/sources")
def list_project_sources(project_id: str):
    _get_project_or_404(project_id)
    return {"project_id": project_id, "sources": deps.clip_remix_service().list_project_sources(project_id)}


@router.post("/{project_id}/sources")
def create_project_source(project_id: str, payload: CreateProjectSourceRequest):
    _get_project_or_404(project_id)
    try:
        source = deps.clip_remix_service().create_source(
            project_id=project_id,
            title=payload.title,
            rights_confirmed=payload.rights_confirmed,
            asset_id=payload.asset_id,
            youtube_url=payload.youtube_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"project_id": project_id, "source": source}


@router.patch("/{project_id}/sources/{source_id}")
def update_project_source(project_id: str, source_id: str, payload: UpdateProjectSourceRequest):
    _get_project_or_404(project_id)
    try:
        source = deps.clip_remix_service().update_project_source(
            project_id=project_id,
            source_id=source_id,
            title=payload.title,
            youtube_url=payload.youtube_url,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"project_id": project_id, "source": source}


@router.delete("/{project_id}/sources/{source_id}")
def delete_project_source(project_id: str, source_id: str):
    _get_project_or_404(project_id)
    try:
        result = deps.clip_remix_service().delete_project_source(project_id=project_id, source_id=source_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"project_id": project_id, **result}


@router.post("/{project_id}/clip-jobs/analyze")
def analyze_clip_source(project_id: str, payload: AnalyzeClipJobRequest):
    _get_project_or_404(project_id)
    try:
        clip_job = deps.clip_remix_service().analyze_source(
            project_id=project_id,
            source_id=payload.source_id,
            preferred_clip_count=payload.preferred_clip_count,
            analysis_mode=payload.analysis_mode,
            framing_mode=payload.framing_mode,
            subtitle_preset=payload.subtitle_preset,
            min_clip_seconds=payload.min_clip_seconds,
            max_clip_seconds=payload.max_clip_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return clip_job


@router.get("/{project_id}/clip-jobs")
def list_project_clip_jobs(project_id: str):
    _get_project_or_404(project_id)
    jobs = [job for job in deps.clip_job_repository().list() if job.project_id == project_id]
    return {"project_id": project_id, "clip_jobs": jobs}


@router.get("/{project_id}/render-jobs")
def list_project_render_jobs(project_id: str):
    _get_project_or_404(project_id)
    jobs = [job for job in deps.render_job_repository().list() if job.project_id == project_id]
    jobs.sort(key=lambda item: item.updated_at, reverse=True)
    return {"project_id": project_id, "render_jobs": jobs}


@router.get("/{project_id}/publish-jobs")
def list_project_publish_jobs(project_id: str):
    _get_project_or_404(project_id)
    jobs = [job for job in deps.publish_job_repository().list() if job.project_id == project_id]
    jobs.sort(key=lambda item: item.updated_at, reverse=True)
    return {"project_id": project_id, "publish_jobs": jobs}


@router.post("/{project_id}/outputs/publish")
def publish_project_output(project_id: str, payload: PublishOutputRequest):
    _get_project_or_404(project_id)
    try:
        return deps.publishing_service().publish_output(
            project_id=project_id,
            output_id=payload.output_id,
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


@router.post("/{project_id}/ideas/generate")
def generate_ideas(project_id: str, payload: GenerateIdeasRequest):
    project = _get_project_or_404(project_id)
    if project.recipe_family == RecipeFamily.AUTO_AI_MODE:
        deps.trend_research_service().refresh_project_research(project)
        deps.project_service().save_project(project)
    ideas = deps.story_engine_service().generate_episode_ideas(
        project,
        count=payload.count,
        format_types=payload.format_types,
        narrator_modes=[item.value for item in payload.narrator_modes] if payload.narrator_modes else None,
        tone_modes=[item.value for item in payload.tone_modes] if payload.tone_modes else None,
        duration_bands=[item.value for item in payload.duration_bands] if payload.duration_bands else None,
        hook_styles=[item.value for item in payload.hook_styles] if payload.hook_styles else None,
    )
    for idea in ideas:
        deps.idea_repository().save(idea)
    return {"project_id": project_id, "ideas": ideas}


@router.post("/{project_id}/episodes/create")
def create_episode(project_id: str, payload: CreateEpisodeRequest):
    project = _get_project_or_404(project_id)
    return _create_episode_from_payload(project, payload)


@router.post("/{project_id}/episodes/create-variants")
def create_variants(project_id: str, payload: CreateVariantsRequest):
    project = _get_project_or_404(project_id)
    idea = deps.idea_repository().get(payload.idea_id)
    if not idea:
        raise HTTPException(status_code=404, detail="Episode idea not found")
    if idea.project_id != project_id:
        raise HTTPException(status_code=400, detail="Episode idea does not belong to this project")

    experiment_config = ExperimentConfig(
        project_id=project_id,
        name=payload.experiment_name,
        description=payload.description,
        dimensions=payload.dimensions,
        max_variants=payload.max_variants,
    )
    deps.experiment_service().save_config(experiment_config)
    variants = deps.experiment_service().create_variants(project, idea, experiment_config)
    for variant in variants:
        deps.variant_repository().save(variant)
    return {"project_id": project_id, "experiment": experiment_config, "variants": variants}
