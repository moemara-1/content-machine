from __future__ import annotations

import json
import shutil
import subprocess
import textwrap
from dataclasses import dataclass
from pathlib import Path

from app.config.settings import Settings
from app.models.episode import Episode, ShotPlan
from app.rendering.caption_timing import CaptionTimeline, CaptionWindow, build_caption_timeline
from app.rendering.motion_graphics_art import (
    DialogueContext,
    MotionGraphicsSceneSpec,
    build_dialogue_context,
    build_motion_graphics_scene_spec,
)


@dataclass(frozen=True)
class StoryboardSegment:
    order: int
    shot_id: str
    shot_order: int
    duration_seconds: float
    scene_spec: MotionGraphicsSceneSpec
    caption_text: str
    speaker_label: str | None
    progress_ratio: float
    monogram: str
    timeline_start_seconds: float
    timeline_end_seconds: float

    def to_dict(self) -> dict[str, object]:
        return {
            "order": self.order,
            "shot_id": self.shot_id,
            "shot_order": self.shot_order,
            "duration_seconds": self.duration_seconds,
            "caption_text": self.caption_text,
            "speaker_label": self.speaker_label,
            "progress_ratio": self.progress_ratio,
            "monogram": self.monogram,
            "timeline_start_seconds": self.timeline_start_seconds,
            "timeline_end_seconds": self.timeline_end_seconds,
            "scene_spec": self.scene_spec.to_dict(),
        }


def ffmpeg_available(settings: Settings) -> bool:
    return shutil.which(settings.ffmpeg_path) is not None


def normalize_audio_asset(voice_asset: dict[str, object], settings: Settings, render_dir: Path) -> str | None:
    source_path = voice_asset.get("path")
    if not isinstance(source_path, str):
        return None
    if source_path.endswith(".wav"):
        return source_path

    afconvert_path = shutil.which(settings.afconvert_path)
    if not afconvert_path:
        return source_path

    normalized_path = render_dir / "voice_track.wav"
    completed = subprocess.run(
        [
            afconvert_path,
            "-f",
            "WAVE",
            "-d",
            "LEI16",
            source_path,
            str(normalized_path),
        ],
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"afconvert failed while normalizing voice asset: {completed.stderr.strip()}")
    return str(normalized_path)


def render_storyboard_video(
    episode: Episode,
    *,
    render_dir: Path,
    voice_asset: dict[str, object],
    settings: Settings,
) -> dict[str, object]:
    ffmpeg_path = shutil.which(settings.ffmpeg_path)
    if not ffmpeg_path:
        raise RuntimeError(
            "ffmpeg is not installed. Install ffmpeg to enable real video rendering; placeholder fallback will be used otherwise."
        )

    dialogue_context = build_dialogue_context(
        episode.dialogue,
        episode.optional_narrator_track,
        episode.subtitle_lines,
        episode.cta,
    )
    voice_duration_seconds = coerce_float(voice_asset.get("estimated_duration_seconds"))
    caption_timeline = build_caption_timeline(episode, voice_duration_seconds=voice_duration_seconds)
    scene_specs = {
        shot.shot_id: build_motion_graphics_scene_spec(episode, shot, dialogue_context)
        for shot in episode.shot_plan
    }
    segments = build_storyboard_segments(
        episode,
        dialogue_context=dialogue_context,
        scene_specs=scene_specs,
        caption_timeline=caption_timeline,
    )

    cards_dir = render_dir / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)

    segment_paths: list[Path] = []
    command_log: list[list[str]] = []
    for segment in segments:
        segment_paths.append(
            render_scene_segment(
                segment,
                cards_dir=cards_dir,
                ffmpeg_path=ffmpeg_path,
                settings=settings,
                command_log=command_log,
            )
        )

    concat_path = cards_dir / "concat.txt"
    concat_path.write_text(
        "\n".join(f"file '{segment_path.resolve().as_posix()}'" for segment_path in segment_paths),
        encoding="utf-8",
    )

    stitched_video = render_dir / f"{episode.episode_id}_silent.mp4"
    concat_command = [
        ffmpeg_path,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_path),
        "-c",
        "copy",
        str(stitched_video),
    ]
    run_command(concat_command, command_log)

    timed_subtitle_path = render_dir / f"{episode.episode_id}_timed.srt"
    write_timed_srt(caption_timeline, timed_subtitle_path)

    final_output = render_dir / f"{episode.episode_id}.mp4"
    audio_path = normalize_audio_asset(voice_asset, settings, render_dir)
    total_duration = max(caption_timeline.total_duration_seconds, 1.0)
    if audio_path:
        mux_command = [
            ffmpeg_path,
            "-y",
            "-i",
            str(stitched_video),
            "-i",
            audio_path,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-ar",
            "22050",
            "-t",
            f"{total_duration:.2f}",
            "-movflags",
            "+faststart",
            str(final_output),
        ]
    else:
        mux_command = [
            ffmpeg_path,
            "-y",
            "-i",
            str(stitched_video),
            "-c",
            "copy",
            str(final_output),
        ]
    run_command(mux_command, command_log)

    storyboard_path = render_dir / f"{episode.episode_id}_storyboard.json"
    storyboard_path.write_text(
        json.dumps(
            {
                "episode_id": episode.episode_id,
                "timeline": caption_timeline.to_dict(),
                "segments": [segment.to_dict() for segment in segments],
                "audio_path": audio_path,
                "timed_subtitle_path": str(timed_subtitle_path),
                "commands": command_log,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "output_video_path": str(final_output),
        "storyboard_path": str(storyboard_path),
        "audio_path": audio_path,
        "timed_subtitle_path": str(timed_subtitle_path),
        "timeline": caption_timeline.to_dict(),
        "segment_count": len(segment_paths),
        "commands": command_log,
    }


def build_storyboard_segments(
    episode: Episode,
    *,
    dialogue_context: DialogueContext,
    scene_specs: dict[str, MotionGraphicsSceneSpec],
    caption_timeline: CaptionTimeline,
) -> list[StoryboardSegment]:
    shots_by_id = {shot.shot_id: shot for shot in episode.shot_plan}
    total_duration = max(caption_timeline.total_duration_seconds, 1.0)
    segments: list[StoryboardSegment] = []

    for index, caption_window in enumerate(caption_timeline.caption_windows, start=1):
        shot = resolve_shot_for_caption(caption_window, episode.shot_plan, shots_by_id)
        scene_spec = scene_specs.get(shot.shot_id) or build_motion_graphics_scene_spec(episode, shot, dialogue_context)
        speaker_label = caption_window.speaker_name or first_chip_label(scene_spec)
        segments.append(
            StoryboardSegment(
                order=index,
                shot_id=shot.shot_id,
                shot_order=shot.order,
                duration_seconds=max(caption_window.duration_seconds, 1.0),
                scene_spec=scene_spec,
                caption_text=caption_window.text,
                speaker_label=speaker_label,
                progress_ratio=min(caption_window.end_seconds / total_duration, 1.0),
                monogram=build_monogram(speaker_label or scene_spec.scene_role),
                timeline_start_seconds=caption_window.start_seconds,
                timeline_end_seconds=caption_window.end_seconds,
            )
        )

    if segments:
        return segments

    for index, shot in enumerate(episode.shot_plan, start=1):
        scene_spec = scene_specs.get(shot.shot_id) or build_motion_graphics_scene_spec(episode, shot, dialogue_context)
        fallback_text = shot.subtitle_text or scene_spec.body_area.text or episode.hook
        progress_ratio = index / max(len(episode.shot_plan), 1)
        segments.append(
            StoryboardSegment(
                order=index,
                shot_id=shot.shot_id,
                shot_order=shot.order,
                duration_seconds=max(shot.estimated_duration_seconds, 1.0),
                scene_spec=scene_spec,
                caption_text=fallback_text,
                speaker_label=first_chip_label(scene_spec),
                progress_ratio=progress_ratio,
                monogram=build_monogram(first_chip_label(scene_spec) or episode.title),
                timeline_start_seconds=max(progress_ratio - (1 / max(len(episode.shot_plan), 1)), 0.0) * total_duration,
                timeline_end_seconds=progress_ratio * total_duration,
            )
        )
    return segments


def resolve_shot_for_caption(
    caption_window: CaptionWindow,
    shot_plan: list[ShotPlan],
    shots_by_id: dict[str, ShotPlan],
) -> ShotPlan:
    if caption_window.shot_id and caption_window.shot_id in shots_by_id:
        return shots_by_id[caption_window.shot_id]
    if caption_window.shot_order:
        for shot in shot_plan:
            if shot.order == caption_window.shot_order:
                return shot
    if not shot_plan:
        raise RuntimeError("Cannot resolve a shot for caption rendering because the episode has no shot plan.")
    return shot_plan[min(caption_window.order - 1, len(shot_plan) - 1)]


def render_scene_segment(
    segment: StoryboardSegment,
    *,
    cards_dir: Path,
    ffmpeg_path: str,
    settings: Settings,
    command_log: list[list[str]],
) -> Path:
    scene = segment.scene_spec
    text_assets = write_segment_text_assets(segment, cards_dir)

    segment_path = cards_dir / f"{segment.order:03d}_segment.mp4"
    regular_font = resolve_font_file(
        ["/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Supplemental/Arial.ttf"]
    )
    bold_font = resolve_font_file(
        ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"]
    )
    mono_font = resolve_font_file(
        ["/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Courier.ttc"]
    )

    progress_width = max(int((settings.render_width - 96) * segment.progress_ratio), 24)
    caption_box_y = scene.footer_area.area.y - 140

    filter_parts: list[str] = [
        f"drawbox=x=0:y=0:w={settings.render_width}:h=260:color={with_alpha(scene.palette.gradient_end, 0.34)}:t=fill",
        f"drawbox=x={settings.render_width - 220}:y=0:w=220:h={settings.render_height}:color={with_alpha(scene.palette.accent_soft, 0.12)}:t=fill",
        f"drawbox=x=34:y=48:w=16:h={settings.render_height - 96}:color={with_alpha(scene.palette.accent, 0.92)}:t=fill",
        f"drawbox=x={scene.headline_area.area.x}:y={scene.headline_area.area.y}:w={scene.headline_area.area.width}:h={scene.headline_area.area.height}:color={with_alpha(scene.palette.surface, 0.42)}:t=fill",
        f"drawbox=x={scene.body_area.area.x}:y={scene.body_area.area.y}:w={scene.body_area.area.width}:h={scene.body_area.area.height}:color={with_alpha(scene.palette.surface, 0.58)}:t=fill",
        f"drawbox=x={scene.footer_area.area.x}:y={scene.footer_area.area.y}:w={scene.footer_area.area.width}:h={scene.footer_area.area.height}:color={with_alpha(scene.palette.surface, 0.34)}:t=fill",
        f"drawbox=x=48:y={caption_box_y}:w=624:h=112:color={with_alpha(scene.palette.highlight, 0.28)}:t=fill",
        f"drawbox=x=48:y={settings.render_height - 34}:w={settings.render_width - 96}:h=10:color={with_alpha(scene.palette.text, 0.16)}:t=fill",
        f"drawbox=x=48:y={settings.render_height - 34}:w={progress_width}:h=10:color={with_alpha(scene.palette.accent, 0.95)}:t=fill",
        (
            f"drawtext=fontfile='{bold_font}':textfile='{text_assets['monogram']}':fontcolor={with_alpha(scene.palette.accent, 0.12)}:"
            "fontsize=280:x=w-250:y=430"
        ),
        (
            f"drawtext=fontfile='{mono_font}':textfile='{text_assets['emphasis']}':fontcolor={with_alpha(scene.palette.muted, 0.95)}:"
            "fontsize=22:line_spacing=6:x=76:y=268"
        ),
        (
            f"drawtext=fontfile='{bold_font}':textfile='{text_assets['headline']}':fontcolor={to_ffmpeg_color(scene.palette.text)}:"
            "fontsize="
            f"{headline_font_size(segment)}:line_spacing=12:x={scene.headline_area.area.x + scene.headline_area.area.padding}:"
            f"y={scene.headline_area.area.y + scene.headline_area.area.padding + 12}"
        ),
        (
            f"drawtext=fontfile='{regular_font}':textfile='{text_assets['body']}':fontcolor={to_ffmpeg_color(scene.palette.text)}:"
            "fontsize="
            f"{body_font_size(segment)}:line_spacing=18:x={scene.body_area.area.x + scene.body_area.area.padding}:"
            f"y={scene.body_area.area.y + scene.body_area.area.padding + 8}"
        ),
        (
            f"drawtext=fontfile='{regular_font}':textfile='{text_assets['footer']}':fontcolor={to_ffmpeg_color(scene.palette.muted)}:"
            "fontsize=24:line_spacing=12:x="
            f"{scene.footer_area.area.x + scene.footer_area.area.padding}:y={scene.footer_area.area.y + 28}"
        ),
        (
            f"drawtext=fontfile='{bold_font}':textfile='{text_assets['caption_label']}':fontcolor={to_ffmpeg_color(scene.palette.accent)}:"
            "fontsize=22:line_spacing=6:x=74:y="
            f"{caption_box_y + 18}"
        ),
        (
            f"drawtext=fontfile='{bold_font}':textfile='{text_assets['caption']}':fontcolor={to_ffmpeg_color(scene.palette.text)}:"
            "fontsize="
            f"{caption_font_size(segment)}:line_spacing=10:x=74:y={caption_box_y + 50}"
        ),
        f"fade=t=in:st=0:d=0.18,fade=t=out:st={max(segment.duration_seconds - 0.22, 0.08)}:d=0.18",
    ]

    filter_parts.extend(build_chip_filters(segment, text_assets, bold_font))
    if "cta_text" in text_assets and scene.cta_badge:
        filter_parts.extend(build_cta_filters(scene, text_assets, bold_font))

    command = [
        ffmpeg_path,
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c={to_ffmpeg_color(scene.palette.gradient_start)}:s={settings.render_width}x{settings.render_height}:d={segment.duration_seconds}",
        "-vf",
        ",".join(filter_parts),
        "-r",
        str(settings.render_fps),
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(segment_path),
    ]
    run_command(command, command_log)
    return segment_path


def write_segment_text_assets(segment: StoryboardSegment, cards_dir: Path) -> dict[str, str]:
    scene = segment.scene_spec
    heading_chars = characters_per_line(scene.headline_area.area.width, headline_font_size(segment))
    body_chars = characters_per_line(scene.body_area.area.width, body_font_size(segment))
    footer_chars = characters_per_line(scene.footer_area.area.width, 24)
    caption_chars = characters_per_line(600, caption_font_size(segment))

    text_payloads = {
        "headline": fit_text_block(scene.headline_area.text, heading_chars, scene.headline_area.max_lines),
        "body": fit_text_block(scene.body_area.text, body_chars, scene.body_area.max_lines),
        "footer": fit_text_block(scene.footer_area.text, footer_chars, scene.footer_area.max_lines),
        "caption": fit_text_block(segment.caption_text, caption_chars, 2),
        "caption_label": segment.speaker_label or scene.scene_role.replace("_", " ").title(),
        "emphasis": " • ".join(word.upper() for word in scene.emphasis_words) or scene.scene_role.replace("_", " ").upper(),
        "monogram": segment.monogram,
    }
    if scene.cta_badge:
        text_payloads["cta_text"] = fit_text_block(scene.cta_badge.text, 22, 2)

    for chip_index, chip in enumerate(scene.speaker_chips, start=1):
        text_payloads[f"chip_{chip_index}"] = fit_text_block(chip.label, 18, 1)

    text_assets: dict[str, str] = {}
    for key, text in text_payloads.items():
        asset_path = cards_dir / f"{segment.order:03d}_{key}.txt"
        asset_path.write_text(text, encoding="utf-8")
        text_assets[key] = str(asset_path)
    return text_assets


def build_chip_filters(segment: StoryboardSegment, text_assets: dict[str, str], bold_font: str) -> list[str]:
    scene = segment.scene_spec
    filters: list[str] = []
    chip_x = 62
    chip_y = 18
    chip_height = 42
    for index, chip in enumerate(scene.speaker_chips, start=1):
        chip_width = min(240, max(116, len(chip.label) * 13 + 42))
        filters.append(
            f"drawbox=x={chip_x}:y={chip_y}:w={chip_width}:h={chip_height}:color={with_alpha(chip.accent_hex, 0.26)}:t=fill"
        )
        filters.append(
            f"drawtext=fontfile='{bold_font}':textfile='{text_assets[f'chip_{index}']}':fontcolor={to_ffmpeg_color(scene.palette.text)}:"
            f"fontsize=22:x={chip_x + 18}:y={chip_y + 9}"
        )
        chip_x += chip_width + 12
    return filters


def build_cta_filters(scene: MotionGraphicsSceneSpec, text_assets: dict[str, str], bold_font: str) -> list[str]:
    badge_x = 396
    badge_y = scene.headline_area.area.y + scene.headline_area.area.height - 78
    return [
        f"drawbox=x={badge_x}:y={badge_y}:w=250:h=58:color={with_alpha(scene.cta_badge.accent_hex, 0.95)}:t=fill",
        (
            f"drawtext=fontfile='{bold_font}':textfile='{text_assets['cta_text']}':fontcolor={to_ffmpeg_color(scene.cta_badge.text_hex)}:"
            f"fontsize=22:line_spacing=6:x={badge_x + 18}:y={badge_y + 12}"
        ),
    ]


def run_command(command: list[str], command_log: list[list[str]]) -> None:
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(
            f"ffmpeg command failed with exit code {completed.returncode}: {' '.join(command)}\n{completed.stderr.strip()}"
        )
    command_log.append(command)


def write_timed_srt(timeline: CaptionTimeline, output_path: Path) -> None:
    lines: list[str] = []
    for index, window in enumerate(timeline.caption_windows, start=1):
        lines.extend(
            [
                str(index),
                f"{format_srt_timestamp(window.start_seconds)} --> {format_srt_timestamp(window.end_seconds)}",
                window.text,
                "",
            ]
        )
    output_path.write_text("\n".join(lines), encoding="utf-8")


def format_srt_timestamp(seconds: float) -> str:
    milliseconds = int(round((seconds % 1) * 1000))
    whole_seconds = int(seconds)
    minutes, secs = divmod(whole_seconds, 60)
    hours, mins = divmod(minutes, 60)
    return f"{hours:02}:{mins:02}:{secs:02},{milliseconds:03}"


def headline_font_size(segment: StoryboardSegment) -> int:
    length = len(segment.scene_spec.headline_area.text)
    if length > 78:
        return 44
    if length > 56:
        return 48
    return 56


def body_font_size(segment: StoryboardSegment) -> int:
    length = len(segment.scene_spec.body_area.text)
    if length > 200:
        return 28
    if length > 130:
        return 30
    return 34


def caption_font_size(segment: StoryboardSegment) -> int:
    length = len(segment.caption_text)
    if length > 96:
        return 24
    if length > 72:
        return 26
    return 30


def characters_per_line(width: int, font_size: int) -> int:
    return max(int(width / max(font_size * 0.56, 1)), 12)


def fit_text_block(text: str, chars_per_line: int, max_lines: int) -> str:
    paragraphs = [paragraph.strip() for paragraph in text.splitlines() if paragraph.strip()]
    if not paragraphs:
        return ""

    lines: list[str] = []
    for paragraph in paragraphs:
        wrapped = textwrap.wrap(
            paragraph,
            width=max(chars_per_line, 12),
            break_long_words=False,
            break_on_hyphens=False,
        )
        lines.extend(wrapped or [""])

    if len(lines) <= max_lines:
        return "\n".join(lines)

    trimmed = lines[:max_lines]
    if trimmed[-1]:
        trimmed[-1] = textwrap.shorten(trimmed[-1], width=max(chars_per_line - 4, 8), placeholder="...")
    return "\n".join(trimmed)


def build_monogram(label: str) -> str:
    words = [word for word in label.replace("_", " ").split() if word]
    if not words:
        return "AI"
    initials = "".join(word[0] for word in words[:2]).upper()
    return initials[:2]


def first_chip_label(scene_spec: MotionGraphicsSceneSpec) -> str | None:
    if scene_spec.speaker_chips:
        return scene_spec.speaker_chips[0].label
    return None


def coerce_float(value: object) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    return None


def resolve_font_file(candidates: list[str]) -> str:
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    raise RuntimeError("No suitable system font file found for storyboard rendering.")


def to_ffmpeg_color(color: str) -> str:
    return f"0x{color.lstrip('#')}"


def with_alpha(color: str, alpha: float) -> str:
    return f"{to_ffmpeg_color(color)}@{alpha:.2f}"
