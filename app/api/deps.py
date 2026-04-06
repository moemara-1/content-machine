from __future__ import annotations

from functools import lru_cache

from app.analytics.service import AnalyticsService
from app.assets.assembly import AssetAssemblyService
from app.assets.hero_generation import HeroAssetPlanningService
from app.assets.service import AssetService
from app.briefing.service import BriefingService
from app.characters.service import CharacterStudioService
from app.config.settings import Settings, get_settings
from app.continuity.service import ContinuityService
from app.experiments.service import ExperimentService
from app.projects.service import ProjectService
from app.providers.registry import ProviderRegistry
from app.publishing.service import PublishingService
from app.research.service import TrendResearchService
from app.rendering.assembler import VideoAssembler
from app.remix.service import ClipRemixService
from app.scoring.service import ScoreService
from app.show_bible.service import ShowBibleService
from app.storage.repositories import (
    AnimationPresetRepository,
    AssetBundleRepository,
    CharacterAssetRepository,
    ClipJobRepository,
    EpisodeIdeaRepository,
    EpisodeRepository,
    EpisodeVariantRepository,
    ExperimentConfigRepository,
    ExperimentResultRepository,
    PerformanceInsightRepository,
    PerformanceMetricRepository,
    ProjectRepository,
    ProjectAssetRepository,
    ProjectSourceRepository,
    PublishJobRepository,
    RenderJobRepository,
    SceneTemplateRepository,
    ShowRepository,
)
from app.story_engine.originality import OriginalityGuardrailService
from app.story_engine.service import StoryEngineService
from app.workers.orchestrator import PipelineOrchestrator


@lru_cache
def settings() -> Settings:
    return get_settings()


@lru_cache
def provider_registry() -> ProviderRegistry:
    return ProviderRegistry(settings())


@lru_cache
def show_repository() -> ShowRepository:
    return ShowRepository(settings().data_dir)


@lru_cache
def project_repository() -> ProjectRepository:
    return ProjectRepository(settings().data_dir)


@lru_cache
def idea_repository() -> EpisodeIdeaRepository:
    return EpisodeIdeaRepository(settings().data_dir)


@lru_cache
def episode_repository() -> EpisodeRepository:
    return EpisodeRepository(settings().data_dir)


@lru_cache
def variant_repository() -> EpisodeVariantRepository:
    return EpisodeVariantRepository(settings().data_dir)


@lru_cache
def render_job_repository() -> RenderJobRepository:
    return RenderJobRepository(settings().data_dir)


@lru_cache
def publish_job_repository() -> PublishJobRepository:
    return PublishJobRepository(settings().data_dir)


@lru_cache
def clip_job_repository() -> ClipJobRepository:
    return ClipJobRepository(settings().data_dir)


@lru_cache
def experiment_config_repository() -> ExperimentConfigRepository:
    return ExperimentConfigRepository(settings().data_dir)


@lru_cache
def experiment_result_repository() -> ExperimentResultRepository:
    return ExperimentResultRepository(settings().data_dir)


@lru_cache
def performance_metric_repository() -> PerformanceMetricRepository:
    return PerformanceMetricRepository(settings().data_dir)


@lru_cache
def performance_insight_repository() -> PerformanceInsightRepository:
    return PerformanceInsightRepository(settings().data_dir)


@lru_cache
def character_asset_repository() -> CharacterAssetRepository:
    return CharacterAssetRepository(settings().data_dir)


@lru_cache
def project_asset_repository() -> ProjectAssetRepository:
    return ProjectAssetRepository(settings().data_dir)


@lru_cache
def project_source_repository() -> ProjectSourceRepository:
    return ProjectSourceRepository(settings().data_dir)


@lru_cache
def scene_template_repository() -> SceneTemplateRepository:
    return SceneTemplateRepository(settings().data_dir)


@lru_cache
def animation_preset_repository() -> AnimationPresetRepository:
    return AnimationPresetRepository(settings().data_dir)


@lru_cache
def asset_bundle_repository() -> AssetBundleRepository:
    return AssetBundleRepository(settings().data_dir)


@lru_cache
def asset_service() -> AssetService:
    return AssetService(
        character_asset_repository(),
        scene_template_repository(),
        animation_preset_repository(),
        asset_bundle_repository(),
    )


@lru_cache
def asset_assembly_service() -> AssetAssemblyService:
    return AssetAssemblyService(asset_service())


@lru_cache
def hero_asset_planning_service() -> HeroAssetPlanningService:
    return HeroAssetPlanningService(
        asset_service(),
        provider_registry(),
        settings(),
    )


@lru_cache
def character_studio_service() -> CharacterStudioService:
    return CharacterStudioService(
        project_service(),
        character_asset_repository(),
        provider_registry(),
        settings().output_dir,
    )


@lru_cache
def continuity_service() -> ContinuityService:
    return ContinuityService()


@lru_cache
def originality_guard() -> OriginalityGuardrailService:
    return OriginalityGuardrailService()


@lru_cache
def score_service() -> ScoreService:
    return ScoreService(originality_guard(), continuity_service())


@lru_cache
def project_service() -> ProjectService:
    return ProjectService(
        project_repository(),
        asset_service(),
        settings=settings(),
        show_repository=show_repository(),
        idea_repository=idea_repository(),
        episode_repository=episode_repository(),
        variant_repository=variant_repository(),
        render_job_repository=render_job_repository(),
        publish_job_repository=publish_job_repository(),
        clip_job_repository=clip_job_repository(),
        project_asset_repository=project_asset_repository(),
        project_source_repository=project_source_repository(),
        character_asset_repository=character_asset_repository(),
        scene_template_repository=scene_template_repository(),
        animation_preset_repository=animation_preset_repository(),
        asset_bundle_repository=asset_bundle_repository(),
        experiment_config_repository=experiment_config_repository(),
        experiment_result_repository=experiment_result_repository(),
        performance_metric_repository=performance_metric_repository(),
        performance_insight_repository=performance_insight_repository(),
    )


@lru_cache
def briefing_service() -> BriefingService:
    return BriefingService(
        project_service(),
        story_engine_service(),
        idea_repository(),
        trend_research_service(),
    )


@lru_cache
def clip_remix_service() -> ClipRemixService:
    return ClipRemixService(
        settings(),
        project_repository(),
        project_asset_repository(),
        project_source_repository(),
        clip_job_repository(),
        provider_registry().get_script_provider(),
    )


@lru_cache
def show_service() -> ShowBibleService:
    return ShowBibleService(project_service(), show_repository())


@lru_cache
def story_engine_service() -> StoryEngineService:
    return StoryEngineService(
        continuity_service(),
        score_service(),
        originality_guard(),
        provider_registry().get_script_provider(),
    )


@lru_cache
def trend_research_service() -> TrendResearchService:
    return TrendResearchService(settings())


@lru_cache
def experiment_service() -> ExperimentService:
    return ExperimentService(
        experiment_config_repository(),
        experiment_result_repository(),
        score_service(),
    )


@lru_cache
def analytics_service() -> AnalyticsService:
    return AnalyticsService(performance_metric_repository(), performance_insight_repository())


@lru_cache
def video_assembler() -> VideoAssembler:
    return VideoAssembler(
        render_job_repository(),
        provider_registry(),
        settings().output_dir,
        settings(),
        asset_service(),
        asset_assembly_service(),
        project_repository(),
        episode_repository(),
    )


@lru_cache
def publishing_service() -> PublishingService:
    return PublishingService(
        publish_job_repository(),
        render_job_repository(),
        clip_job_repository(),
        project_repository(),
        episode_repository(),
        project_source_repository(),
        provider_registry(),
    )


@lru_cache
def orchestrator() -> PipelineOrchestrator:
    return PipelineOrchestrator(
        project_service(),
        story_engine_service(),
        experiment_service(),
        analytics_service(),
        video_assembler(),
        publishing_service(),
        idea_repository(),
        variant_repository(),
        episode_repository(),
    )


def clear_runtime_caches() -> None:
    get_settings.cache_clear()
    settings.cache_clear()
    provider_registry.cache_clear()
    hero_asset_planning_service.cache_clear()
    character_studio_service.cache_clear()
    project_service.cache_clear()
    briefing_service.cache_clear()
    clip_remix_service.cache_clear()
    story_engine_service.cache_clear()
    video_assembler.cache_clear()
    publishing_service.cache_clear()
    orchestrator.cache_clear()
