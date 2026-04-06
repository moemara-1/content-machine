from __future__ import annotations

import json
import re
from typing import Any

from app.models.episode import Episode, EpisodeIdea
from app.models.project import ContentProject
from app.models.show import Character


def serialize_character(character: Character) -> dict[str, Any]:
    return {
        "character_id": character.character_id,
        "name": character.name,
        "social_role": character.social_role,
        "archetype": character.archetype,
        "flaws": character.flaws,
        "strengths": character.strengths,
        "insecurities": character.insecurities,
        "speech_style": character.speech_style,
        "voice_style": character.voice_style,
        "recurring_conflict_triggers": character.recurring_conflict_triggers,
    }


def build_project_payload(project: ContentProject) -> dict[str, Any]:
    trend_research = project.recipe_profile.model_defaults.get("trend_research")
    trend_payload = None
    if isinstance(trend_research, dict):
        trend_payload = {
            "status": trend_research.get("status"),
            "updated_at": trend_research.get("updated_at"),
            "queries": trend_research.get("queries"),
            "summary": trend_research.get("summary"),
            "signals": trend_research.get("signals", [])[:6],
        }
    return {
        "name": project.name,
        "feature": project.project_feature.value,
        "recipe_family": project.recipe_family.value,
        "content_mode": project.content_mode.value,
        "brand_rules": project.brand_rules,
        "platform_targets": [platform.value for platform in project.platform_targets],
        "master_brief": project.recipe_profile.master_brief,
        "tone_rules": project.recipe_profile.tone_rules,
        "platform_goals": project.recipe_profile.platform_goals,
        "canon_style_rules": project.canon_pack.style_rules,
        "canon_negative_rules": project.canon_pack.negative_rules,
        "coverage_rules": project.canon_pack.coverage_rules,
        "characters": [serialize_character(character) for character in project.active_characters[:6]],
        "trend_research": trend_payload,
    }


def build_character_blueprint_prompt(
    project: ContentProject,
    *,
    count: int,
    context: dict[str, Any] | None = None,
) -> str:
    prompt_payload = {
        "task": "generate_character_blueprints",
        "project": build_project_payload(project),
        "count": count,
        "context": context or {},
    }
    return json.dumps(prompt_payload, ensure_ascii=True, indent=2)


def build_idea_text_prompt(project: ContentProject, idea: EpisodeIdea, context: dict[str, Any] | None = None) -> str:
    prompt_payload = {
        "task": "rewrite_seed_idea",
        "project": build_project_payload(project),
        "idea_seed": {
            "title": idea.title,
            "premise": idea.premise,
            "hook": idea.hook,
            "format_type": idea.format_type,
            "conflict_type": idea.conflict_type.value,
            "narrator_mode": idea.narrator_mode.value,
            "tone_mode": idea.tone_mode.value,
            "duration_band": idea.duration_band.value,
            "hook_style": idea.hook_style.value,
            "visual_pipeline": idea.visual_pipeline.value,
            "character_ids": idea.character_ids,
        },
        "context": context or {},
    }
    return json.dumps(prompt_payload, ensure_ascii=True, indent=2)


def build_episode_packet_prompt(
    project: ContentProject,
    idea: EpisodeIdea,
    context: dict[str, Any],
    *,
    character_payload: list[dict[str, Any]],
) -> str:
    prompt_payload = {
        "task": "generate_episode_packet",
        "project": build_project_payload(project),
        "idea": {
            "title": idea.title,
            "premise": idea.premise,
            "hook": idea.hook,
            "format_type": idea.format_type,
            "conflict_type": idea.conflict_type.value,
            "narrator_mode": idea.narrator_mode.value,
            "tone_mode": idea.tone_mode.value,
            "duration_band": idea.duration_band.value,
            "hook_style": idea.hook_style.value,
            "visual_pipeline": idea.visual_pipeline.value,
            "character_ids": idea.character_ids,
        },
        "context": context,
        "characters": character_payload,
    }
    return json.dumps(prompt_payload, ensure_ascii=True, indent=2)


def build_publish_caption_prompt(episode: Episode, context: dict[str, Any] | None = None) -> str:
    prompt_payload = {
        "task": "generate_publish_caption",
        "episode": {
            "title": episode.title,
            "premise": episode.premise,
            "hook": episode.hook,
            "cta": episode.cta,
            "hashtags": episode.hashtags,
            "content_mode": episode.content_mode.value,
            "format_type": episode.format_type,
            "tone_mode": episode.tone_mode.value,
            "duration_band": episode.duration_band.value,
            "script": episode.script,
            "subtitle_lines": episode.subtitle_lines,
        },
        "context": context or {},
    }
    return json.dumps(prompt_payload, ensure_ascii=True, indent=2)


def build_clip_candidate_selection_prompt(
    project: ContentProject,
    source: dict[str, Any],
    candidates: list[dict[str, Any]],
    context: dict[str, Any] | None = None,
) -> str:
    prompt_payload = {
        "task": "select_viral_clip_candidates",
        "project": build_project_payload(project),
        "source": source,
        "context": context or {},
        "candidates": candidates,
    }
    return json.dumps(prompt_payload, ensure_ascii=True, indent=2)


def build_remix_caption_prompt(
    project: ContentProject | None,
    source: Any,
    candidate: Any,
    context: dict[str, Any] | None = None,
) -> str:
    metadata = getattr(candidate, "metadata", {}) if candidate is not None else {}
    if not isinstance(metadata, dict):
        metadata = {}
    prompt_payload = {
        "task": "generate_remix_caption",
        "project": build_project_payload(project) if project is not None else None,
        "source": {
            "source_id": getattr(source, "source_id", None),
            "title": getattr(source, "title", None),
            "kind": getattr(getattr(source, "kind", None), "value", getattr(source, "kind", None)),
            "duration_seconds": getattr(source, "duration_seconds", None),
            "source_url": getattr(source, "source_url", None),
        },
        "candidate": {
            "candidate_id": getattr(candidate, "candidate_id", None),
            "title": getattr(candidate, "title", None),
            "hook_reason": getattr(candidate, "hook_reason", None),
            "transcript_excerpt": getattr(candidate, "transcript_excerpt", None),
            "start_seconds": getattr(candidate, "start_seconds", None),
            "end_seconds": getattr(candidate, "end_seconds", None),
            "vertical_strategy": getattr(candidate, "vertical_strategy", None),
            "subtitle_strategy": getattr(candidate, "subtitle_strategy", None),
            "metadata": {
                "analysis_mode": metadata.get("analysis_mode"),
                "part_number": metadata.get("part_number"),
                "caption_strategy": metadata.get("caption_strategy"),
                "editorial_angle": metadata.get("editorial_angle"),
                "llm_selected": metadata.get("llm_selected"),
            },
        },
        "context": context or {},
    }
    return json.dumps(prompt_payload, ensure_ascii=True, indent=2)


def strip_json_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def parse_json_response(text: str) -> dict[str, Any]:
    cleaned = strip_json_fences(text)
    return json.loads(cleaned)


def normalize_idea_payload(parsed: dict[str, Any], *, fallback: EpisodeIdea) -> dict[str, str]:
    return {
        "title": _clean_text(parsed.get("title")) or fallback.title,
        "premise": _clean_text(parsed.get("premise")) or fallback.premise,
        "hook": _clean_text(parsed.get("hook")) or fallback.hook,
    }


def normalize_episode_packet(
    parsed: dict[str, Any],
    *,
    fallback_subtitles: list[str],
    fallback_cta: str,
    fallback_hashtags: list[str],
) -> dict[str, Any]:
    dialogue_lines: list[dict[str, str]] = []
    for line in parsed.get("dialogue_lines", []):
        if not isinstance(line, dict):
            continue
        normalized = {
            "character_id": _clean_text(line.get("character_id")) or "narrator",
            "speaker_name": _clean_text(line.get("speaker_name")) or "Narrator",
            "text": _clean_text(line.get("text")),
            "delivery_note": _clean_text(line.get("delivery_note")) or "clear",
            "emotion": _clean_text(line.get("emotion")) or "focused",
        }
        if normalized["text"]:
            dialogue_lines.append(normalized)

    narrator_lines = _clean_string_list(parsed.get("narrator_lines"))
    animation_notes = _clean_string_list(parsed.get("animation_notes"))
    subtitle_lines = _clean_string_list(parsed.get("subtitle_lines")) or fallback_subtitles
    cta = _clean_text(parsed.get("cta")) or fallback_cta
    hashtags = normalize_hashtags(parsed.get("hashtags"), fallback_hashtags=fallback_hashtags)

    if not dialogue_lines:
        raise RuntimeError("AI text generation returned no dialogue lines.")

    return {
        "dialogue_lines": dialogue_lines,
        "narrator_lines": narrator_lines,
        "animation_notes": animation_notes,
        "subtitle_lines": subtitle_lines,
        "cta": cta,
        "hashtags": hashtags,
    }


def normalize_publish_caption(parsed: dict[str, Any], *, fallback_caption: str) -> str:
    return _clean_text(parsed.get("caption")) or fallback_caption


def normalize_remix_caption(parsed: dict[str, Any], *, fallback_caption: str) -> str:
    return normalize_publish_caption(parsed, fallback_caption=fallback_caption)


def normalize_clip_candidate_selection(
    parsed: dict[str, Any],
    *,
    available_candidates: dict[str, dict[str, Any]],
    preferred_clip_count: int,
) -> dict[str, Any]:
    selections: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    allowed_subtitles = {"clean_subtitles", "hook_caption", "karaoke_subtitles"}

    for item in parsed.get("selections", []):
        if not isinstance(item, dict):
            continue
        candidate_id = _clean_text(item.get("candidate_id"))
        if not candidate_id or candidate_id in seen_ids or candidate_id not in available_candidates:
            continue
        seen_ids.add(candidate_id)
        fallback = available_candidates[candidate_id]
        subtitle_strategy = _clean_text(item.get("recommended_subtitle_strategy"))
        if subtitle_strategy not in allowed_subtitles:
            subtitle_strategy = ""
        selections.append(
            {
                "candidate_id": candidate_id,
                "title": _clean_text(item.get("title")) or str(fallback.get("title") or ""),
                "hook_reason": _clean_text(item.get("hook_reason")) or str(fallback.get("hook_reason") or ""),
                "editorial_angle": _clean_text(item.get("editorial_angle")),
                "caption_strategy": _clean_text(item.get("caption_strategy")),
                "recommended_subtitle_strategy": subtitle_strategy or str(fallback.get("subtitle_strategy") or ""),
                "score": _coerce_float(item.get("score"), fallback=float(fallback.get("score") or 0.0)),
            }
        )
        if len(selections) >= preferred_clip_count:
            break

    analysis_notes = _clean_string_list(parsed.get("analysis_notes"))
    return {
        "selections": selections,
        "analysis_notes": analysis_notes,
    }


def normalize_character_blueprints(parsed: dict[str, Any], *, fallback_count: int) -> list[dict[str, Any]]:
    blueprints: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for item in parsed.get("characters", []):
        if not isinstance(item, dict):
            continue
        name = _clean_text(item.get("name"))
        if not name or name.lower() in seen_names:
            continue
        seen_names.add(name.lower())
        blueprints.append(
            {
                "name": name,
                "inspiration_source": _clean_text(item.get("inspiration_source")) or "brief-led original character",
                "social_role": _clean_text(item.get("social_role")) or "lead cast member",
                "archetype": _clean_text(item.get("archetype")) or "social wildcard",
                "flaws": _clean_string_list(item.get("flaws"))[:3],
                "strengths": _clean_string_list(item.get("strengths"))[:3],
                "insecurities": _clean_string_list(item.get("insecurities"))[:3],
                "speech_style": _clean_text(item.get("speech_style")) or "clear, reactive, social-first delivery",
                "voice_style": _clean_text(item.get("voice_style")) or "distinct but natural short-form voice",
                "visual_design_rules": _clean_string_list(item.get("visual_design_rules"))[:5],
                "recurring_conflict_triggers": _clean_string_list(item.get("recurring_conflict_triggers"))[:4],
            }
        )
        if len(blueprints) >= fallback_count:
            break
    return blueprints[:fallback_count]


def normalize_hashtags(raw: Any, *, fallback_hashtags: list[str]) -> list[str]:
    if not isinstance(raw, list):
        return fallback_hashtags
    cleaned: list[str] = []
    for item in raw:
        if not isinstance(item, str):
            continue
        value = item.strip().replace(" ", "")
        if not value:
            continue
        if not value.startswith("#"):
            value = f"#{value.lstrip('#')}"
        if value not in cleaned:
            cleaned.append(value)
    return cleaned or fallback_hashtags


def deterministic_publish_caption(episode: Episode, caption_override: str | None = None) -> str:
    if caption_override:
        return caption_override
    hashtags = " ".join(episode.hashtags[:5])
    return f"{episode.hook} {episode.cta} {hashtags}".strip()


def deterministic_remix_caption(
    project: ContentProject | None,
    source: Any,
    candidate: Any,
    context: dict[str, Any] | None = None,
) -> str:
    context = context or {}
    caption_override = context.get("caption_override")
    if isinstance(caption_override, str) and caption_override.strip():
        return caption_override.strip()

    metadata = getattr(candidate, "metadata", {}) if candidate is not None else {}
    if not isinstance(metadata, dict):
        metadata = {}
    analysis_mode = str(context.get("analysis_mode") or metadata.get("analysis_mode") or "").strip() or "viral_intelligence"
    part_number = context.get("part_number")
    if not isinstance(part_number, int):
        raw_part_number = metadata.get("part_number")
        part_number = raw_part_number if isinstance(raw_part_number, int) else None

    source_title = _compact_remix_text(getattr(source, "title", "") or "")
    candidate_title = _compact_remix_text(getattr(candidate, "title", "") or "")
    hook_reason = _compact_remix_text(getattr(candidate, "hook_reason", "") or "")
    transcript_excerpt = _compact_remix_text(getattr(candidate, "transcript_excerpt", "") or "")
    caption_strategy = _compact_remix_text(metadata.get("caption_strategy") or "")
    editorial_angle = _compact_remix_text(metadata.get("editorial_angle") or "")

    if analysis_mode == "consecutive_parts":
        opener = f"Part {part_number}" if isinstance(part_number, int) and part_number > 0 else "Next part"
        if source_title:
            opener = f"{opener} of {source_title}"
        tail = transcript_excerpt or candidate_title or hook_reason
        return _truncate_caption(f"{opener} — {tail}" if tail else opener)

    preferred = caption_strategy or candidate_title or editorial_angle or hook_reason or transcript_excerpt or source_title or (project.name if project else "")
    return _truncate_caption(preferred)


def _clean_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [cleaned for item in value if isinstance(item, str) and (cleaned := _clean_text(item))]


def _clean_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()


def _compact_remix_text(value: Any) -> str:
    text = _clean_text(value)
    if not text:
        return ""
    text = _remove_repeated_word_runs(text)
    text = _remove_repeated_phrase_runs(text)
    text = re.sub(r"\s+([,.!?])", r"\1", text)
    text = re.sub(r"[|]+", " ", text)
    return _clean_text(text).strip(" -\u2013\u2014|")


def _remove_repeated_word_runs(text: str) -> str:
    words = text.split()
    if not words:
        return text
    deduped: list[str] = []
    index = 0
    while index < len(words):
        word = words[index]
        deduped.append(word)
        next_index = index + 1
        while next_index < len(words) and words[next_index].lower() == word.lower():
            next_index += 1
        index = next_index
    return " ".join(deduped)


def _remove_repeated_phrase_runs(text: str) -> str:
    words = text.split()
    if len(words) < 8:
        return text
    compacted: list[str] = []
    index = 0
    while index < len(words):
        duplicated = False
        max_span = min(14, (len(words) - index) // 2)
        for span in range(max_span, 3, -1):
            left = [item.lower() for item in words[index : index + span]]
            right = [item.lower() for item in words[index + span : index + (span * 2)]]
            if left == right:
                compacted.extend(words[index : index + span])
                index += span * 2
                duplicated = True
                break
        if duplicated:
            continue
        compacted.append(words[index])
        index += 1
    return " ".join(compacted)


def _truncate_caption(text: str, limit: int = 220) -> str:
    cleaned = _compact_remix_text(text)
    if len(cleaned) <= limit:
        return cleaned
    return f"{cleaned[: limit - 1].rstrip()}…"


def _coerce_float(value: Any, *, fallback: float) -> float:
    try:
        return round(float(value), 3)
    except (TypeError, ValueError):
        return round(float(fallback), 3)
