from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.models.episode import Episode, EpisodeIdea
from app.models.jobs import PublishJob
from app.models.project import ContentProject
from app.providers.ai_text_common import deterministic_publish_caption, deterministic_remix_caption
from app.models.show import Character


class ScriptGenerationProvider(ABC):
    name: str

    def generate_character_blueprints(
        self,
        project: ContentProject,
        *,
        count: int,
        context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        return []

    def generate_idea_text(
        self,
        project: ContentProject,
        idea: EpisodeIdea,
        context: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        return {
            "title": idea.title,
            "premise": idea.premise,
            "hook": idea.hook,
        }

    @abstractmethod
    def generate_script(self, project: ContentProject, idea: EpisodeIdea, context: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def generate_publish_caption(
        self,
        episode: Episode,
        context: dict[str, Any] | None = None,
    ) -> str:
        caption_override = context.get("caption_override") if isinstance(context, dict) else None
        if not isinstance(caption_override, str):
            caption_override = None
        return deterministic_publish_caption(episode, caption_override)

    def generate_remix_caption(
        self,
        project: ContentProject | None,
        source: Any,
        candidate: Any,
        context: dict[str, Any] | None = None,
    ) -> str:
        return deterministic_remix_caption(project, source, candidate, context)

    def select_viral_clip_candidates(
        self,
        project: ContentProject,
        source: Any,
        candidates: list[dict[str, Any]],
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        return None


class ScoringProvider(ABC):
    name: str

    @abstractmethod
    def score_episode_idea(self, project: ContentProject, idea: EpisodeIdea) -> dict[str, float]:
        raise NotImplementedError


class ImageGenerationProvider(ABC):
    name: str

    @abstractmethod
    def generate_character_asset(self, character: Character, visual_style: str, output_dir: str) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def generate_scene_asset(self, prompt: str, output_dir: str) -> dict[str, Any]:
        raise NotImplementedError


class AnimationProvider(ABC):
    name: str

    @abstractmethod
    def animate_scene(self, shot_context: dict[str, Any], output_dir: str) -> dict[str, Any]:
        raise NotImplementedError


class VoiceProvider(ABC):
    name: str

    @abstractmethod
    def generate_voice(self, script_lines: list[dict[str, Any]], output_dir: str) -> dict[str, Any]:
        raise NotImplementedError


class LipSyncProvider(ABC):
    name: str

    @abstractmethod
    def generate_lipsync(self, voice_asset: dict[str, Any], output_dir: str) -> dict[str, Any]:
        raise NotImplementedError


class SubtitleProvider(ABC):
    name: str

    @abstractmethod
    def generate_subtitles(self, episode: Episode, output_dir: str) -> dict[str, Any]:
        raise NotImplementedError


class MusicSfxProvider(ABC):
    name: str

    @abstractmethod
    def generate_music_bed(self, mood: str, output_dir: str) -> dict[str, Any]:
        raise NotImplementedError


class PublishingProvider(ABC):
    name: str

    @abstractmethod
    def initiate_upload(self, publish_job: PublishJob, asset_path: str) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def check_status(self, publish_job: PublishJob) -> dict[str, Any]:
        raise NotImplementedError
