from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

import httpx

from app.models.episode import EpisodeIdea
from app.models.episode import Episode
from app.models.project import ContentProject
from app.models.show import Character
from app.providers.ai_text_common import (
    build_character_blueprint_prompt,
    build_clip_candidate_selection_prompt,
    build_episode_packet_prompt,
    build_idea_text_prompt,
    build_publish_caption_prompt,
    build_remix_caption_prompt,
    normalize_character_blueprints,
    normalize_clip_candidate_selection,
    normalize_episode_packet,
    normalize_idea_payload,
    normalize_publish_caption,
    normalize_remix_caption,
    serialize_character,
)
from app.providers.base import ScriptGenerationProvider


@dataclass(frozen=True)
class OpenAIScriptProfile:
    api_key: str | None
    base_url: str
    model: str
    timeout_seconds: int = 60


class OpenAIScriptProvider(ScriptGenerationProvider):
    name = "openai_script"

    def __init__(
        self,
        profile: OpenAIScriptProfile,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.profile = profile
        self.transport = transport

    def generate_idea_text(
        self,
        project: ContentProject,
        idea: EpisodeIdea,
        context: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        parsed = self._generate_structured_payload(
            instructions=self._build_idea_instructions(),
            prompt=build_idea_text_prompt(project, idea, context),
            schema_name="idea_text_packet",
            schema=self._idea_response_schema(),
        )
        return normalize_idea_payload(parsed, fallback=idea)

    def generate_character_blueprints(
        self,
        project: ContentProject,
        *,
        count: int,
        context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        parsed = self._generate_structured_payload(
            instructions=self._build_character_instructions(),
            prompt=build_character_blueprint_prompt(project, count=count, context=context),
            schema_name="character_blueprint_packet",
            schema=self._character_blueprint_schema(),
        )
        return normalize_character_blueprints(parsed, fallback_count=count)

    def generate_script(self, project: ContentProject, idea: EpisodeIdea, context: dict[str, Any]) -> dict[str, Any]:
        character_payload = [
            serialize_character(character)
            for character in context.get("characters", [])
            if isinstance(character, Character)
        ]
        prompt_context = {
            "beat_count": int(context.get("beat_count") or 4),
            "visual_mode": context.get("visual_mode"),
            "visual_style": context.get("visual_style"),
            "visual_pipeline": context.get("visual_pipeline"),
            "fallback_cta": context.get("fallback_cta"),
            "fallback_hashtags": context.get("fallback_hashtags"),
        }
        parsed = self._generate_structured_payload(
            instructions=self._build_script_instructions(),
            prompt=build_episode_packet_prompt(project, idea, prompt_context, character_payload=character_payload),
            schema_name="episode_script_packet",
            schema=self._script_response_schema(),
        )
        fallback_subtitles = context.get("fallback_subtitles") or []
        if not isinstance(fallback_subtitles, list):
            fallback_subtitles = []
        fallback_cta = str(context.get("fallback_cta") or "").strip()
        fallback_hashtags = context.get("fallback_hashtags") or []
        if not isinstance(fallback_hashtags, list):
            fallback_hashtags = []
        return normalize_episode_packet(
            parsed,
            fallback_subtitles=[str(item).strip() for item in fallback_subtitles if isinstance(item, str) and str(item).strip()],
            fallback_cta=fallback_cta,
            fallback_hashtags=[str(item).strip() for item in fallback_hashtags if isinstance(item, str) and str(item).strip()],
        )

    def generate_publish_caption(self, episode: Episode, context: dict[str, Any] | None = None) -> str:
        context = context or {}
        if caption_override := context.get("caption_override"):
            return str(caption_override)
        parsed = self._generate_structured_payload(
            instructions=self._build_publish_instructions(),
            prompt=build_publish_caption_prompt(episode, context),
            schema_name="publish_caption_packet",
            schema=self._publish_caption_schema(),
        )
        fallback_caption = super().generate_publish_caption(episode, context)
        return normalize_publish_caption(parsed, fallback_caption=fallback_caption)

    def generate_remix_caption(
        self,
        project: ContentProject | None,
        source: Any,
        candidate: Any,
        context: dict[str, Any] | None = None,
    ) -> str:
        context = context or {}
        if caption_override := context.get("caption_override"):
            return str(caption_override)
        parsed = self._generate_structured_payload(
            instructions=self._build_remix_caption_instructions(),
            prompt=build_remix_caption_prompt(project, source, candidate, context),
            schema_name="remix_caption_packet",
            schema=self._publish_caption_schema(),
        )
        fallback_caption = super().generate_remix_caption(project, source, candidate, context)
        return normalize_remix_caption(parsed, fallback_caption=fallback_caption)

    def select_viral_clip_candidates(
        self,
        project: ContentProject,
        source: Any,
        candidates: list[dict[str, Any]],
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        candidate_map = {
            str(candidate.get("candidate_id")): candidate
            for candidate in candidates
            if isinstance(candidate, dict) and candidate.get("candidate_id")
        }
        if not candidate_map:
            return None
        parsed = self._generate_structured_payload(
            instructions=self._build_clip_selection_instructions(),
            prompt=build_clip_candidate_selection_prompt(project, source, list(candidate_map.values()), context),
            schema_name="viral_clip_selection_packet",
            schema=self._clip_selection_schema(),
        )
        return normalize_clip_candidate_selection(
            parsed,
            available_candidates=candidate_map,
            preferred_clip_count=int((context or {}).get("preferred_clip_count") or len(candidate_map)),
        )

    def _generate_structured_payload(
        self,
        *,
        instructions: str,
        prompt: str,
        schema_name: str,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        if not self.profile.api_key:
            raise RuntimeError(
                "OpenAI text generation requires an API key. Set OPENAI_API_KEY or sign in so ~/.codex/auth.json contains one."
            )

        with httpx.Client(timeout=self.profile.timeout_seconds, transport=self.transport) as client:
            response = client.post(
                f"{self.profile.base_url.rstrip('/')}/responses",
                headers={
                    "Authorization": f"Bearer {self.profile.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.profile.model,
                    "instructions": instructions,
                    "input": prompt,
                    "text": {
                        "format": {
                            "type": "json_schema",
                            "name": schema_name,
                            "strict": True,
                            "schema": schema,
                        }
                    },
                },
            )
            response.raise_for_status()
            response_payload = response.json()
        output_text = self._extract_output_text(response_payload)
        return json.loads(output_text)

    def _build_script_instructions(self) -> str:
        return (
            "You write short-form video scripts and support copy for a content engine. "
            "Return only structured JSON that matches the schema. "
            "Write original, specific, non-generic lines that fit the requested content mode, project brief, and episode idea. "
            "Keep lines concise enough for short-form delivery, but make them feel like real scenes rather than canned slogans. "
            "Use only the supplied character IDs for speaking lines unless the project clearly calls for a narrator/host. "
            "Prefer plot movement, escalating status, and emotional readability over vague filler. "
            "Also generate subtitle lines that read cleanly on mobile, a CTA that invites comments, and hashtags that feel native to the concept."
        )

    def _build_idea_instructions(self) -> str:
        return (
            "You rewrite seed episode ideas for a short-form video engine. "
            "Return only structured JSON that matches the schema. "
            "Make the title, premise, and hook feel native to viral short-form content without becoming generic. "
            "Keep the idea commercially readable, emotionally legible, and specific to the supplied project brief."
        )

    def _build_character_instructions(self) -> str:
        return (
            "You design a stable recurring cast for short-form video projects. "
            "Return only structured JSON that matches the schema. "
            "Create original character blueprints that fit the supplied project brief and feel reusable across many episodes. "
            "Each character needs a strong name, social role, archetype, visual design cues, speaking style, and conflict triggers. "
            "Keep the cast commercially readable, distinct from each other, and easy to recognize in repeated short-form content."
        )

    def _build_publish_instructions(self) -> str:
        return (
            "You write short-form social video publish captions. "
            "Return only structured JSON that matches the schema. "
            "Write a concise platform-native caption that feels like a creator wrote it, preserves the episode hook, and includes a clear comment-driving angle."
        )

    def _build_remix_caption_instructions(self) -> str:
        return (
            "You write short-form social captions for remixed long-form video clips. "
            "Return only structured JSON that matches the schema. "
            "If the clip is a consecutive story part, explicitly preserve the part numbering and make it feel like a sequence upload. "
            "If the clip is an AI-ranked viral moment, do not mention part numbers unless the prompt explicitly says to. "
            "Write concise creator-native copy that sounds intentional, avoids transcript garbage, and is ready to publish."
        )

    def _build_clip_selection_instructions(self) -> str:
        return (
            "You are an editorial intelligence layer for short-form clip selection. "
            "Return only structured JSON that matches the schema. "
            "Pick the candidates that are most likely to perform as viral-ready vertical clips. "
            "Favor clips with a clean standalone hook, emotional clarity, conversational payoff, low setup burden, and strong subtitle moments. "
            "Prefer selections that feel self-contained and scroll-stopping, not merely adjacent to an interesting moment."
        )

    def _extract_output_text(self, response_payload: dict[str, Any]) -> str:
        output_text = response_payload.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            return output_text

        parts: list[str] = []
        for item in response_payload.get("output", []):
            if not isinstance(item, dict):
                continue
            for content_item in item.get("content", []):
                if not isinstance(content_item, dict):
                    continue
                if content_item.get("type") == "refusal":
                    raise RuntimeError("OpenAI refused to generate a script for this prompt packet.")
                if content_item.get("type") in {"output_text", "text"}:
                    text_value = content_item.get("text")
                    if isinstance(text_value, dict):
                        text_value = text_value.get("value")
                    if isinstance(text_value, str):
                        parts.append(text_value)

        if parts:
            return "".join(parts)

        raise RuntimeError("OpenAI script generation returned no readable text output.")

    def _script_response_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "dialogue_lines": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "character_id": {"type": "string"},
                            "speaker_name": {"type": "string"},
                            "text": {"type": "string"},
                            "delivery_note": {"type": "string"},
                            "emotion": {"type": "string"},
                        },
                        "required": [
                            "character_id",
                            "speaker_name",
                            "text",
                            "delivery_note",
                            "emotion",
                        ],
                    },
                },
                "narrator_lines": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "animation_notes": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "subtitle_lines": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "cta": {"type": "string"},
                "hashtags": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["dialogue_lines", "narrator_lines", "animation_notes", "subtitle_lines", "cta", "hashtags"],
        }

    def _idea_response_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "title": {"type": "string"},
                "premise": {"type": "string"},
                "hook": {"type": "string"},
            },
            "required": ["title", "premise", "hook"],
        }

    def _publish_caption_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "caption": {"type": "string"},
            },
            "required": ["caption"],
        }

    def _clip_selection_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "analysis_notes": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "selections": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "candidate_id": {"type": "string"},
                            "title": {"type": "string"},
                            "hook_reason": {"type": "string"},
                            "editorial_angle": {"type": "string"},
                            "caption_strategy": {"type": "string"},
                            "recommended_subtitle_strategy": {"type": "string"},
                            "score": {"type": "number"},
                        },
                        "required": [
                            "candidate_id",
                            "title",
                            "hook_reason",
                            "editorial_angle",
                            "caption_strategy",
                            "recommended_subtitle_strategy",
                            "score",
                        ],
                    },
                },
            },
            "required": ["analysis_notes", "selections"],
        }

    def _character_blueprint_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "characters": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "name": {"type": "string"},
                            "inspiration_source": {"type": "string"},
                            "social_role": {"type": "string"},
                            "archetype": {"type": "string"},
                            "flaws": {"type": "array", "items": {"type": "string"}},
                            "strengths": {"type": "array", "items": {"type": "string"}},
                            "insecurities": {"type": "array", "items": {"type": "string"}},
                            "speech_style": {"type": "string"},
                            "voice_style": {"type": "string"},
                            "visual_design_rules": {"type": "array", "items": {"type": "string"}},
                            "recurring_conflict_triggers": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": [
                            "name",
                            "inspiration_source",
                            "social_role",
                            "archetype",
                            "flaws",
                            "strengths",
                            "insecurities",
                            "speech_style",
                            "voice_style",
                            "visual_design_rules",
                            "recurring_conflict_triggers",
                        ],
                    },
                }
            },
            "required": ["characters"],
        }
