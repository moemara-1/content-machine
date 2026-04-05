from __future__ import annotations

import json
from pathlib import Path
from typing import Generic, TypeVar

from pydantic import BaseModel

from app.models.analytics import PerformanceInsight, PerformanceMetric
from app.models.assets import AnimationPreset, AssetBundle, CharacterAsset, SceneTemplate
from app.models.common import JobStatus, PublishState, RenderPhase, RenderState, utc_now
from app.models.episode import Episode, EpisodeIdea, EpisodeVariant
from app.models.experiments import ExperimentConfig, ExperimentResult
from app.models.jobs import PublishJob, RenderJob
from app.models.project import ContentProject, ProjectRecipeProfile
from app.models.remix import ClipJob, ProjectAsset, ProjectSource
from app.models.show import ShowBible

ModelT = TypeVar("ModelT", bound=BaseModel)


class JsonDirectoryRepository(Generic[ModelT]):
    def __init__(self, directory: Path, model_cls: type[ModelT], id_field: str) -> None:
        self.directory = directory
        self.model_cls = model_cls
        self.id_field = id_field
        self.directory.mkdir(parents=True, exist_ok=True)

    def save(self, model: ModelT) -> ModelT:
        if hasattr(model, "updated_at"):
            model.updated_at = utc_now()

        model_id = getattr(model, self.id_field)
        path = self.directory / f"{model_id}.json"
        payload = model.model_dump(mode="json", exclude_computed_fields=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return model

    def get(self, model_id: str) -> ModelT | None:
        path = self.directory / f"{model_id}.json"
        if not path.exists():
            return None
        return self._load_model(path)

    def list(self) -> list[ModelT]:
        models: list[ModelT] = []
        for path in sorted(self.directory.glob("*.json")):
            try:
                models.append(self._load_model(path))
            except json.JSONDecodeError:
                continue
        return models

    def delete(self, model_id: str) -> None:
        path = self.directory / f"{model_id}.json"
        if path.exists():
            path.unlink()

    def _load_model(self, path: Path) -> ModelT:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            payload = self._apply_compatibility(payload)
            for compatibility_field in ("show_id",):
                if compatibility_field not in self.model_cls.model_fields:
                    payload.pop(compatibility_field, None)
        return self.model_cls.model_validate(payload)

    def _apply_compatibility(self, payload: dict[str, object]) -> dict[str, object]:
        fields = self.model_cls.model_fields
        compatibility = dict(payload)

        if "project_id" in fields and "project_id" not in compatibility:
            if compatibility.get("show_id"):
                compatibility["project_id"] = compatibility["show_id"]
            elif episode_payload := self._load_related_episode_payload(compatibility.get("episode_id")):
                compatibility["project_id"] = episode_payload.get("project_id") or episode_payload.get("show_id")

        if "content_mode" in fields and "content_mode" not in compatibility:
            compatibility["content_mode"] = self._infer_content_mode(compatibility)

        if "recipe_family" in fields and "recipe_family" not in compatibility:
            compatibility["recipe_family"] = self._infer_recipe_family(compatibility)

        if "project_feature" in fields and "project_feature" not in compatibility:
            compatibility["project_feature"] = self._infer_project_feature(compatibility)

        if "recipe_profile" in fields and "recipe_profile" not in compatibility:
            compatibility["recipe_profile"] = ProjectRecipeProfile().model_dump(mode="json")

        if "visual_pipeline" in fields and "visual_pipeline" not in compatibility:
            compatibility["visual_pipeline"] = self._infer_visual_pipeline(compatibility)

        if "pipeline_type" in fields and "pipeline_type" not in compatibility:
            compatibility["pipeline_type"] = self._infer_visual_pipeline(compatibility)

        if "state" in fields and "state" not in compatibility:
            if self.model_cls is RenderJob:
                compatibility["state"] = self._infer_render_state(compatibility)
            elif self.model_cls is PublishJob:
                compatibility["state"] = self._infer_publish_state(compatibility)

        if "phase" in fields and "phase" not in compatibility and self.model_cls is RenderJob:
            compatibility["phase"] = self._infer_render_phase(compatibility)

        if "provider_tasks" in fields and "provider_tasks" not in compatibility:
            compatibility["provider_tasks"] = []

        if "estimated_cost_usd" in fields and "estimated_cost_usd" not in compatibility:
            compatibility["estimated_cost_usd"] = 0.0

        if "actual_cost_usd" in fields and "actual_cost_usd" not in compatibility:
            compatibility["actual_cost_usd"] = compatibility.get("estimated_cost_usd", 0.0)

        if "degraded" in fields and "degraded" not in compatibility:
            compatibility["degraded"] = False

        if "render_strategy" in fields and "render_strategy" not in compatibility:
            compatibility["render_strategy"] = "whole_scene"

        return compatibility

    def _load_related_episode_payload(self, episode_id: object) -> dict[str, object] | None:
        if not isinstance(episode_id, str) or self.directory.parent.name != "jobs":
            return None
        episode_path = self.directory.parent.parent / "episodes" / f"{episode_id}.json"
        if not episode_path.exists():
            return None
        try:
            episode_payload = json.loads(episode_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None
        return episode_payload if isinstance(episode_payload, dict) else None

    def _infer_content_mode(self, payload: dict[str, object]) -> str:
        if episode_payload := self._load_related_episode_payload(payload.get("episode_id")):
            if episode_payload.get("content_mode"):
                return str(episode_payload["content_mode"])
            if episode_payload.get("show_id"):
                return "fictional_series"
        if payload.get("show_id"):
            return "fictional_series"
        return "fictional_series"

    def _infer_visual_pipeline(self, payload: dict[str, object]) -> str:
        if episode_payload := self._load_related_episode_payload(payload.get("episode_id")):
            if episode_payload.get("visual_pipeline"):
                return str(episode_payload["visual_pipeline"])
            content_mode = episode_payload.get("content_mode")
            if isinstance(content_mode, str):
                return self._pipeline_for_content_mode(content_mode)
            if episode_payload.get("show_id"):
                return "character_fake_3d"
        if isinstance(payload.get("content_mode"), str):
            return self._pipeline_for_content_mode(str(payload["content_mode"]))
        return "character_fake_3d"

    def _pipeline_for_content_mode(self, content_mode: str) -> str:
        pipeline_by_mode = {
            "fictional_series": "character_fake_3d",
            "faceless_commentary": "faceless_motion_graphics",
            "explainer_storytelling": "faceless_motion_graphics",
            "meme_sketch": "meme_compositor",
            "custom_shorts": "faceless_motion_graphics",
            "auto_ai_shorts": "faceless_motion_graphics",
            "clip_remix_reaction": "meme_compositor",
            "host_persona_ugc": "avatar_talking_head",
        }
        return pipeline_by_mode.get(content_mode, "character_fake_3d")

    def _infer_recipe_family(self, payload: dict[str, object]) -> str:
        content_mode = payload.get("content_mode")
        if content_mode == "clip_remix_reaction":
            return "clip_remix"
        if content_mode == "meme_sketch":
            return "meme_video"
        if content_mode == "custom_shorts":
            return "custom_mode"
        if content_mode == "auto_ai_shorts":
            return "auto_ai_mode"
        return "series_3d"

    def _infer_project_feature(self, payload: dict[str, object]) -> str:
        recipe_family = payload.get("recipe_family") or self._infer_recipe_family(payload)
        content_mode = payload.get("content_mode")
        if recipe_family == "clip_remix" or content_mode == "clip_remix_reaction":
            return "clip_remix_studio"
        return "generative_studio"

    def _infer_render_state(self, payload: dict[str, object]) -> str:
        status = payload.get("status")
        if status == JobStatus.SUCCEEDED.value:
            return RenderState.SUCCEEDED.value
        if status == JobStatus.FAILED.value:
            return RenderState.FAILED.value
        if status == JobStatus.NEEDS_REVIEW.value:
            return RenderState.REVIEW_REQUIRED.value
        if status == JobStatus.RUNNING.value:
            return RenderState.RENDERING.value
        return RenderState.QUEUED.value

    def _infer_publish_state(self, payload: dict[str, object]) -> str:
        metadata = payload.get("metadata")
        provider_status = metadata.get("status") if isinstance(metadata, dict) else None
        if provider_status in {"draft_created", "pending_review"}:
            return PublishState.REVIEW_REQUIRED.value
        if provider_status == "scheduled":
            return PublishState.SCHEDULED.value
        if provider_status == "posted":
            return PublishState.POSTED.value

        status = payload.get("status")
        if status == JobStatus.SUCCEEDED.value:
            return PublishState.POSTED.value if payload.get("published_at") else PublishState.REVIEW_REQUIRED.value
        if status == JobStatus.NEEDS_REVIEW.value:
            return PublishState.REVIEW_REQUIRED.value
        if status == JobStatus.RUNNING.value:
            return PublishState.DRAFTING.value
        if status == JobStatus.FAILED.value:
            return PublishState.FAILED.value
        return PublishState.QUEUED.value

    def _infer_render_phase(self, payload: dict[str, object]) -> str:
        state = payload.get("state")
        if state == RenderState.SUCCEEDED.value:
            return RenderPhase.COMPLETE.value
        if state == RenderState.FAILED.value:
            return RenderPhase.ASSEMBLE_FINAL.value
        if state == RenderState.REVIEW_REQUIRED.value:
            return RenderPhase.AWAIT_PLAN_APPROVAL.value
        return RenderPhase.RESOLVE_IDENTITY.value


class ShowRepository(JsonDirectoryRepository[ShowBible]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "shows", ShowBible, "show_id")


class ProjectRepository(JsonDirectoryRepository[ContentProject]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "projects", ContentProject, "project_id")


class EpisodeRepository(JsonDirectoryRepository[Episode]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "episodes", Episode, "episode_id")


class EpisodeIdeaRepository(JsonDirectoryRepository[EpisodeIdea]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "ideas", EpisodeIdea, "idea_id")


class EpisodeVariantRepository(JsonDirectoryRepository[EpisodeVariant]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "variants", EpisodeVariant, "variant_id")


class RenderJobRepository(JsonDirectoryRepository[RenderJob]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "jobs" / "render", RenderJob, "render_job_id")


class PublishJobRepository(JsonDirectoryRepository[PublishJob]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "jobs" / "publish", PublishJob, "publish_job_id")


class ClipJobRepository(JsonDirectoryRepository[ClipJob]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "jobs" / "clip", ClipJob, "clip_job_id")


class ExperimentConfigRepository(JsonDirectoryRepository[ExperimentConfig]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "experiments" / "configs", ExperimentConfig, "experiment_id")


class ExperimentResultRepository(JsonDirectoryRepository[ExperimentResult]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "experiments" / "results", ExperimentResult, "result_id")


class PerformanceMetricRepository(JsonDirectoryRepository[PerformanceMetric]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "metrics", PerformanceMetric, "metric_id")


class PerformanceInsightRepository(JsonDirectoryRepository[PerformanceInsight]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "insights", PerformanceInsight, "insight_id")


class CharacterAssetRepository(JsonDirectoryRepository[CharacterAsset]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "assets" / "characters", CharacterAsset, "character_asset_id")


class ProjectAssetRepository(JsonDirectoryRepository[ProjectAsset]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "assets" / "project_files", ProjectAsset, "asset_id")


class ProjectSourceRepository(JsonDirectoryRepository[ProjectSource]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "sources", ProjectSource, "source_id")


class SceneTemplateRepository(JsonDirectoryRepository[SceneTemplate]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "assets" / "scenes", SceneTemplate, "scene_template_id")


class AnimationPresetRepository(JsonDirectoryRepository[AnimationPreset]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "assets" / "animations", AnimationPreset, "animation_preset_id")


class AssetBundleRepository(JsonDirectoryRepository[AssetBundle]):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir / "assets" / "bundles", AssetBundle, "bundle_id")
