from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config.settings import get_settings
from app.providers.base import VoiceProvider


SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class SayVoiceProfile:
    voice: str = "Samantha"
    rate: int = 210
    data_format: str | None = None
    output_extension: str = ".aiff"


def sanitize_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\x00", "")
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def build_transcript(script_lines: list[dict[str, Any]], *, include_speaker_labels: bool = True) -> str:
    parts: list[str] = []
    for line in script_lines:
        speaker = sanitize_text(str(line.get("speaker_name", "Narrator")))
        text = sanitize_text(str(line.get("text", "")))
        if not text:
            continue
        if include_speaker_labels and speaker:
            parts.append(f"{speaker}: {text}")
        else:
            parts.append(text)
    return "\n".join(parts).strip()


def safe_slug(value: str) -> str:
    slug = SAFE_FILENAME_RE.sub("_", value).strip("._-")
    return slug or "voice"


def build_voice_output_paths(output_dir: Path, source_label: str) -> dict[str, Path]:
    stem = safe_slug(source_label)
    return {
        "script": output_dir / f"{stem}_transcript.txt",
        "audio": output_dir / f"{stem}_voice.aiff",
        "metadata": output_dir / f"{stem}_voice.json",
    }


def build_say_command(script_path: Path, output_path: Path, profile: SayVoiceProfile) -> list[str]:
    command = [
        "say",
        "-v",
        profile.voice,
        "-r",
        str(profile.rate),
        "-f",
        str(script_path),
        "-o",
        str(output_path),
    ]
    if profile.data_format:
        command.extend(
            [
                "--data-format",
                profile.data_format,
            ]
        )
    return command


def estimate_duration_seconds(transcript: str, rate: int = 210) -> float:
    if not transcript:
        return 0.0
    words = max(len(transcript.split()), 1)
    words_per_second = max(rate / 60.0, 1.0)
    estimate = words / words_per_second
    return round(max(estimate, 1.0), 2)


def _parse_duration_text(raw: str) -> float | None:
    value = (raw or "").strip()
    if not value:
        return None
    try:
        return round(float(value), 3)
    except ValueError:
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", value)
        if not match:
            return None
        hours = int(match.group(1))
        minutes = int(match.group(2))
        seconds = float(match.group(3))
        return round((hours * 3600) + (minutes * 60) + seconds, 3)


def probe_media_duration(path: str | Path) -> float | None:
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
    completed = subprocess.run(
        [
            ffprobe_path,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        return None
    return _parse_duration_text(completed.stdout)


def probe_media_dimensions(path: str | Path) -> tuple[int, int] | None:
    ffprobe_path = shutil.which("ffprobe")
    if not ffprobe_path:
        ffmpeg_configured = Path(get_settings().ffmpeg_path)
        if ffmpeg_configured.exists():
            sibling = ffmpeg_configured.with_name("ffprobe")
            if sibling.exists():
                ffprobe_path = str(sibling)
    if not ffprobe_path:
        return None
    completed = subprocess.run(
        [
            ffprobe_path,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        return None
    try:
        payload = json.loads(completed.stdout or "{}")
        streams = payload.get("streams") or []
        if not streams:
            return None
        width = int(streams[0].get("width") or 0)
        height = int(streams[0].get("height") or 0)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None
    if width <= 0 or height <= 0:
        return None
    return width, height


class SayVoiceProvider(VoiceProvider):
    name = "say_voice"

    def __init__(self, profile: SayVoiceProfile | None = None) -> None:
        self.profile = profile or SayVoiceProfile()

    def generate_voice(self, script_lines: list[dict[str, Any]], output_dir: str) -> dict[str, Any]:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        if shutil.which("say") is None:
            raise RuntimeError("macOS `say` is not available on this machine.")

        transcript = build_transcript(script_lines, include_speaker_labels=False)
        override_voice = next(
            (
                str(line.get("preview_voice_name") or line.get("voice_name"))
                for line in script_lines
                if line.get("preview_voice_name") or line.get("voice_name")
            ),
            None,
        )
        override_rate = next(
            (
                int(line.get("preview_voice_rate"))
                for line in script_lines
                if line.get("preview_voice_rate") is not None
            ),
            None,
        )
        profile = SayVoiceProfile(
            voice=override_voice or self.profile.voice,
            rate=override_rate or self.profile.rate,
            data_format=self.profile.data_format,
            output_extension=self.profile.output_extension,
        )
        paths = build_voice_output_paths(output_path, "combined_voice")
        paths["script"].write_text(transcript, encoding="utf-8")

        command = build_say_command(paths["script"], paths["audio"], profile)
        completed = subprocess.run(command, check=True, capture_output=True, text=True)

        metadata = {
            "provider": self.name,
            "voice": profile.voice,
            "rate": profile.rate,
            "data_format": profile.data_format,
            "line_count": len([line for line in script_lines if sanitize_text(str(line.get("text", "")))]),
            "transcript_path": str(paths["script"]),
            "audio_path": str(paths["audio"]),
            "estimated_duration_seconds": estimate_duration_seconds(transcript, profile.rate),
            "measured_duration_seconds": probe_media_duration(paths["audio"]),
            "command": command,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
        paths["metadata"].write_text(
            json.dumps(metadata, indent=2),
            encoding="utf-8",
        )
        return {
            "path": str(paths["audio"]),
            "kind": "voice_audio",
            "metadata_path": str(paths["metadata"]),
            "transcript_path": str(paths["script"]),
            "line_count": metadata["line_count"],
            "estimated_duration_seconds": metadata["estimated_duration_seconds"],
            "measured_duration_seconds": metadata["measured_duration_seconds"],
            "duration_seconds": metadata["measured_duration_seconds"] or metadata["estimated_duration_seconds"],
            "provider": self.name,
            "voice": profile.voice,
        }
