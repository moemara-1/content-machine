from __future__ import annotations

from app.analytics.service import AnalyticsService
from app.api.schemas import CreateEpisodeRequest, GenerateIdeasRequest
from app.experiments.service import ExperimentService
from app.models.common import VisualMode, VisualStyle
from app.models.episode import Episode
from app.projects.service import ProjectService
from app.publishing.service import PublishingService
from app.rendering.assembler import VideoAssembler
from app.storage.repositories import EpisodeIdeaRepository, EpisodeRepository, EpisodeVariantRepository
from app.story_engine.service import StoryEngineService


class PipelineOrchestrator:
    def __init__(
        self,
        project_service: ProjectService,
        story_engine: StoryEngineService,
        experiment_service: ExperimentService,
        analytics_service: AnalyticsService,
        video_assembler: VideoAssembler,
        publishing_service: PublishingService,
        idea_repository: EpisodeIdeaRepository,
        variant_repository: EpisodeVariantRepository,
        episode_repository: EpisodeRepository,
    ) -> None:
        self.project_service = project_service
        self.story_engine = story_engine
        self.experiment_service = experiment_service
        self.analytics_service = analytics_service
        self.video_assembler = video_assembler
        self.publishing_service = publishing_service
        self.idea_repository = idea_repository
        self.variant_repository = variant_repository
        self.episode_repository = episode_repository

    def produce_episode(self, project_id: str, idea_request: GenerateIdeasRequest, create_request: CreateEpisodeRequest) -> Episode:
        project = self.project_service.get_project(project_id)
        if not project:
            raise ValueError(f"Unknown project: {project_id}")

        ideas = self.story_engine.generate_episode_ideas(
            project,
            count=idea_request.count,
            format_types=idea_request.format_types,
            narrator_modes=[item.value for item in idea_request.narrator_modes] if idea_request.narrator_modes else None,
            tone_modes=[item.value for item in idea_request.tone_modes] if idea_request.tone_modes else None,
            duration_bands=[item.value for item in idea_request.duration_bands] if idea_request.duration_bands else None,
            hook_styles=[item.value for item in idea_request.hook_styles] if idea_request.hook_styles else None,
        )
        for idea in ideas:
            self.idea_repository.save(idea)

        selected = self.story_engine.select_best_idea(ideas)
        episode = self.story_engine.create_episode(
            project,
            selected,
            visual_mode=create_request.visual_mode or VisualMode.CHEAP,
            visual_style=create_request.visual_style or VisualStyle.GLOSSY_STYLIZED,
        )
        return self.episode_repository.save(episode)
