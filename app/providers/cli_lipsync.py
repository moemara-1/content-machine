from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.providers.base import LipSyncProvider


@dataclass(frozen=True)
class CliLipSyncProfile:
    binary_name: str = "rhubarb"
    output_format: str = "json"
    extra_args: tuple[str, ...] = field(default_factory=tuple)


def build_lipsync_payload(
    *,
    audio_path: str,
    output_dir: str | Path,
    transcript_path: str | None = None,
    output_name: str = "mouth_cues",
    profile: CliLipSyncProfile | None = None,
) -> dict[str, Any]:
    profile = profile or CliLipSyncProfile()
    render_dir = Path(output_dir)
    render_dir.mkdir(parents=True, exist_ok=True)
    payload_path = render_dir / "lipsync_payload.json"
    output_cues_path = render_dir / f"{output_name}.json"

    payload: dict[str, Any] = {
        "provider": "cli_lipsync",
        "status": "prepared",
        "binary_name": profile.binary_name,
        "output_format": profile.output_format,
        "audio_path": audio_path,
        "transcript_path": transcript_path,
        "output_cues_path": str(output_cues_path),
        "payload_path": str(payload_path),
        "command_preview": [],
        "notes": [
            "CLI lip-sync scaffold for free-stack animation timing.",
            "This payload can feed Rhubarb-style mouth cue generation later.",
        ],
    }
    payload["command_preview"] = build_lipsync_command_preview(payload, binary_name=profile.binary_name)
    payload_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def build_lipsync_command_preview(payload: dict[str, Any], *, binary_name: str) -> list[str]:
    return [
        binary_name,
        "-f",
        payload.get("output_format", "json"),
        "-o",
        payload["output_cues_path"],
        payload["audio_path"],
    ]


def build_lipsync_command(binary_path: str, payload: dict[str, Any]) -> list[str]:
    command = [binary_path]
    command.extend(payload.get("extra_args", []))
    command.extend(
        [
            "-f",
            payload.get("output_format", "json"),
            "-o",
            payload["output_cues_path"],
            payload["audio_path"],
        ]
    )
    return command


def maybe_convert_audio_for_lipsync(audio_path: str, output_dir: str | Path) -> dict[str, Any]:
    source = Path(audio_path)
    if source.suffix.lower() == ".wav":
        return {
            "audio_path": str(source),
            "converted": False,
            "conversion_command": None,
            "conversion_tool": None,
            "stdout": "",
            "stderr": "",
        }

    render_dir = Path(output_dir)
    render_dir.mkdir(parents=True, exist_ok=True)
    converted_path = render_dir / f"{source.stem}_for_lipsync.wav"

    command: list[str] | None = None
    tool_name: str | None = None
    if shutil.which("afconvert"):
        tool_name = "afconvert"
        command = [
            "afconvert",
            "-f",
            "WAVE",
            "-d",
            "LEI16",
            str(source),
            str(converted_path),
        ]
    elif shutil.which("ffmpeg"):
        tool_name = "ffmpeg"
        command = [
            "ffmpeg",
            "-y",
            "-i",
            str(source),
            str(converted_path),
        ]

    if command is None:
        return {
            "audio_path": str(source),
            "converted": False,
            "conversion_command": None,
            "conversion_tool": None,
            "stdout": "",
            "stderr": "",
            "reason": "no_audio_converter_available",
        }

    completed = subprocess.run(command, capture_output=True, text=True)
    return {
        "audio_path": str(converted_path),
        "converted": completed.returncode == 0,
        "conversion_command": command,
        "conversion_tool": tool_name,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "returncode": completed.returncode,
        "reason": None if completed.returncode == 0 else "audio_conversion_failed",
    }


class CliLipSyncProvider(LipSyncProvider):
    name = "cli_lipsync"

    def __init__(self, profile: CliLipSyncProfile | None = None) -> None:
        self.profile = profile or CliLipSyncProfile()

    def resolve_binary(self) -> str | None:
        return shutil.which(self.profile.binary_name)

    def prepare_lipsync_payload(
        self,
        *,
        voice_asset: dict[str, Any],
        output_dir: str | Path,
        output_name: str = "mouth_cues",
    ) -> dict[str, Any]:
        audio_path = voice_asset.get("path")
        transcript_path = voice_asset.get("transcript_path")
        if not isinstance(audio_path, str) or not audio_path:
            render_dir = Path(output_dir)
            render_dir.mkdir(parents=True, exist_ok=True)
            payload_path = render_dir / "lipsync_payload.json"
            payload = {
                "provider": self.name,
                "status": "unavailable",
                "reason": "missing_audio_path",
                "audio_path": None,
                "transcript_path": transcript_path,
                "output_cues_path": str(render_dir / f"{output_name}.json"),
                "payload_path": str(payload_path),
                "command_preview": [],
                "notes": ["Voice asset did not include an audio path."],
            }
            payload_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            return payload

        payload = build_lipsync_payload(
            audio_path=audio_path,
            output_dir=output_dir,
            transcript_path=transcript_path if isinstance(transcript_path, str) else None,
            output_name=output_name,
            profile=self.profile,
        )
        return payload

    def generate_lipsync(self, voice_asset: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        payload = self.prepare_lipsync_payload(voice_asset=voice_asset, output_dir=output_dir)
        if payload.get("status") == "unavailable" and payload.get("reason") == "missing_audio_path":
            return payload

        conversion_result = maybe_convert_audio_for_lipsync(str(payload["audio_path"]), output_dir)
        payload["source_audio_path"] = payload["audio_path"]
        payload["audio_path"] = conversion_result["audio_path"]
        payload["audio_conversion"] = conversion_result

        if conversion_result.get("reason") == "audio_conversion_failed":
            return {
                **payload,
                "status": "failed",
                "reason": "audio_conversion_failed",
                "render_attempted": False,
                "command": None,
                "stdout": conversion_result.get("stdout", ""),
                "stderr": conversion_result.get("stderr", ""),
            }

        binary_path = self.resolve_binary()
        if not binary_path:
            return {
                **payload,
                "status": "unavailable",
                "reason": "lip_sync_binary_not_found",
                "render_attempted": False,
                "command": None,
                "stdout": "",
                "stderr": "",
            }

        command = build_lipsync_command(binary_path, payload)
        completed = subprocess.run(command, capture_output=True, text=True)
        result = {
            **payload,
            "binary_path": binary_path,
            "command": command,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
            "returncode": completed.returncode,
            "render_attempted": True,
        }
        if completed.returncode == 0:
            result["status"] = "succeeded"
            result["reason"] = None
        else:
            result["status"] = "failed"
            result["reason"] = "lip_sync_execution_failed"
        return result
