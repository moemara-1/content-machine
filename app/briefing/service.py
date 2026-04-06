from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.models.common import RecipeFamily
from app.models.episode import EpisodeIdea
from app.models.project import ContentProject
from app.projects.service import ProjectService
from app.research.service import TrendResearchService
from app.storage.repositories import EpisodeIdeaRepository
from app.story_engine.service import StoryEngineService


class BriefingService:
    def __init__(
        self,
        project_service: ProjectService,
        story_engine_service: StoryEngineService,
        idea_repository: EpisodeIdeaRepository,
        trend_research_service: TrendResearchService,
    ) -> None:
        self.project_service = project_service
        self.story_engine_service = story_engine_service
        self.idea_repository = idea_repository
        self.trend_research_service = trend_research_service

    def create_project_from_brief(
        self,
        *,
        name: str,
        project_feature=None,
        recipe_family: RecipeFamily,
        master_brief: str,
        attachment_asset_ids: list[str] | None = None,
        reference_urls: list[str] | None = None,
        feature_defaults: dict[str, Any] | None = None,
        overrides: dict[str, Any] | None = None,
        initial_idea_count: int = 4,
    ) -> dict[str, Any]:
        project = self.project_service.create_project_from_brief(
            name=name,
            project_feature=project_feature,
            recipe_family=recipe_family,
            master_brief=master_brief,
            attachment_asset_ids=attachment_asset_ids,
            reference_urls=reference_urls,
            overrides=overrides,
        )
        ideas: list[EpisodeIdea] = []
        if recipe_family == RecipeFamily.AUTO_AI_MODE:
            self.trend_research_service.refresh_project_research(project)
        if recipe_family in {RecipeFamily.SERIES_3D, RecipeFamily.MEME_VIDEO, RecipeFamily.CUSTOM_MODE, RecipeFamily.AUTO_AI_MODE}:
            ideas = self.story_engine_service.generate_episode_ideas(project, count=initial_idea_count)
            for idea in ideas:
                self.idea_repository.save(idea)
        if feature_defaults:
            project.recipe_profile.model_defaults.update(feature_defaults)
        project.notes.append(f"Brief parsed on {datetime.now(timezone.utc).isoformat()}.")
        self.project_service.save_project(project)
        return {
            "project": project,
            "recipe": project.recipe_profile,
            "ideas": ideas,
            "next_actions": self._next_actions_for_recipe_family(recipe_family),
        }

    def refine_project_brief(
        self,
        project: ContentProject,
        *,
        master_brief: str | None = None,
        attachment_asset_ids: list[str] | None = None,
        reference_urls: list[str] | None = None,
        note: str | None = None,
        regenerate_ideas: bool = False,
        initial_idea_count: int = 4,
    ) -> dict[str, Any]:
        if master_brief:
            project.recipe_profile.master_brief = master_brief
        if attachment_asset_ids is not None:
            project.recipe_profile.attachment_asset_ids = attachment_asset_ids
        if reference_urls is not None:
            project.recipe_profile.reference_urls = reference_urls
        if note:
            project.recipe_profile.notes.append(note)
        project.recipe_profile.last_refined_at = datetime.now(timezone.utc).isoformat()
        self.project_service.save_project(project)

        ideas: list[EpisodeIdea] = []
        if regenerate_ideas and project.recipe_family == RecipeFamily.AUTO_AI_MODE:
            self.trend_research_service.refresh_project_research(project)
        if regenerate_ideas and project.recipe_family in {
            RecipeFamily.SERIES_3D,
            RecipeFamily.MEME_VIDEO,
            RecipeFamily.CUSTOM_MODE,
            RecipeFamily.AUTO_AI_MODE,
        }:
            ideas = self.story_engine_service.generate_episode_ideas(project, count=initial_idea_count)
            for idea in ideas:
                self.idea_repository.save(idea)
        return {
            "project": project,
            "recipe": project.recipe_profile,
            "ideas": ideas,
        }

    def _next_actions_for_recipe_family(self, recipe_family: RecipeFamily) -> list[str]:
        if recipe_family == RecipeFamily.CLIP_REMIX:
            return [
                "Upload a source clip or add a YouTube URL.",
                "Run clip analysis to generate viral candidate cuts.",
            ]
        if recipe_family == RecipeFamily.MEME_VIDEO:
            return [
                "Generate the constant cast first so the same characters stay visible throughout the lab.",
                "Use that locked cast to generate concept batches and create drafts.",
            ]
        if recipe_family == RecipeFamily.CUSTOM_MODE:
            return [
                "Generate the constant cast first so later drafts stay visually consistent.",
                "Use that cast to generate custom plot ideas and create a draft.",
            ]
        if recipe_family == RecipeFamily.AUTO_AI_MODE:
            return [
                "Generate the constant cast first so Auto AI ideas can reuse the same characters.",
                "Then review the trend-backed ideas, create a draft, and move it toward render plus publish.",
            ]
        return [
            "Generate the constant cast first so the show keeps the same named characters.",
            "Then generate plot ideas, create an episode draft, and inspect the prompt packet before render spend.",
        ]
