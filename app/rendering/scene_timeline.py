from __future__ import annotations

from dataclasses import dataclass

from app.models.common import VisualStyle
from app.models.episode import DialogueLine, Episode, ShotPlan
from app.models.project import ContentProject
from app.models.rendering import ShotUnit, ShotUnitType


@dataclass(frozen=True)
class NarratorBridgePlacement:
    index: int
    text: str
    kind: str


def build_scene_timeline(episode: Episode, project: ContentProject) -> list[ShotUnit]:
    shots_by_beat = {shot.beat_id: shot for shot in episode.shot_plan if shot.beat_id}
    shot_cycle = episode.shot_plan or [fallback_shot()]
    display_names = {
        str(key): str(value)
        for key, value in (episode.metadata.get("character_display_names", {}) or {}).items()
    }
    sparse_narrator = select_sparse_narrator_lines(episode.optional_narrator_track)
    placements = build_narrator_placements(sparse_narrator, len(episode.dialogue))

    units: list[ShotUnit] = []
    order = 1

    for placement in placements:
        if placement.index == 0:
            units.append(
                narrator_unit(
                    order=order,
                    text=placement.text,
                    shot=shot_cycle[0],
                    episode=episode,
                )
            )
            order += 1

    for index, line in enumerate(episode.dialogue):
        previous_line = episode.dialogue[index - 1] if index > 0 else None
        next_line = episode.dialogue[index + 1] if index + 1 < len(episode.dialogue) else None
        shot = shots_by_beat.get(line.beat_id) or shot_cycle[min(index, len(shot_cycle) - 1)]
        units.append(
            speaker_unit(
                order=order,
                line=line,
                shot=shot,
                episode=episode,
                display_names=display_names,
                previous_line=previous_line,
                next_line=next_line,
                project=project,
            )
        )
        order += 1

        inserted_narrator = [placement for placement in placements if placement.index == index + 1]
        for placement in inserted_narrator:
            units.append(
                narrator_unit(
                    order=order,
                    text=placement.text,
                    shot=shot,
                    episode=episode,
                )
            )
            order += 1

        if should_insert_reaction(line, next_line=next_line):
            units.append(
                reaction_unit(
                    order=order,
                    line=line,
                    next_line=next_line,
                    shot=shot,
                    episode=episode,
                    display_names=display_names,
                    project=project,
                )
            )
            order += 1

    if placements and placements[-1].index > len(episode.dialogue):
        units.append(
            narrator_unit(
                order=order,
                text=placements[-1].text,
                shot=shot_cycle[min(len(shot_cycle) - 1, max(len(episode.dialogue) - 1, 0))],
                episode=episode,
            )
        )

    return units


def fallback_shot() -> ShotPlan:
    return ShotPlan(
        order=1,
        setting="primary set",
        camera="medium",
        visual_style=VisualStyle.GLOSSY_STYLIZED,
        animation_notes=["mobile readable framing"],
        subtitle_text=None,
        estimated_duration_seconds=3.0,
    )


def select_sparse_narrator_lines(lines: list[str]) -> list[str]:
    cleaned = [line.strip() for line in lines if line and line.strip()]
    if len(cleaned) <= 2:
        return cleaned
    middle_index = len(cleaned) // 2
    picks = [cleaned[0], cleaned[middle_index], cleaned[-1]]
    unique: list[str] = []
    for line in picks:
        if line not in unique:
            unique.append(line)
    return unique


def build_narrator_placements(lines: list[str], dialogue_count: int) -> list[NarratorBridgePlacement]:
    if not lines:
        return []
    if len(lines) == 1:
        return [NarratorBridgePlacement(index=0, text=lines[0], kind="opener")]
    if len(lines) == 2:
        return [
            NarratorBridgePlacement(index=0, text=lines[0], kind="opener"),
            NarratorBridgePlacement(index=dialogue_count + 1, text=lines[1], kind="closer"),
        ]
    pivot_index = max(dialogue_count // 2, 1)
    return [
        NarratorBridgePlacement(index=0, text=lines[0], kind="opener"),
        NarratorBridgePlacement(index=pivot_index, text=lines[1], kind="pivot"),
        NarratorBridgePlacement(index=dialogue_count + 1, text=lines[2], kind="closer"),
    ]


def should_insert_reaction(line: DialogueLine, next_line: DialogueLine | None) -> bool:
    if not next_line:
        return False
    if next_line.character_id == line.character_id:
        return False
    text = line.text.lower()
    trigger_fragments = [
        "?",
        " not ",
        " never ",
        " always ",
        " you ",
        " everyone ",
        " liar",
        " dramatic",
        " correct",
        " on purpose",
    ]
    if any(fragment in f" {text} " for fragment in trigger_fragments if fragment.strip()):
        return True
    if "?" in text:
        return True
    return False


def estimate_line_duration_seconds(text: str, *, floor: float = 1.8, ceiling: float = 4.4) -> float:
    words = max(len(text.split()), 1)
    duration = 0.55 + (words / 3.2)
    return round(min(max(duration, floor), ceiling), 2)


def speaker_unit(
    *,
    order: int,
    line: DialogueLine,
    previous_line: DialogueLine | None,
    next_line: DialogueLine | None,
    shot: ShotPlan,
    episode: Episode,
    display_names: dict[str, str],
    project: ContentProject,
) -> ShotUnit:
    shot_role, target_shot_type, camera_hint, dialogue_strategy, camera_movement = coverage_for_line(
        line=line,
        previous_line=previous_line,
        next_line=next_line,
    )
    supporting_character_id = next_line.character_id if next_line and next_line.character_id != line.character_id else (
        previous_line.character_id if previous_line and previous_line.character_id != line.character_id else None
    )
    on_screen_character_ids = [line.character_id]
    if supporting_character_id:
        on_screen_character_ids.append(supporting_character_id)
    on_screen_names = [display_names.get(character_id, character_id.replace("_", " ")) for character_id in on_screen_character_ids]
    body_language = body_language_for_line(line)
    return ShotUnit(
        order=order,
        unit_type=ShotUnitType.SPEAKER_LINE,
        shot_role=shot_role,
        shot_id=shot.shot_id,
        beat_id=line.beat_id or shot.beat_id,
        speaker_id=line.character_id,
        speaker_name=display_names.get(line.character_id, line.speaker_name),
        active_speaker_id=line.character_id,
        active_speaker_name=display_names.get(line.character_id, line.speaker_name),
        on_screen_character_ids=on_screen_character_ids,
        on_screen_character_names=on_screen_names,
        focus_character_id=line.character_id,
        text=line.text,
        delivery_note=line.delivery_note,
        target_shot_type=target_shot_type,
        camera_hint=camera_hint,
        camera_movement=camera_movement,
        dialogue_strategy=dialogue_strategy,
        body_language=body_language,
        setting=shot.setting,
        environment_anchor_key=environment_key_for_setting(shot.setting),
        estimated_duration_seconds=estimate_line_duration_seconds(line.text),
        active_refs=[line.character_id, environment_key_for_setting(shot.setting)],
        voice_profile_key=voice_key_for_character(project, line.character_id),
        source_line_id=line.line_id,
        source_kind="dialogue",
        allow_motion_generation=True,
        attempt_lipsync=True,
        metadata={
            "emotion": line.emotion,
            "animation_notes": shot.animation_notes,
            "camera": shot.camera,
            "episode_title": episode.title,
            "previous_line": previous_line.text if previous_line else None,
            "next_line": next_line.text if next_line else None,
        },
    )


def reaction_unit(
    *,
    order: int,
    line: DialogueLine,
    next_line: DialogueLine | None,
    shot: ShotPlan,
    episode: Episode,
    display_names: dict[str, str],
    project: ContentProject,
) -> ShotUnit:
    focus_character_id = next_line.character_id if next_line and next_line.character_id != line.character_id else line.character_id
    focus_name = display_names.get(focus_character_id, display_names.get(line.character_id, line.speaker_name))
    on_screen_character_ids = [focus_character_id]
    if next_line and next_line.character_id != focus_character_id:
        on_screen_character_ids.append(next_line.character_id)
    return ShotUnit(
        order=order,
        unit_type=ShotUnitType.REACTION,
        shot_role="reaction",
        shot_id=shot.shot_id,
        beat_id=line.beat_id or shot.beat_id,
        speaker_id=focus_character_id,
        speaker_name=focus_name,
        active_speaker_id=None,
        active_speaker_name=None,
        on_screen_character_ids=on_screen_character_ids,
        on_screen_character_names=[display_names.get(character_id, character_id.replace("_", " ")) for character_id in on_screen_character_ids],
        focus_character_id=focus_character_id,
        text=None,
        delivery_note="silent reaction beat",
        target_shot_type="close_reaction",
        camera_hint="silent reaction close-up with implied off-screen speaker",
        camera_movement="micro push-in",
        dialogue_strategy="reaction_only",
        body_language="readable reaction that changes the emotional interpretation",
        setting=shot.setting,
        environment_anchor_key=environment_key_for_setting(shot.setting),
        estimated_duration_seconds=0.9,
        active_refs=[focus_character_id, environment_key_for_setting(shot.setting)],
        voice_profile_key=voice_key_for_character(project, focus_character_id),
        source_line_id=line.line_id,
        source_kind="reaction",
        allow_motion_generation=True,
        attempt_lipsync=False,
        metadata={
            "trigger_line": line.text,
            "episode_title": episode.title,
            "camera": shot.camera,
        },
    )


def narrator_unit(
    *,
    order: int,
    text: str,
    shot: ShotPlan,
    episode: Episode,
) -> ShotUnit:
    environment_anchor_key = environment_key_for_setting(shot.setting)
    return ShotUnit(
        order=order,
        unit_type=ShotUnitType.NARRATOR_BRIDGE,
        shot_role="narrator_bridge",
        shot_id=shot.shot_id,
        beat_id=shot.beat_id,
        speaker_id="narrator",
        speaker_name="Narrator",
        active_speaker_id="narrator",
        active_speaker_name="Narrator",
        on_screen_character_ids=[],
        on_screen_character_names=[],
        focus_character_id=None,
        text=text,
        delivery_note="reality-show bridge",
        target_shot_type="two_shot",
        camera_hint="ensemble or environmental bridge",
        camera_movement="slow cinematic drift",
        dialogue_strategy="narrator_bridge",
        body_language="ensemble tension or environmental reset",
        setting=shot.setting,
        environment_anchor_key=environment_anchor_key,
        estimated_duration_seconds=estimate_line_duration_seconds(text, floor=1.6, ceiling=3.6),
        active_refs=[environment_anchor_key],
        voice_profile_key="narrator",
        source_line_id=None,
        source_kind="narrator",
        allow_motion_generation=True,
        attempt_lipsync=False,
        metadata={
            "episode_title": episode.title,
            "camera": shot.camera,
        },
    )


def is_high_status_line(text: str) -> bool:
    lowered = text.lower()
    return any(fragment in lowered for fragment in ["correct", "purpose", "everyone", "never", "always", "exactly", "liar"])


def environment_key_for_setting(setting: str) -> str:
    return setting.lower().replace(" ", "_")[:48] or "primary_set"


def coverage_for_line(
    *,
    line: DialogueLine,
    previous_line: DialogueLine | None,
    next_line: DialogueLine | None,
) -> tuple[str, str, str, str, str]:
    has_previous_other = previous_line is not None and previous_line.character_id != line.character_id
    has_next_other = next_line is not None and next_line.character_id != line.character_id
    if is_high_status_line(line.text):
        return (
            "speaker_single_tight",
            "tight_close",
            "tight speaker single with emotional pressure",
            "speaker_single",
            "subtle push-in",
        )
    if has_previous_other and has_next_other:
        return (
            "reverse_over_shoulder",
            "medium_close",
            "reverse over-shoulder with the other character implied at frame edge",
            "reverse_over_shoulder",
            "locked with slight handheld energy",
        )
    if has_next_other:
        return (
            "speaker_over_shoulder",
            "medium_close",
            "speaker-focused over-shoulder, keep the listener implied",
            "speaker_over_shoulder",
            "slow push-in",
        )
    if has_previous_other:
        return (
            "reverse_single",
            "medium_close",
            "speaker single after a reply, preserving eyeline continuity",
            "reverse_single",
            "locked subtle drift",
        )
    return (
        "speaker_single",
        "medium",
        "clean speaker single, mobile readable and canon-safe",
        "speaker_single",
        "gentle push-in",
    )


def body_language_for_line(line: DialogueLine) -> str:
    lowered = line.text.lower()
    if "?" in lowered:
        return "skeptical lean-in, brows lifted, waiting for a response"
    if any(fragment in lowered for fragment in ["correct", "exactly", "never", "always"]):
        return "confident posture with restrained superiority"
    if any(fragment in lowered for fragment in ["sorry", "please", "weird", "confused"]):
        return "guarded posture with uncertainty visible in the face"
    return "readable conversational gestures with emotionally clear posture"


def voice_key_for_character(project: ContentProject, character_id: str | None) -> str | None:
    if not character_id:
        return None
    for voice_profile in project.canon_pack.voice_casting:
        if voice_profile.character_id == character_id:
            return voice_profile.key
    return None
