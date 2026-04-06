from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any

from app.models.episode import Episode
from app.models.episode import EpisodeIdea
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
from app.providers.openai_script import OpenAIScriptProvider


@dataclass(frozen=True)
class CodexChatGPTProfile:
    binary: str
    model: str | None = None
    timeout_seconds: int = 180
    workspace_root: Path = Path(__file__).resolve().parents[2]


class CodexChatGPTProvider(ScriptGenerationProvider):
    name = "codex_chatgpt"

    def __init__(self, profile: CodexChatGPTProfile) -> None:
        self.profile = profile

    def generate_idea_text(
        self,
        project: ContentProject,
        idea: EpisodeIdea,
        context: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        parsed = self._generate_structured_payload(
            instructions=self._build_idea_instructions(),
            prompt=build_idea_text_prompt(project, idea, context),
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
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        combined_prompt = (
            f"{instructions}\n\n"
            "Return only a JSON object that matches the supplied schema.\n\n"
            f"{prompt}"
        )

        with tempfile.TemporaryDirectory(prefix="codex-chatgpt-") as temp_dir:
            temp_root = Path(temp_dir)
            schema_path = temp_root / "schema.json"
            output_path = temp_root / "result.json"
            schema_path.write_text(json.dumps(schema), encoding="utf-8")

            command = [
                self.profile.binary,
                "exec",
                "--skip-git-repo-check",
                "--ephemeral",
                "--sandbox",
                "read-only",
                "--color",
                "never",
                "--output-schema",
                str(schema_path),
                "-o",
                str(output_path),
                "-",
            ]
            if self.profile.model:
                command[2:2] = ["--model", self.profile.model]

            try:
                completed = subprocess.run(
                    command,
                    input=combined_prompt,
                    text=True,
                    capture_output=True,
                    cwd=str(self.profile.workspace_root),
                    timeout=self.profile.timeout_seconds,
                    check=False,
                )
            except FileNotFoundError as exc:
                raise RuntimeError(
                    f"Codex CLI is not available at {self.profile.binary!r}. Install Codex or point CODEX_BINARY to it."
                ) from exc
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError("Codex ChatGPT text generation timed out.") from exc

            if completed.returncode != 0:
                error_text = self._summarize_failure(completed.stderr, completed.stdout)
                raise RuntimeError(f"Codex ChatGPT text generation failed: {error_text}")

            payload_text = ""
            if output_path.exists():
                payload_text = output_path.read_text(encoding="utf-8").strip()
            if not payload_text:
                payload_text = self._extract_json_text(completed.stdout)
            if not payload_text:
                raise RuntimeError("Codex ChatGPT generation returned no structured JSON output.")
            return json.loads(payload_text)

    def _extract_json_text(self, raw_output: str) -> str:
        text = raw_output.strip()
        if not text:
            return ""
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        for line in reversed(lines):
            candidate = line
            if candidate.startswith("```"):
                continue
            if candidate.startswith("{") and candidate.endswith("}"):
                return candidate
        fenced = re.search(r"```json\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
        if fenced:
            return fenced.group(1).strip()
        object_match = re.search(r"(\{.*\})", text, flags=re.DOTALL)
        return object_match.group(1).strip() if object_match else ""

    def _summarize_failure(self, stderr: str, stdout: str) -> str:
        combined = "\n".join(part for part in (stderr.strip(), stdout.strip()) if part.strip())
        lines = [line.strip() for line in combined.splitlines() if line.strip()]
        if not lines:
            return "unknown Codex CLI error"
        return lines[-1][:400]

    def _build_script_instructions(self) -> str:
        return OpenAIScriptProvider._build_script_instructions(self)  # type: ignore[misc]

    def _build_idea_instructions(self) -> str:
        return OpenAIScriptProvider._build_idea_instructions(self)  # type: ignore[misc]

    def _build_publish_instructions(self) -> str:
        return OpenAIScriptProvider._build_publish_instructions(self)  # type: ignore[misc]

    def _build_remix_caption_instructions(self) -> str:
        return OpenAIScriptProvider._build_remix_caption_instructions(self)  # type: ignore[misc]

    def _build_clip_selection_instructions(self) -> str:
        return OpenAIScriptProvider._build_clip_selection_instructions(self)  # type: ignore[misc]

    def _build_character_instructions(self) -> str:
        return OpenAIScriptProvider._build_character_instructions(self)  # type: ignore[misc]

    def _script_response_schema(self) -> dict[str, Any]:
        return OpenAIScriptProvider._script_response_schema(self)  # type: ignore[misc]

    def _idea_response_schema(self) -> dict[str, Any]:
        return OpenAIScriptProvider._idea_response_schema(self)  # type: ignore[misc]

    def _publish_caption_schema(self) -> dict[str, Any]:
        return OpenAIScriptProvider._publish_caption_schema(self)  # type: ignore[misc]

    def _character_blueprint_schema(self) -> dict[str, Any]:
        return OpenAIScriptProvider._character_blueprint_schema(self)  # type: ignore[misc]

    def _clip_selection_schema(self) -> dict[str, Any]:
        return OpenAIScriptProvider._clip_selection_schema(self)  # type: ignore[misc]
