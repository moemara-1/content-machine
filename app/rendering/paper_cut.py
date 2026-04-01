from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from app.config.settings import Settings, get_settings
from app.models.rendering import ShotUnit, ShotUnitType, TimedShotUnit


def _parse_duration_text(raw: str) -> float | None:
    value = (raw or "").strip()
    if not value:
        return None
    try:
        duration = float(value)
    except ValueError:
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", value)
        if not match:
            return None
        duration = (int(match.group(1)) * 3600) + (int(match.group(2)) * 60) + float(match.group(3))
    return round(max(duration, 0.0), 3)


def ffprobe_duration(path: str | Path) -> float | None:
    ffprobe_path = shutil.which("ffprobe")
    if not ffprobe_path:
        ffmpeg_configured = Path(get_settings().ffmpeg_path)
        if ffmpeg_configured.exists():
            sibling = ffmpeg_configured.with_name("ffprobe")
            if sibling.exists():
                ffprobe_path = str(sibling)
    if not ffprobe_path:
        ffmpeg_path = shutil.which(get_settings().ffmpeg_path) or get_settings().ffmpeg_path
        completed = subprocess.run(
            [
                ffmpeg_path,
                "-i",
                str(path),
            ],
            capture_output=True,
            text=True,
        )
        return _parse_duration_text(completed.stderr)
    source = str(path)
    completed = subprocess.run(
        [
            ffprobe_path,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            source,
        ],
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        return None
    return _parse_duration_text(completed.stdout)


def build_timed_units(
    units: list[ShotUnit],
    voice_assets_by_unit: dict[str, dict[str, object]],
    *,
    line_gap_seconds: float,
) -> list[TimedShotUnit]:
    cursor = 0.0
    timed_units: list[TimedShotUnit] = []
    for unit in units:
        audio_duration = 0.0
        audio_asset = voice_assets_by_unit.get(unit.unit_id) or {}
        if audio_asset.get("path"):
            audio_duration = float(
                audio_asset.get("duration_seconds")
                or audio_asset.get("measured_duration_seconds")
                or audio_asset.get("estimated_duration_seconds")
                or 0.0
            )

        duration = max(float(unit.estimated_duration_seconds), audio_duration + (line_gap_seconds if audio_duration else 0.0))
        start = round(cursor, 3)
        end = round(start + duration, 3)
        timed_units.append(
            TimedShotUnit(
                unit_id=unit.unit_id,
                order=unit.order,
                start_seconds=start,
                end_seconds=end,
                duration_seconds=round(duration, 3),
                subtitle_text=unit.text if unit.unit_type != ShotUnitType.REACTION else None,
                speaker_name=unit.speaker_name,
                shot_id=unit.shot_id,
                unit_type=unit.unit_type,
            )
        )
        cursor = end
    return timed_units


def write_timed_srt(timed_units: list[TimedShotUnit], output_path: Path) -> Path:
    lines: list[str] = []
    index = 1
    for unit in timed_units:
        if not unit.subtitle_text:
            continue
        lines.extend(
            [
                str(index),
                f"{format_srt_timestamp(unit.start_seconds)} --> {format_srt_timestamp(unit.end_seconds)}",
                str(unit.subtitle_text),
                "",
            ]
        )
        index += 1
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def format_srt_timestamp(seconds: float) -> str:
    milliseconds = int(round((seconds % 1) * 1000))
    whole_seconds = int(seconds)
    minutes, secs = divmod(whole_seconds, 60)
    hours, mins = divmod(minutes, 60)
    return f"{hours:02}:{mins:02}:{secs:02},{milliseconds:03}"


def mix_timeline_audio(
    timed_units: list[TimedShotUnit],
    voice_assets_by_unit: dict[str, dict[str, object]],
    *,
    output_path: Path,
    settings: Settings,
) -> Path | None:
    ffmpeg_path = shutil.which(settings.ffmpeg_path)
    if not ffmpeg_path:
        return None

    audio_inputs: list[tuple[TimedShotUnit, str]] = []
    for unit in timed_units:
        asset = voice_assets_by_unit.get(unit.unit_id) or {}
        path = asset.get("path")
        if isinstance(path, str) and path:
            audio_inputs.append((unit, path))

    if not audio_inputs:
        return None

    command: list[str] = [ffmpeg_path, "-y"]
    for _, path in audio_inputs:
        command.extend(["-i", path])

    filters: list[str] = []
    amix_inputs: list[str] = []
    for index, (unit, _) in enumerate(audio_inputs):
        delay_ms = int(unit.start_seconds * 1000)
        filters.append(
            f"[{index}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms}[a{index}]"
        )
        amix_inputs.append(f"[a{index}]")

    filters.append(f"{''.join(amix_inputs)}amix=inputs={len(amix_inputs)}:duration=longest:dropout_transition=0[mixed]")
    command.extend(
        [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[mixed]",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(output_path),
        ]
    )
    subprocess.run(command, check=True, capture_output=True, text=True)
    return output_path


def render_still_segment(
    image_path: str | Path,
    output_path: Path,
    *,
    duration_seconds: float,
    settings: Settings,
    zoom: bool = True,
) -> Path:
    ffmpeg_path = shutil.which(settings.ffmpeg_path)
    if not ffmpeg_path:
        raise RuntimeError("ffmpeg is required to render still segments.")

    fps = max(int(settings.render_fps), 12)
    frame_count = max(int(round(duration_seconds * fps)), fps)
    vf = (
        f"scale={settings.render_width}:{settings.render_height}:force_original_aspect_ratio=increase,"
        f"crop={settings.render_width}:{settings.render_height}"
    )
    if zoom:
        vf += (
            f",zoompan=z='min(zoom+0.0012,1.05)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frame_count}:s={settings.render_width}x{settings.render_height}:fps={fps}"
        )
    else:
        vf += f",fps={fps}"

    subprocess.run(
        [
            ffmpeg_path,
            "-y",
            "-loop",
            "1",
            "-i",
            str(image_path),
            "-t",
            f"{duration_seconds:.2f}",
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return output_path


def normalize_video_segment(
    source_path: str | Path,
    output_path: Path,
    *,
    duration_seconds: float,
    trim_start_seconds: float = 0.0,
    trim_end_seconds: float = 0.0,
    settings: Settings,
) -> Path:
    ffmpeg_path = shutil.which(settings.ffmpeg_path)
    if not ffmpeg_path:
        raise RuntimeError("ffmpeg is required to normalize video segments.")
    source_duration = ffprobe_duration(source_path) or duration_seconds
    trim_start_seconds = max(trim_start_seconds, 0.0)
    trim_end_seconds = max(trim_end_seconds, 0.0)
    remaining_duration = max(source_duration - trim_start_seconds - trim_end_seconds, 0.35)
    pad_seconds = max(duration_seconds - remaining_duration, 0.0)
    vf = (
        f"scale={settings.render_width}:{settings.render_height}:force_original_aspect_ratio=increase,"
        f"crop={settings.render_width}:{settings.render_height}"
    )
    if pad_seconds > 0.05:
        vf += f",tpad=stop_mode=clone:stop_duration={pad_seconds:.2f}"
    subprocess.run(
        [
            ffmpeg_path,
            "-y",
            "-ss",
            f"{trim_start_seconds:.3f}",
            "-i",
            str(source_path),
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-t",
            f"{duration_seconds:.2f}",
            str(output_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return output_path


def trim_audio_segment(
    source_path: str | Path,
    output_path: Path,
    *,
    trim_start_seconds: float,
    duration_seconds: float,
    settings: Settings,
) -> Path:
    ffmpeg_path = shutil.which(settings.ffmpeg_path)
    if not ffmpeg_path:
        raise RuntimeError("ffmpeg is required to trim audio segments.")
    subprocess.run(
        [
            ffmpeg_path,
            "-y",
            "-ss",
            f"{max(trim_start_seconds, 0.0):.3f}",
            "-i",
            str(source_path),
            "-t",
            f"{max(duration_seconds, 0.1):.3f}",
            "-vn",
            "-acodec",
            "aac",
            "-b:a",
            "192k",
            str(output_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return output_path


def build_edited_timed_units(
    timed_units: list[TimedShotUnit],
    *,
    segment_edits_by_unit: dict[str, dict[str, object]],
) -> list[TimedShotUnit]:
    cursor = 0.0
    edited_units: list[TimedShotUnit] = []
    for unit in timed_units:
        edit = segment_edits_by_unit.get(unit.unit_id)
        if edit and not bool(edit.get("keep", True)):
            continue
        duration = float(edit.get("output_duration_seconds") if edit else unit.duration_seconds)
        duration = max(duration, 0.35)
        start = round(cursor, 3)
        end = round(start + duration, 3)
        edited_units.append(
            TimedShotUnit(
                unit_id=unit.unit_id,
                order=len(edited_units) + 1,
                start_seconds=start,
                end_seconds=end,
                duration_seconds=round(duration, 3),
                subtitle_text=unit.subtitle_text,
                speaker_name=unit.speaker_name,
                shot_id=unit.shot_id,
                unit_type=unit.unit_type,
            )
        )
        cursor = end
    return edited_units


def concat_video_segments(segment_paths: list[Path], output_path: Path, settings: Settings) -> Path:
    ffmpeg_path = shutil.which(settings.ffmpeg_path)
    if not ffmpeg_path:
        raise RuntimeError("ffmpeg is required to concatenate video segments.")
    concat_file = output_path.with_suffix(".concat.txt")
    concat_file.write_text("\n".join(f"file '{segment.resolve().as_posix()}'" for segment in segment_paths), encoding="utf-8")
    subprocess.run(
        [
            ffmpeg_path,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-c",
            "copy",
            str(output_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return output_path


def mux_audio_with_video(video_path: Path, audio_path: Path | None, output_path: Path, settings: Settings) -> Path:
    ffmpeg_path = shutil.which(settings.ffmpeg_path)
    if not ffmpeg_path:
        raise RuntimeError("ffmpeg is required to mux preview/final media.")
    if audio_path:
        command = [
            ffmpeg_path,
            "-y",
            "-i",
            str(video_path),
            "-i",
            str(audio_path),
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
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    else:
        command = [
            ffmpeg_path,
            "-y",
            "-i",
            str(video_path),
            "-c",
            "copy",
            str(output_path),
        ]
    subprocess.run(command, check=True, capture_output=True, text=True)
    return output_path


def assemble_paper_cut(
    *,
    units: list[ShotUnit],
    timed_units: list[TimedShotUnit],
    selected_stills_by_unit: dict[str, str],
    voice_assets_by_unit: dict[str, dict[str, object]],
    render_dir: Path,
    settings: Settings,
    output_stem: str,
) -> dict[str, object]:
    paper_dir = render_dir / "paper_cut"
    paper_dir.mkdir(parents=True, exist_ok=True)

    segment_paths: list[Path] = []
    for timed_unit in timed_units:
        image_path = selected_stills_by_unit.get(timed_unit.unit_id)
        if not image_path:
            raise RuntimeError(f"Missing selected still for preview unit {timed_unit.unit_id}")
        segment_path = paper_dir / f"{timed_unit.order:03d}_{timed_unit.unit_id}.mp4"
        render_still_segment(
            image_path,
            segment_path,
            duration_seconds=timed_unit.duration_seconds,
            settings=settings,
            zoom=timed_unit.unit_type != ShotUnitType.REACTION,
        )
        segment_paths.append(segment_path)

    stitched_path = concat_video_segments(segment_paths, paper_dir / f"{output_stem}_paper_cut_silent.mp4", settings)
    audio_path = mix_timeline_audio(
        timed_units,
        voice_assets_by_unit,
        output_path=paper_dir / f"{output_stem}_paper_cut_audio.m4a",
        settings=settings,
    )
    subtitle_path = write_timed_srt(timed_units, paper_dir / f"{output_stem}_paper_cut.srt")
    final_path = mux_audio_with_video(stitched_path, audio_path, paper_dir / f"{output_stem}_paper_cut.mp4", settings)

    timeline_path = paper_dir / f"{output_stem}_paper_cut_timeline.json"
    timeline_path.write_text(
        json.dumps(
            {
                "timed_units": [unit.model_dump(mode="json") for unit in timed_units],
                "selected_stills_by_unit": selected_stills_by_unit,
                "voice_assets_by_unit": voice_assets_by_unit,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "paper_cut_path": str(final_path),
        "paper_cut_audio_path": str(audio_path) if audio_path else None,
        "paper_cut_subtitle_path": str(subtitle_path),
        "paper_cut_timeline_path": str(timeline_path),
        "segment_paths": [str(path) for path in segment_paths],
    }


def assemble_final_cut(
    *,
    timed_units: list[TimedShotUnit],
    motion_paths_by_unit: dict[str, str],
    voice_assets_by_unit: dict[str, dict[str, object]],
    subtitle_path: str | None,
    segment_edits_by_unit: dict[str, dict[str, object]] | None,
    render_dir: Path,
    settings: Settings,
    output_stem: str,
) -> dict[str, object]:
    final_dir = render_dir / "final_cut"
    final_dir.mkdir(parents=True, exist_ok=True)

    normalized_paths: list[Path] = []
    for timed_unit in timed_units:
        source_path = motion_paths_by_unit.get(timed_unit.unit_id)
        if not source_path:
            raise RuntimeError(f"Missing motion asset for final unit {timed_unit.unit_id}")
        edit = (segment_edits_by_unit or {}).get(timed_unit.unit_id, {})
        output_path = final_dir / f"{timed_unit.order:03d}_{timed_unit.unit_id}.mp4"
        normalize_video_segment(
            source_path,
            output_path,
            duration_seconds=timed_unit.duration_seconds,
            trim_start_seconds=float(edit.get("trim_start_seconds") or 0.0),
            trim_end_seconds=float(edit.get("trim_end_seconds") or 0.0),
            settings=settings,
        )
        normalized_paths.append(output_path)

    stitched_path = concat_video_segments(normalized_paths, final_dir / f"{output_stem}_final_silent.mp4", settings)
    audio_path = mix_timeline_audio(
        timed_units,
        voice_assets_by_unit,
        output_path=final_dir / f"{output_stem}_final_audio.m4a",
        settings=settings,
    )
    final_path = mux_audio_with_video(stitched_path, audio_path, render_dir / f"{output_stem}.mp4", settings)
    timeline_path = final_dir / f"{output_stem}_final_timeline.json"
    timeline_path.write_text(
        json.dumps(
            {
                "timed_units": [unit.model_dump(mode="json") for unit in timed_units],
                "motion_paths_by_unit": motion_paths_by_unit,
                "voice_assets_by_unit": voice_assets_by_unit,
                "subtitle_path": subtitle_path,
                "segment_edits_by_unit": segment_edits_by_unit or {},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "output_video_path": str(final_path),
        "assembled_silent_path": str(stitched_path),
        "audio_path": str(audio_path) if audio_path else None,
        "subtitle_path": subtitle_path,
        "timeline_path": str(timeline_path),
        "segment_paths": [str(path) for path in normalized_paths],
    }
