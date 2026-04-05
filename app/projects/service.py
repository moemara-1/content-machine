from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

from app.assets.service import AssetService
from app.config.settings import Settings
from app.models.common import ContentMode, ProjectFeature, RecipeFamily
from app.models.project import ContentProject, ProjectRecipeProfile
from app.projects.samples import build_ai_wars_project, build_generic_project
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
    ProjectAssetRepository,
    ProjectRepository,
    ProjectSourceRepository,
    PublishJobRepository,
    RenderJobRepository,
    SceneTemplateRepository,
    ShowRepository,
)


class ProjectService:
    def __init__(
        self,
        repository: ProjectRepository,
        asset_service: AssetService | None = None,
        *,
        settings: Settings | None = None,
        show_repository: ShowRepository | None = None,
        idea_repository: EpisodeIdeaRepository | None = None,
        episode_repository: EpisodeRepository | None = None,
        variant_repository: EpisodeVariantRepository | None = None,
        render_job_repository: RenderJobRepository | None = None,
        publish_job_repository: PublishJobRepository | None = None,
        clip_job_repository: ClipJobRepository | None = None,
        project_asset_repository: ProjectAssetRepository | None = None,
        project_source_repository: ProjectSourceRepository | None = None,
        character_asset_repository: CharacterAssetRepository | None = None,
        scene_template_repository: SceneTemplateRepository | None = None,
        animation_preset_repository: AnimationPresetRepository | None = None,
        asset_bundle_repository: AssetBundleRepository | None = None,
        experiment_config_repository: ExperimentConfigRepository | None = None,
        experiment_result_repository: ExperimentResultRepository | None = None,
        performance_metric_repository: PerformanceMetricRepository | None = None,
        performance_insight_repository: PerformanceInsightRepository | None = None,
    ) -> None:
        self.repository = repository
        self.asset_service = asset_service
        self.settings = settings
        self.show_repository = show_repository
        self.idea_repository = idea_repository
        self.episode_repository = episode_repository
        self.variant_repository = variant_repository
        self.render_job_repository = render_job_repository
        self.publish_job_repository = publish_job_repository
        self.clip_job_repository = clip_job_repository
        self.project_asset_repository = project_asset_repository
        self.project_source_repository = project_source_repository
        self.character_asset_repository = character_asset_repository
        self.scene_template_repository = scene_template_repository
        self.animation_preset_repository = animation_preset_repository
        self.asset_bundle_repository = asset_bundle_repository
        self.experiment_config_repository = experiment_config_repository
        self.experiment_result_repository = experiment_result_repository
        self.performance_metric_repository = performance_metric_repository
        self.performance_insight_repository = performance_insight_repository

    def create_project(
        self,
        *,
        name: str,
        content_mode: ContentMode,
        project_feature: ProjectFeature | None = None,
        recipe_family: RecipeFamily | None = None,
        preset_id: str | None = None,
        bootstrap_sample: bool = True,
        overrides: dict[str, Any] | None = None,
    ) -> ContentProject:
        if bootstrap_sample and preset_id == "ai_wars":
            project = build_ai_wars_project(name=name)
        elif bootstrap_sample:
            project = build_generic_project(name=name, content_mode=content_mode)
        else:
            project = build_generic_project(name=name, content_mode=content_mode)
            project.notes.append("Created without sample-specific preset overrides.")
        if recipe_family is not None:
            project.recipe_family = recipe_family
        project.project_feature = self.project_feature_for(recipe_family=project.recipe_family, content_mode=content_mode, explicit=project_feature)
        if overrides:
            project = project.model_copy(update=overrides)
        saved_project = self.repository.save(project)
        if self.asset_service:
            self.asset_service.bootstrap_project_assets(saved_project)
        return saved_project

    def create_project_from_brief(
        self,
        *,
        name: str,
        project_feature: ProjectFeature | None,
        recipe_family: RecipeFamily,
        master_brief: str,
        attachment_asset_ids: list[str] | None = None,
        reference_urls: list[str] | None = None,
        overrides: dict[str, Any] | None = None,
    ) -> ContentProject:
        content_mode = self.content_mode_for_recipe_family(recipe_family)
        project = self.create_project(
            name=name,
            content_mode=content_mode,
            project_feature=project_feature,
            recipe_family=recipe_family,
            preset_id="ai_wars" if recipe_family == RecipeFamily.SERIES_3D and name.lower() == "ai wars" else None,
            bootstrap_sample=True,
            overrides=overrides,
        )
        project.recipe_profile = ProjectRecipeProfile(
            master_brief=master_brief,
            attachment_asset_ids=attachment_asset_ids or [],
            reference_urls=reference_urls or [],
            tone_rules=project.brand_rules[:3],
            platform_goals=[platform.value for platform in project.platform_targets],
            model_defaults={
                "image_provider": project.provider_preferences.image_provider_name,
                "video_provider": project.provider_preferences.video_provider_name,
            },
            publish_defaults={
                "manual_first": True,
                "provider_name": "tiktok_n8n_manual",
            },
            notes=["Initialized from master brief."],
        )
        return self.save_project(project)

    def save_project(self, project: ContentProject) -> ContentProject:
        return self.repository.save(project)

    def get_project(self, project_id: str) -> ContentProject | None:
        return self.repository.get(project_id)

    def list_projects(self, *, include_dev: bool = False) -> list[ContentProject]:
        projects = self.repository.list()
        if include_dev:
            return projects
        return [project for project in projects if not self.is_dev_project(project)]

    def delete_project(self, project_id: str) -> dict[str, object]:
        project = self.repository.get(project_id)
        if not project:
            raise ValueError("Project not found.")

        deleted_files = 0
        deleted_directories = 0

        ideas = [idea for idea in self.idea_repository.list()] if self.idea_repository else []
        episodes = [episode for episode in self.episode_repository.list()] if self.episode_repository else []
        variants = [variant for variant in self.variant_repository.list()] if self.variant_repository else []
        render_jobs = [job for job in self.render_job_repository.list()] if self.render_job_repository else []
        publish_jobs = [job for job in self.publish_job_repository.list()] if self.publish_job_repository else []
        clip_jobs = [job for job in self.clip_job_repository.list()] if self.clip_job_repository else []
        project_assets = [asset for asset in self.project_asset_repository.list()] if self.project_asset_repository else []
        project_sources = [source for source in self.project_source_repository.list()] if self.project_source_repository else []
        character_assets = [asset for asset in self.character_asset_repository.list()] if self.character_asset_repository else []
        scene_templates = [template for template in self.scene_template_repository.list()] if self.scene_template_repository else []
        animation_presets = [preset for preset in self.animation_preset_repository.list()] if self.animation_preset_repository else []
        asset_bundles = [bundle for bundle in self.asset_bundle_repository.list()] if self.asset_bundle_repository else []
        experiment_configs = [config for config in self.experiment_config_repository.list()] if self.experiment_config_repository else []
        experiment_results = [result for result in self.experiment_result_repository.list()] if self.experiment_result_repository else []
        performance_metrics = [metric for metric in self.performance_metric_repository.list()] if self.performance_metric_repository else []
        performance_insights = [insight for insight in self.performance_insight_repository.list()] if self.performance_insight_repository else []

        ideas = [idea for idea in ideas if idea.project_id == project_id]
        episodes = [episode for episode in episodes if episode.project_id == project_id]
        variants = [variant for variant in variants if variant.project_id == project_id]
        render_jobs = [job for job in render_jobs if job.project_id == project_id]
        publish_jobs = [job for job in publish_jobs if job.project_id == project_id]
        clip_jobs = [job for job in clip_jobs if job.project_id == project_id]
        project_assets = [asset for asset in project_assets if asset.project_id == project_id]
        project_sources = [source for source in project_sources if source.project_id == project_id]
        character_assets = [asset for asset in character_assets if asset.project_id == project_id]
        scene_templates = [template for template in scene_templates if template.project_id == project_id]
        animation_presets = [preset for preset in animation_presets if preset.project_id == project_id]
        asset_bundles = [bundle for bundle in asset_bundles if bundle.project_id == project_id]
        experiment_configs = [config for config in experiment_configs if config.project_id == project_id]
        experiment_results = [result for result in experiment_results if result.project_id == project_id]
        performance_metrics = [metric for metric in performance_metrics if metric.project_id == project_id]
        performance_insights = [insight for insight in performance_insights if insight.project_id == project_id]

        for asset in project_assets:
            deleted_files += int(self._delete_path(asset.path))
        for asset in character_assets:
            for reference_path in asset.reference_paths:
                deleted_files += int(self._delete_path(reference_path))

        for source in project_sources:
            deleted_files += int(self._delete_path(source.local_media_path))
            deleted_files += int(self._delete_path(source.transcript_path))
            if source.kind.value == "youtube_url" and self.settings:
                deleted_directories += int(
                    self._delete_tree(self.settings.data_dir / "sources" / "youtube" / source.source_id)
                )

        for clip_job in clip_jobs:
            for output_path in clip_job.output_video_paths:
                deleted_files += int(self._delete_path(output_path))
            if self.settings:
                deleted_directories += int(
                    self._delete_tree(self.settings.output_dir / "clip_exports" / project_id / clip_job.clip_job_id)
                )

        for render_job in render_jobs:
            deleted_files += int(self._delete_path(render_job.output_video_path))
            render_dir = (
                render_job.metadata.get("render_dir")
                if isinstance(render_job.metadata, dict)
                else None
            ) or (
                render_job.asset_manifest.get("render_dir")
                if isinstance(render_job.asset_manifest, dict)
                else None
            )
            deleted_directories += int(self._delete_tree(render_dir))

        if self.settings:
            deleted_directories += int(self._delete_tree(self.settings.data_dir / "uploads" / project_id))
            deleted_directories += int(self._delete_tree(self.settings.output_dir / "clip_exports" / project_id))
            for episode in episodes:
                deleted_directories += int(self._delete_tree(self.settings.output_dir / "renders" / episode.episode_id))

        for repository, models, id_field in (
            (self.performance_metric_repository, performance_metrics, "metric_id"),
            (self.performance_insight_repository, performance_insights, "insight_id"),
            (self.experiment_result_repository, experiment_results, "result_id"),
            (self.experiment_config_repository, experiment_configs, "experiment_id"),
            (self.asset_bundle_repository, asset_bundles, "bundle_id"),
            (self.animation_preset_repository, animation_presets, "animation_preset_id"),
            (self.scene_template_repository, scene_templates, "scene_template_id"),
            (self.character_asset_repository, character_assets, "character_asset_id"),
            (self.project_asset_repository, project_assets, "asset_id"),
            (self.project_source_repository, project_sources, "source_id"),
            (self.clip_job_repository, clip_jobs, "clip_job_id"),
            (self.publish_job_repository, publish_jobs, "publish_job_id"),
            (self.render_job_repository, render_jobs, "render_job_id"),
            (self.variant_repository, variants, "variant_id"),
            (self.episode_repository, episodes, "episode_id"),
            (self.idea_repository, ideas, "idea_id"),
        ):
            if not repository:
                continue
            for model in models:
                repository.delete(getattr(model, id_field))

        if self.show_repository:
            self.show_repository.delete(project_id)
        self.repository.delete(project_id)

        return {
            "project_id": project_id,
            "deleted": True,
            "deleted_counts": {
                "ideas": len(ideas),
                "episodes": len(episodes),
                "variants": len(variants),
                "render_jobs": len(render_jobs),
                "publish_jobs": len(publish_jobs),
                "clip_jobs": len(clip_jobs),
                "project_assets": len(project_assets),
                "project_sources": len(project_sources),
                "character_assets": len(character_assets),
                "scene_templates": len(scene_templates),
                "animation_presets": len(animation_presets),
                "asset_bundles": len(asset_bundles),
                "experiment_configs": len(experiment_configs),
                "experiment_results": len(experiment_results),
                "performance_metrics": len(performance_metrics),
                "performance_insights": len(performance_insights),
                "files": deleted_files,
                "directories": deleted_directories,
            },
        }

    def content_mode_for_recipe_family(self, recipe_family: RecipeFamily) -> ContentMode:
        mapping = {
            RecipeFamily.SERIES_3D: ContentMode.FICTIONAL_SERIES,
            RecipeFamily.CLIP_REMIX: ContentMode.CLIP_REMIX_REACTION,
            RecipeFamily.MEME_VIDEO: ContentMode.MEME_SKETCH,
            RecipeFamily.CUSTOM_MODE: ContentMode.CUSTOM_SHORTS,
            RecipeFamily.AUTO_AI_MODE: ContentMode.AUTO_AI_SHORTS,
        }
        return mapping[recipe_family]

    def project_feature_for(
        self,
        *,
        recipe_family: RecipeFamily | None,
        content_mode: ContentMode,
        explicit: ProjectFeature | None = None,
    ) -> ProjectFeature:
        if explicit is not None:
            return explicit
        if recipe_family == RecipeFamily.CLIP_REMIX or content_mode == ContentMode.CLIP_REMIX_REACTION:
            return ProjectFeature.CLIP_REMIX_STUDIO
        return ProjectFeature.GENERATIVE_STUDIO

    def _delete_tree(self, path_value: str | Path | None) -> bool:
        path = self._safe_path(path_value)
        if not path or not path.exists() or not path.is_dir():
            return False
        shutil.rmtree(path, ignore_errors=True)
        return True

    def _delete_path(self, path_value: str | Path | None) -> bool:
        path = self._safe_path(path_value)
        if not path or not path.exists() or not path.is_file():
            return False
        path.unlink(missing_ok=True)
        return True

    def is_dev_project(self, project: ContentProject) -> bool:
        text = " ".join(
            filter(
                None,
                [
                    project.name,
                    *(project.notes or []),
                    *(project.recipe_profile.notes or []),
                ],
            )
        )
        return bool(re.search(r"\b(smoke|sample|test|fixture|debug|sandbox)\b", text, re.IGNORECASE))

    def _safe_path(self, path_value: str | Path | None) -> Path | None:
        if not path_value or not self.settings:
            return None
        candidate = Path(path_value).expanduser()
        try:
            resolved = candidate.resolve(strict=False)
        except OSError:
            return None
        safe_roots = [self.settings.data_dir.resolve(strict=False), self.settings.output_dir.resolve(strict=False)]
        if any(self._is_relative_to(resolved, root) for root in safe_roots):
            return resolved
        return None

    def _is_relative_to(self, path: Path, root: Path) -> bool:
        try:
            path.relative_to(root)
            return True
        except ValueError:
            return False
