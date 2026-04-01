from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.api import deps
from app.api.routes.projects import _create_episode_from_payload
from app.api.schemas import CreateEpisodeRequest, CreateShowRequest, CreateVariantsRequest, GenerateIdeasRequest
from app.models.assets import HeroCharacterAssetBlueprint
from app.models.experiments import ExperimentConfig
from app.models.project import ContentProject

router = APIRouter(prefix="/shows", tags=["shows"])


def _get_show_project_or_404(show_id: str) -> ContentProject:
    project = deps.show_service().get_project(show_id)
    if not project:
        raise HTTPException(status_code=404, detail="Show not found")
    return project


@router.post("")
def create_show(payload: CreateShowRequest):
    return deps.show_service().create_show(
        title=payload.title,
        preset_id=payload.preset_id,
        bootstrap_sample=payload.bootstrap_sample,
        overrides=payload.overrides,
    )


@router.get("/{show_id}")
def get_show(show_id: str):
    show = deps.show_service().get_show(show_id)
    if not show:
        raise HTTPException(status_code=404, detail="Show not found")
    return show


@router.post("/{show_id}/ideas/generate")
def generate_ideas(show_id: str, payload: GenerateIdeasRequest):
    project = _get_show_project_or_404(show_id)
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
    return {"show_id": show_id, "project_id": project.project_id, "ideas": ideas}


@router.post("/{show_id}/episodes/create")
def create_episode(show_id: str, payload: CreateEpisodeRequest):
    project = _get_show_project_or_404(show_id)
    return _create_episode_from_payload(project, payload)


@router.post("/{show_id}/episodes/create-variants")
def create_variants(show_id: str, payload: CreateVariantsRequest):
    project = _get_show_project_or_404(show_id)
    idea = deps.idea_repository().get(payload.idea_id)
    if not idea:
        raise HTTPException(status_code=404, detail="Episode idea not found")
    if idea.project_id != project.project_id:
        raise HTTPException(status_code=400, detail="Episode idea does not belong to this show")

    experiment_config = ExperimentConfig(
        project_id=project.project_id,
        name=payload.experiment_name,
        description=payload.description,
        dimensions=payload.dimensions,
        max_variants=payload.max_variants,
    )
    deps.experiment_service().save_config(experiment_config)
    variants = deps.experiment_service().create_variants(project, idea, experiment_config)
    for variant in variants:
        deps.variant_repository().save(variant)
    return {"show_id": show_id, "project_id": project.project_id, "experiment": experiment_config, "variants": variants}


@router.post("/{show_id}/assets/hero-character/bootstrap")
def bootstrap_hero_character_asset(show_id: str, payload: HeroCharacterAssetBlueprint, force: bool = False):
    project = _get_show_project_or_404(show_id)
    return deps.asset_service().bootstrap_hero_character_asset(project, payload, force=force)
