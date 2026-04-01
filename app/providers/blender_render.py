from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from app.rendering.blender_driver_template import write_blender_driver_script


@dataclass(frozen=True)
class BlenderRenderProfile:
    binary_name: str = "blender"
    render_engine: str = "BLENDER_EEVEE_NEXT"
    fps: int = 24
    resolution_width: int = 720
    resolution_height: int = 1280
    samples: int = 32
    quality_mode: str = "cheap"
    extra_args: tuple[str, ...] = field(default_factory=lambda: ("--factory-startup", "-noaudio"))


def build_blender_render_payload(
    *,
    project_id: str,
    episode_id: str,
    scene_name: str,
    output_dir: str | Path,
    shot_sequence: Sequence[dict[str, Any]],
    asset_bundle: dict[str, Any] | None = None,
    quality_mode: str = "cheap",
    output_name: str | None = None,
    fps: int = 24,
    resolution_width: int = 720,
    resolution_height: int = 1280,
    render_engine: str = "BLENDER_EEVEE_NEXT",
    extra_args: Sequence[str] = (),
) -> dict[str, Any]:
    render_dir = Path(output_dir)
    render_dir.mkdir(parents=True, exist_ok=True)
    output_video_path = render_dir / f"{output_name or episode_id}_blender.mp4"
    payload_path = render_dir / "blender_render_payload.json"
    script_path = render_dir / "blender_scene_driver.py"

    payload: dict[str, Any] = {
        "provider": "blender_render",
        "status": "prepared",
        "project_id": project_id,
        "episode_id": episode_id,
        "scene_name": scene_name,
        "quality_mode": quality_mode,
        "render": {
            "engine": render_engine,
            "fps": fps,
            "resolution": {"width": resolution_width, "height": resolution_height},
            "samples": 8 if quality_mode == "cheap" else 24 if quality_mode == "balanced" else 64,
        },
        "duration_seconds": max(sum(float(shot.get("duration_seconds", 1.0)) for shot in shot_sequence), 1.0),
        "asset_bundle": asset_bundle or {},
        "shot_sequence": list(shot_sequence),
        "output_video_path": str(output_video_path),
        "payload_path": str(payload_path),
        "script_path": str(script_path),
        "extra_args": list(extra_args),
        "command_preview": [],
        "notes": [
            "Headless Blender scaffold for reusable scene-based rendering.",
            "This payload is designed to be expanded into real character and prop assets later.",
        ],
    }
    payload["command_preview"] = build_blender_command_preview(payload, binary_name="blender")

    payload_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    write_blender_driver_script(scene_name, script_path)
    return payload


def build_blender_command_preview(payload: dict[str, Any], *, binary_name: str) -> list[str]:
    return [
        binary_name,
        "-b",
        *payload.get("extra_args", []),
        "-P",
        payload["script_path"],
        "--",
        "--payload",
        payload["payload_path"],
    ]


def build_blender_command(binary_path: str, payload: dict[str, Any]) -> list[str]:
    command = [binary_path, "-b"]
    command.extend(payload.get("extra_args", []))
    command.extend(
        [
            "-P",
            payload["script_path"],
            "--",
            "--payload",
            payload["payload_path"],
        ]
    )
    return command


class BlenderRenderProvider:
    name = "blender_render"

    def __init__(self, profile: BlenderRenderProfile | None = None) -> None:
        self.profile = profile or BlenderRenderProfile()

    def resolve_binary(self) -> str | None:
        return shutil.which(self.profile.binary_name)

    def prepare_render_payload(
        self,
        *,
        project_id: str,
        episode_id: str,
        scene_name: str,
        output_dir: str | Path,
        shot_sequence: Sequence[dict[str, Any]],
        asset_bundle: dict[str, Any] | None = None,
        quality_mode: str | None = None,
        output_name: str | None = None,
    ) -> dict[str, Any]:
        payload = build_blender_render_payload(
            project_id=project_id,
            episode_id=episode_id,
            scene_name=scene_name,
            output_dir=output_dir,
            shot_sequence=shot_sequence,
            asset_bundle=asset_bundle,
            quality_mode=quality_mode or self.profile.quality_mode,
            output_name=output_name,
            fps=self.profile.fps,
            resolution_width=self.profile.resolution_width,
            resolution_height=self.profile.resolution_height,
            render_engine=self.profile.render_engine,
            extra_args=self.profile.extra_args,
        )
        payload["command_preview"] = build_blender_command_preview(payload, binary_name=self.profile.binary_name)
        return payload

    def render(self, payload: dict[str, Any], output_dir: str | Path) -> dict[str, Any]:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        prepared_payload = dict(payload)
        if "payload_path" not in prepared_payload or "script_path" not in prepared_payload:
            prepared_payload = self.prepare_render_payload(
                project_id=str(prepared_payload.get("project_id", "project_unknown")),
                episode_id=str(prepared_payload.get("episode_id", "episode_unknown")),
                scene_name=str(prepared_payload.get("scene_name", "Blender Scene")),
                output_dir=output_path,
                shot_sequence=prepared_payload.get("shot_sequence", []),
                asset_bundle=prepared_payload.get("asset_bundle", {}),
                quality_mode=str(prepared_payload.get("quality_mode", self.profile.quality_mode)),
                output_name=str(prepared_payload.get("output_name")) if prepared_payload.get("output_name") else None,
            )

        binary_path = self.resolve_binary()
        if not binary_path:
            return {
                **prepared_payload,
                "status": "unavailable",
                "reason": "blender_binary_not_found",
                "render_attempted": False,
                "command": None,
                "stdout": "",
                "stderr": "",
            }

        command = build_blender_command(binary_path, prepared_payload)
        completed = subprocess.run(command, capture_output=True, text=True)

        result = {
            **prepared_payload,
            "binary_path": binary_path,
            "command": command,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
            "returncode": completed.returncode,
            "render_attempted": True,
        }
        output_video = Path(str(result["output_video_path"]))
        if completed.returncode == 0 and output_video.exists() and "Traceback" not in completed.stderr:
            result["status"] = "succeeded"
            result["reason"] = None
        else:
            result["status"] = "failed"
            result["reason"] = "blender_execution_failed"
        return result
