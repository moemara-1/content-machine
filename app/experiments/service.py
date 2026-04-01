from __future__ import annotations

from itertools import islice, product

from app.models.common import DurationBand, HookStyle, NarratorMode, ToneMode, VisualMode, VisualStyle, VisualPipelineType
from app.models.episode import EpisodeIdea, EpisodeVariant
from app.models.experiments import ExperimentConfig, ExperimentResult
from app.models.project import ContentProject
from app.scoring.service import ScoreService
from app.storage.repositories import ExperimentConfigRepository, ExperimentResultRepository


class ExperimentService:
    def __init__(
        self,
        config_repository: ExperimentConfigRepository,
        result_repository: ExperimentResultRepository,
        score_service: ScoreService,
    ) -> None:
        self.config_repository = config_repository
        self.result_repository = result_repository
        self.score_service = score_service

    def save_config(self, config: ExperimentConfig) -> ExperimentConfig:
        return self.config_repository.save(config)

    def create_variants(self, project: ContentProject, idea: EpisodeIdea, config: ExperimentConfig) -> list[EpisodeVariant]:
        dimension_names = [dimension.name for dimension in config.dimensions]
        dimension_values = [dimension.values for dimension in config.dimensions]
        variants: list[EpisodeVariant] = []

        for combo in islice(product(*dimension_values), config.max_variants):
            updates = dict(zip(dimension_names, combo, strict=True))
            variant = EpisodeVariant(
                project_id=project.project_id,
                content_mode=project.content_mode,
                episode_idea_id=idea.idea_id,
                title=f"{idea.title} [{', '.join(combo)}]",
                format_type=updates.get("format_type", idea.format_type),
                narrator_mode=NarratorMode(updates.get("narrator_mode", idea.narrator_mode.value)),
                tone_mode=ToneMode(updates.get("tone_mode", idea.tone_mode.value)),
                duration_band=DurationBand(updates.get("duration_band", idea.duration_band.value)),
                visual_mode=VisualMode(updates.get("visual_mode", VisualMode.CHEAP.value)),
                visual_style=VisualStyle(updates.get("visual_style", VisualStyle.GLOSSY_STYLIZED.value)),
                visual_pipeline=VisualPipelineType(
                    updates.get("visual_pipeline", idea.visual_pipeline.value)
                ),
                hook_style=HookStyle(updates.get("hook_style", idea.hook_style.value)),
                transformations=updates,
                experiment_tags=[f"{name}:{value}" for name, value in updates.items()],
                analytics_tags=[f"variant_{name}_{value}" for name, value in updates.items()],
            )
            variant.score_breakdown = self.score_service.score_variant(project, idea, variant)
            variants.append(variant)
        return variants

    def record_result(self, result: ExperimentResult) -> ExperimentResult:
        return self.result_repository.save(result)

    def summary(self, project_id: str | None = None) -> dict[str, object]:
        configs = self.config_repository.list()
        results = self.result_repository.list()
        if project_id:
            configs = [config for config in configs if config.project_id == project_id]
            config_ids = {config.experiment_id for config in configs}
            results = [result for result in results if result.experiment_id in config_ids]
        winners = [result for result in results if result.winner]
        return {
            "active_experiments": len([config for config in configs if config.active]),
            "total_results": len(results),
            "winners": len(winners),
            "latest_winners": [winner.model_dump(mode="json") for winner in winners[-5:]],
        }
