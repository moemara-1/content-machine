from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

import httpx

from app.config.settings import Settings
from app.models.common import RenderPhase
from app.models.episode import Episode
from app.models.project import ContentProject
from app.models.rendering import ShotUnit, TimedShotUnit
from app.rendering.paper_cut import ffprobe_duration


@dataclass(frozen=True)
class EditorialSegmentInput:
    unit_id: str
    order: int
    unit_type: str
    shot_role: str
    speaker_name: str | None
    subtitle_text: str | None
    target_duration_seconds: float
    actual_clip_duration_seconds: float
    actual_audio_duration_seconds: float
    dialogue_strategy: str
    camera_movement: str
    body_language: str
    continuity_note: str


def collect_editorial_segment_inputs(
    *,
    timed_units: list[TimedShotUnit],
    timeline_map: dict[str, ShotUnit],
    motion_paths: dict[str, str],
    voice_assets_by_unit: dict[str, dict[str, Any]],
) -> list[EditorialSegmentInput]:
    segment_inputs: list[EditorialSegmentInput] = []
    for timed_unit in timed_units:
        shot_unit = timeline_map.get(timed_unit.unit_id)
        if not shot_unit:
            continue
        clip_duration = ffprobe_duration(motion_paths.get(timed_unit.unit_id, "")) or timed_unit.duration_seconds
        audio_asset = voice_assets_by_unit.get(timed_unit.unit_id) or {}
        audio_duration = float(
            audio_asset.get("measured_duration_seconds")
            or audio_asset.get("duration_seconds")
            or timed_unit.duration_seconds
        )
        continuity_note = str(shot_unit.metadata.get("previous_line") or "").strip()
        if shot_unit.metadata.get("next_line"):
            next_line = str(shot_unit.metadata.get("next_line")).strip()
            continuity_note = f"{continuity_note} -> {next_line}" if continuity_note else next_line
        segment_inputs.append(
            EditorialSegmentInput(
                unit_id=timed_unit.unit_id,
                order=timed_unit.order,
                unit_type=timed_unit.unit_type.value if hasattr(timed_unit.unit_type, "value") else str(timed_unit.unit_type),
                shot_role=shot_unit.shot_role,
                speaker_name=timed_unit.speaker_name,
                subtitle_text=timed_unit.subtitle_text,
                target_duration_seconds=float(timed_unit.duration_seconds),
                actual_clip_duration_seconds=float(clip_duration),
                actual_audio_duration_seconds=max(audio_duration, 0.0),
                dialogue_strategy=shot_unit.dialogue_strategy,
                camera_movement=shot_unit.camera_movement,
                body_language=shot_unit.body_language,
                continuity_note=continuity_note,
            )
        )
    return segment_inputs


def build_heuristic_editorial_plan(segment_inputs: list[EditorialSegmentInput]) -> dict[str, Any]:
    segments: list[dict[str, Any]] = []
    notes: list[str] = []

    for segment in segment_inputs:
        is_reaction = segment.unit_type == "reaction_line" or segment.unit_type == "reaction" or segment.shot_role == "reaction"
        available_clip = max(segment.actual_clip_duration_seconds, 0.35)
        available_audio = max(segment.actual_audio_duration_seconds, 0.0)

        trim_start = 0.08
        trim_end = 0.10
        keep = True

        if is_reaction:
            desired = max(1.35, min(1.8, max(segment.target_duration_seconds, available_clip * 0.72)))
            if available_clip < 0.95:
                desired = min(available_clip, 0.95)
            if available_clip < 0.55:
                keep = False
                desired = available_clip
            trim_start = 0.04 if available_clip > 0.7 else 0.0
            trim_end = 0.06 if available_clip > 0.9 else 0.0
        else:
            desired = max(available_audio + 0.18, min(available_clip, max(segment.target_duration_seconds, 2.8)))
            trim_start = 0.12 if available_clip > desired + 0.18 else 0.04
            trim_end = 0.12 if available_clip > desired + 0.2 else 0.04

        max_after_trim = max(available_clip - trim_start - trim_end, 0.35)
        desired = min(max(desired, 0.35), max_after_trim)

        issue_flags: list[str] = []
        if is_reaction and keep and desired < 1.1:
            issue_flags.append("reaction_stays_short")
        if not is_reaction and available_clip < available_audio:
            issue_flags.append("clip_shorter_than_audio")
        if available_clip > segment.target_duration_seconds + 0.8:
            issue_flags.append("likely_dead_tail")

        segments.append(
            {
                "unit_id": segment.unit_id,
                "order": segment.order,
                "keep": keep,
                "trim_start_seconds": round(max(trim_start, 0.0), 3),
                "trim_end_seconds": round(max(trim_end, 0.0), 3),
                "output_duration_seconds": round(max(desired, 0.35), 3),
                "rationale": (
                    "Hold reactions long enough to read." if is_reaction else "Protect speaker readability and trim obvious dead air."
                ),
                "issue_flags": issue_flags,
            }
        )

    reaction_count = sum(1 for segment in segments if segment["keep"] and segment["rationale"].startswith("Hold reactions"))
    notes.append(f"Heuristic editor planned {len(segments)} segment decisions with {reaction_count} readable reaction holds.")
    return {
        "planner_name": "heuristic_editorial",
        "model_name": None,
        "phase": RenderPhase.ASSEMBLE_FINAL.value,
        "notes": notes,
        "segments": segments,
        "llm_used": False,
    }


class OpenAIEditorialPlanner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def can_plan(self) -> bool:
        return bool(self.settings.openai_api_key)

    def build_plan(
        self,
        *,
        project: ContentProject,
        episode: Episode,
        segment_inputs: list[EditorialSegmentInput],
        heuristic_plan: dict[str, Any],
    ) -> dict[str, Any]:
        if not self.can_plan():
            return heuristic_plan

        response_payload = self._create_response(
            project=project,
            episode=episode,
            segment_inputs=segment_inputs,
            heuristic_plan=heuristic_plan,
        )
        output_text = self._extract_output_text(response_payload)
        parsed = json.loads(output_text)
        return self._normalize_plan(parsed, heuristic_plan=heuristic_plan)

    def _create_response(
        self,
        *,
        project: ContentProject,
        episode: Episode,
        segment_inputs: list[EditorialSegmentInput],
        heuristic_plan: dict[str, Any],
    ) -> dict[str, Any]:
        with httpx.Client(timeout=self.settings.openai_timeout_seconds) as client:
            response = client.post(
                f"{self.settings.openai_api_base_url.rstrip('/')}/responses",
                headers={
                    "Authorization": f"Bearer {self.settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.settings.openai_script_model,
                    "instructions": self._build_instructions(),
                    "input": self._build_prompt(
                        project=project,
                        episode=episode,
                        segment_inputs=segment_inputs,
                        heuristic_plan=heuristic_plan,
                    ),
                    "text": {
                        "format": {
                            "type": "json_schema",
                            "name": "editorial_plan_packet",
                            "strict": True,
                            "schema": self._response_schema(),
                        }
                    },
                },
            )
            response.raise_for_status()
            return response.json()

    def _build_instructions(self) -> str:
        return (
            "You are the final editor for short-form serialized video scenes. "
            "Improve pacing, reduce awkward cuts, and preserve plot clarity. "
            "Do not invent shots. Work only with the provided clip segments. "
            "Never drop speaking shots. You may shorten or drop reaction shots if they hurt pacing. "
            "Aim for readable reactions, smoother scene flow, and less random cutting. "
            "Return only strict JSON matching the schema."
        )

    def _build_prompt(
        self,
        *,
        project: ContentProject,
        episode: Episode,
        segment_inputs: list[EditorialSegmentInput],
        heuristic_plan: dict[str, Any],
    ) -> str:
        payload = {
            "project": {
                "name": project.name,
                "recipe_family": project.recipe_family.value,
                "feature": project.project_feature.value,
            },
            "episode": {
                "title": episode.title,
                "hook": episode.hook,
                "visual_mode": episode.visual_mode.value,
                "visual_style": episode.visual_style.value,
            },
            "segments": [
                {
                    "unit_id": segment.unit_id,
                    "order": segment.order,
                    "unit_type": segment.unit_type,
                    "shot_role": segment.shot_role,
                    "speaker_name": segment.speaker_name,
                    "subtitle_text": segment.subtitle_text,
                    "target_duration_seconds": segment.target_duration_seconds,
                    "actual_clip_duration_seconds": segment.actual_clip_duration_seconds,
                    "actual_audio_duration_seconds": segment.actual_audio_duration_seconds,
                    "dialogue_strategy": segment.dialogue_strategy,
                    "camera_movement": segment.camera_movement,
                    "body_language": segment.body_language,
                    "continuity_note": segment.continuity_note,
                }
                for segment in segment_inputs
            ],
            "heuristic_plan": heuristic_plan,
        }
        return json.dumps(payload, ensure_ascii=True, indent=2)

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
                    raise RuntimeError("OpenAI refused to produce an editorial plan.")
                if content_item.get("type") in {"output_text", "text"}:
                    text_value = content_item.get("text")
                    if isinstance(text_value, dict):
                        text_value = text_value.get("value")
                    if isinstance(text_value, str):
                        parts.append(text_value)
        if parts:
            return "".join(parts)
        raise RuntimeError("OpenAI editorial planner returned no readable text output.")

    def _normalize_plan(self, parsed: dict[str, Any], *, heuristic_plan: dict[str, Any]) -> dict[str, Any]:
        fallback_segments = {
            segment["unit_id"]: segment
            for segment in heuristic_plan.get("segments", [])
            if isinstance(segment, dict) and segment.get("unit_id")
        }
        normalized_segments: list[dict[str, Any]] = []
        for raw in parsed.get("segments", []):
            if not isinstance(raw, dict):
                continue
            unit_id = str(raw.get("unit_id") or "").strip()
            if not unit_id or unit_id not in fallback_segments:
                continue
            fallback = fallback_segments[unit_id]
            keep = bool(raw.get("keep", fallback.get("keep", True)))
            if unit_id in fallback_segments and fallback.get("rationale") != "Hold reactions long enough to read.":
                keep = True
            normalized_segments.append(
                {
                    "unit_id": unit_id,
                    "order": int(raw.get("order") or fallback.get("order") or 0),
                    "keep": keep,
                    "trim_start_seconds": float(raw.get("trim_start_seconds") or fallback.get("trim_start_seconds") or 0.0),
                    "trim_end_seconds": float(raw.get("trim_end_seconds") or fallback.get("trim_end_seconds") or 0.0),
                    "output_duration_seconds": float(
                        raw.get("output_duration_seconds") or fallback.get("output_duration_seconds") or 0.35
                    ),
                    "rationale": str(raw.get("rationale") or fallback.get("rationale") or "Editorial adjustment"),
                    "issue_flags": [
                        str(flag).strip()
                        for flag in raw.get("issue_flags", fallback.get("issue_flags", []))
                        if str(flag).strip()
                    ],
                }
            )
        if not normalized_segments:
            raise RuntimeError("OpenAI editorial planner returned no segment decisions.")
        notes = [str(note).strip() for note in parsed.get("notes", []) if str(note).strip()]
        return {
            "planner_name": "openai_editorial",
            "model_name": self.settings.openai_script_model,
            "phase": RenderPhase.ASSEMBLE_FINAL.value,
            "notes": notes or ["OpenAI editorial plan applied."],
            "segments": normalized_segments,
            "llm_used": True,
        }

    def _response_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "notes": {"type": "array", "items": {"type": "string"}},
                "segments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "unit_id": {"type": "string"},
                            "order": {"type": "integer"},
                            "keep": {"type": "boolean"},
                            "trim_start_seconds": {"type": "number"},
                            "trim_end_seconds": {"type": "number"},
                            "output_duration_seconds": {"type": "number"},
                            "rationale": {"type": "string"},
                            "issue_flags": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": [
                            "unit_id",
                            "order",
                            "keep",
                            "trim_start_seconds",
                            "trim_end_seconds",
                            "output_duration_seconds",
                            "rationale",
                            "issue_flags",
                        ],
                    },
                },
            },
            "required": ["notes", "segments"],
        }


def clamp_editorial_plan(
    *,
    plan: dict[str, Any],
    segment_inputs: list[EditorialSegmentInput],
) -> dict[str, Any]:
    by_unit = {segment.unit_id: segment for segment in segment_inputs}
    clamped_segments: list[dict[str, Any]] = []
    for raw in plan.get("segments", []):
        if not isinstance(raw, dict):
            continue
        unit_id = str(raw.get("unit_id") or "").strip()
        source = by_unit.get(unit_id)
        if not source:
            continue
        is_reaction = source.unit_type == "reaction" or source.shot_role == "reaction"
        trim_start = max(float(raw.get("trim_start_seconds") or 0.0), 0.0)
        trim_end = max(float(raw.get("trim_end_seconds") or 0.0), 0.0)
        available_clip = max(source.actual_clip_duration_seconds, 0.35)
        max_trim_budget = max(available_clip - 0.35, 0.0)
        if trim_start + trim_end > max_trim_budget:
            scale = max_trim_budget / max(trim_start + trim_end, 0.001)
            trim_start *= scale
            trim_end *= scale
        remaining_clip = max(available_clip - trim_start - trim_end, 0.35)
        audio_after_trim = max(source.actual_audio_duration_seconds - trim_start - trim_end, 0.0)
        min_duration = 0.35
        if not is_reaction:
            min_duration = max(audio_after_trim, 2.2)
        elif raw.get("keep", True):
            min_duration = min(max(1.1, audio_after_trim), remaining_clip)
        requested_duration = float(raw.get("output_duration_seconds") or remaining_clip)
        output_duration = max(min(requested_duration, remaining_clip), min_duration)
        keep = bool(raw.get("keep", True))
        if not is_reaction:
            keep = True
        clamped_segments.append(
            {
                "unit_id": unit_id,
                "order": int(raw.get("order") or source.order),
                "keep": keep,
                "trim_start_seconds": round(trim_start, 3),
                "trim_end_seconds": round(trim_end, 3),
                "output_duration_seconds": round(output_duration, 3),
                "rationale": str(raw.get("rationale") or "").strip() or "Editorial adjustment",
                "issue_flags": [str(flag).strip() for flag in raw.get("issue_flags", []) if str(flag).strip()],
            }
        )
    return {
        **plan,
        "segments": sorted(clamped_segments, key=lambda segment: (segment["order"], segment["unit_id"])),
    }
