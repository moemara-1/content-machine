from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import requests

from app.models.show import Character
from app.providers.base import ImageGenerationProvider


SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


@dataclass(frozen=True)
class HunyuanCharacterProfile:
    binary_name: str = "python3"
    repo_path: str = ""
    entrypoint: str = "generate_character.py"
    api_base_url: str | None = "http://127.0.0.1:8080"
    api_host: str = "127.0.0.1"
    api_port: int = 8080
    model_path: str = "tencent/Hunyuan3D-2mini"
    tex_model_path: str = "tencent/Hunyuan3D-2"
    device: str = "cpu"
    octree_resolution: int = 128
    num_inference_steps: int = 5
    guidance_scale: float = 5.0
    request_timeout_seconds: int = 900
    reference_images_dir: str | None = None
    reference_image_paths: tuple[str, ...] = field(default_factory=tuple)
    max_reference_images: int = 8
    prefer_api_server: bool = False
    extra_args: tuple[str, ...] = field(default_factory=tuple)
    model_name: str = "hunyuan-style-character"


def safe_slug(value: str) -> str:
    slug = SAFE_FILENAME_RE.sub("_", value).strip("._-")
    return slug or "character"


def build_hunyuan_character_prompt(character: Character, visual_style: str) -> str:
    design_rules = ", ".join(character.visual_design_rules) if character.visual_design_rules else "clean original design"
    triggers = ", ".join(character.recurring_conflict_triggers) if character.recurring_conflict_triggers else "social tension"
    return (
        f"Original premium stylized 3D character for a reusable short-form animation engine.\n"
        f"Name: {character.name}\n"
        f"Inspiration source: {character.inspiration_source}\n"
        f"Social role: {character.social_role}\n"
        f"Archetype: {character.archetype}\n"
        f"Speech style: {character.speech_style}\n"
        f"Voice style: {character.voice_style}\n"
        f"Visual style target: {visual_style}\n"
        f"Design rules: {design_rules}\n"
        f"Conflict triggers: {triggers}\n"
        "Requirements: highly readable silhouette, exaggerated but coherent anatomy, sculpted muscle or form planes when appropriate, "
        "large expressive focal features, clean topology-friendly transitions, animation-ready limb separation, premium render-friendly surfaces, "
        "original proportions, and no brand logos."
    )


def discover_reference_images(
    *,
    explicit_paths: Sequence[str] = (),
    reference_images_dir: str | None = None,
    max_images: int = 8,
) -> list[Path]:
    candidates: list[Path] = []
    for raw_path in explicit_paths:
        path = Path(raw_path).expanduser()
        if path.exists() and path.suffix.lower() in IMAGE_SUFFIXES:
            candidates.append(path)

    if reference_images_dir:
        directory = Path(reference_images_dir).expanduser()
        if directory.exists():
            for path in sorted(directory.iterdir()):
                if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                    candidates.append(path)

    unique_candidates: list[Path] = []
    seen: set[Path] = set()
    for path in candidates:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique_candidates.append(resolved)
        if len(unique_candidates) >= max_images:
            break
    return unique_candidates


def build_hunyuan_command_preview(payload: dict[str, Any], *, binary_name: str) -> list[str]:
    command = [binary_name, payload["entrypoint_path"]]
    command.extend(payload.get("extra_args", []))
    command.extend(
        [
            "--output",
            payload["generated_mesh_path"],
            "--metadata-output",
            payload["output_asset_path"],
            "--prompt-file",
            payload["prompt_path"],
        ]
    )
    for reference_image in payload.get("reference_image_paths", []):
        command.extend(["--reference-image", reference_image])
    return command


def build_hunyuan_command(binary_path: str, payload: dict[str, Any]) -> list[str]:
    command = [binary_path, payload["entrypoint_path"]]
    command.extend(payload.get("extra_args", []))
    command.extend(
        [
            "--output",
            payload["generated_mesh_path"],
            "--metadata-output",
            payload["output_asset_path"],
            "--prompt-file",
            payload["prompt_path"],
        ]
    )
    for reference_image in payload.get("reference_image_paths", []):
        command.extend(["--reference-image", reference_image])
    return command


def build_hunyuan_api_server_command(profile: HunyuanCharacterProfile) -> list[str]:
    repo_root = Path(profile.repo_path).expanduser() if profile.repo_path else None
    api_server_path = repo_root / "api_server.py" if repo_root else Path("api_server.py")
    return [
        profile.binary_name,
        str(api_server_path),
        "--host",
        profile.api_host,
        "--port",
        str(profile.api_port),
        "--model_path",
        profile.model_path,
        "--tex_model_path",
        profile.tex_model_path,
        "--device",
        profile.device,
    ]


def _load_reference_bytes(reference_path: str) -> str:
    return base64.b64encode(Path(reference_path).read_bytes()).decode("utf-8")


def build_hunyuan_api_request_payload(payload: dict[str, Any], profile: HunyuanCharacterProfile) -> dict[str, Any]:
    request_payload: dict[str, Any] = {
        "octree_resolution": profile.octree_resolution,
        "num_inference_steps": profile.num_inference_steps,
        "guidance_scale": profile.guidance_scale,
        "texture": False,
    }
    reference_paths = payload.get("reference_image_paths", [])
    if reference_paths:
        request_payload["image"] = _load_reference_bytes(reference_paths[0])
    else:
        request_payload["text"] = payload["prompt"]
    return request_payload


def build_hunyuan_character_payload(
    *,
    character: Character,
    visual_style: str,
    output_dir: str | Path,
    profile: HunyuanCharacterProfile | None = None,
) -> dict[str, Any]:
    profile = profile or HunyuanCharacterProfile()
    render_dir = Path(output_dir)
    render_dir.mkdir(parents=True, exist_ok=True)
    slug = safe_slug(character.name)
    payload_path = render_dir / f"{slug}_hunyuan_payload.json"
    prompt_path = render_dir / f"{slug}_hunyuan_prompt.txt"
    output_asset_path = render_dir / f"{slug}_hunyuan_character_asset.json"
    generated_mesh_path = render_dir / f"{slug}_hunyuan_character.glb"

    repo_root = Path(profile.repo_path).expanduser() if profile.repo_path else None
    raw_entrypoint = Path(profile.entrypoint).expanduser()
    workspace_root = Path(__file__).resolve().parents[2]
    if raw_entrypoint.is_absolute():
        entrypoint_path = raw_entrypoint
    elif repo_root and (repo_root / raw_entrypoint).exists():
        entrypoint_path = repo_root / raw_entrypoint
    else:
        entrypoint_path = workspace_root / raw_entrypoint
    reference_image_paths = discover_reference_images(
        explicit_paths=profile.reference_image_paths,
        reference_images_dir=profile.reference_images_dir,
        max_images=profile.max_reference_images,
    )
    prompt = build_hunyuan_character_prompt(character, visual_style)
    prompt_path.write_text(prompt, encoding="utf-8")

    payload: dict[str, Any] = {
        "provider": "hunyuan_character",
        "status": "prepared",
        "model_name": profile.model_name,
        "binary_name": profile.binary_name,
        "repo_path": str(repo_root) if repo_root else None,
        "entrypoint_path": str(entrypoint_path) if entrypoint_path else None,
        "character": {
            "character_id": character.character_id,
            "name": character.name,
            "inspiration_source": character.inspiration_source,
            "social_role": character.social_role,
            "archetype": character.archetype,
            "speech_style": character.speech_style,
            "voice_style": character.voice_style,
            "visual_design_rules": character.visual_design_rules,
            "recurring_conflict_triggers": character.recurring_conflict_triggers,
        },
        "visual_style": visual_style,
        "prompt": prompt,
        "prompt_path": str(prompt_path),
        "reference_image_paths": [str(path) for path in reference_image_paths],
        "reference_image_count": len(reference_image_paths),
        "output_asset_path": str(output_asset_path),
        "generated_mesh_path": str(generated_mesh_path),
        "payload_path": str(payload_path),
        "extra_args": list(profile.extra_args),
        "api_base_url": profile.api_base_url,
        "api_server_command": build_hunyuan_api_server_command(profile),
        "api_request_payload_preview": {
            "has_reference_image": bool(reference_image_paths),
            "octree_resolution": profile.octree_resolution,
            "num_inference_steps": profile.num_inference_steps,
            "guidance_scale": profile.guidance_scale,
            "texture": False,
        },
        "command_preview": [],
        "notes": [
            "Bounded Hunyuan-style scaffold for free-first character generation.",
            "This package stores prompt, repo, and reference image context even when the local repo is missing.",
            "The scaffold returns a structured manifest path so downstream code can keep moving without Blender changes.",
            "The preferred open-source execution path is the local Hunyuan API server with a reference image.",
        ],
    }
    payload["command_preview"] = build_hunyuan_command_preview(payload, binary_name=profile.binary_name)
    payload_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


class HunyuanCharacterProvider(ImageGenerationProvider):
    name = "hunyuan_character"

    def __init__(self, profile: HunyuanCharacterProfile | None = None) -> None:
        self.profile = profile or HunyuanCharacterProfile()

    def resolve_binary(self) -> str | None:
        return shutil.which(self.profile.binary_name)

    def resolve_repo_root(self) -> Path | None:
        if not self.profile.repo_path:
            return None
        repo_root = Path(self.profile.repo_path).expanduser()
        if repo_root.exists():
            return repo_root
        return None

    def resolve_entrypoint_path(self) -> Path | None:
        raw_entrypoint = Path(self.profile.entrypoint).expanduser()
        workspace_root = Path(__file__).resolve().parents[2]
        if raw_entrypoint.is_absolute():
            entrypoint = raw_entrypoint
        else:
            repo_root = self.resolve_repo_root()
            entrypoint = repo_root / raw_entrypoint if repo_root and (repo_root / raw_entrypoint).exists() else workspace_root / raw_entrypoint
        if entrypoint.exists():
            return entrypoint
        return None

    def resolve_api_server_path(self) -> Path | None:
        repo_root = self.resolve_repo_root()
        if repo_root is None:
            return None
        api_server = repo_root / "api_server.py"
        if api_server.exists():
            return api_server
        return None

    def can_use_api_server_mode(self) -> bool:
        return self.resolve_api_server_path() is not None

    def with_reference_images(self, reference_image_paths: Sequence[str]) -> "HunyuanCharacterProvider":
        return HunyuanCharacterProvider(
            HunyuanCharacterProfile(
                **{
                    **self.profile.__dict__,
                    "reference_image_paths": tuple(reference_image_paths),
                }
            )
        )

    def _call_api_server(
        self,
        *,
        payload: dict[str, Any],
        output_dir: Path,
    ) -> dict[str, Any]:
        api_base_url = (self.profile.api_base_url or "").rstrip("/")
        request_payload = build_hunyuan_api_request_payload(payload, self.profile)
        output_mesh_path = output_dir / f"{safe_slug(payload['character']['name'])}_hunyuan_character.glb"
        response = requests.post(
            f"{api_base_url}/generate",
            json=request_payload,
            timeout=(5, self.profile.request_timeout_seconds),
        )
        if response.status_code != 200:
            return self._finalize_result(
                payload=payload,
                status="failed",
                reason="hunyuan_api_generation_failed",
                render_attempted=True,
                stdout="",
                stderr=response.text,
                returncode=response.status_code,
                command=payload.get("api_server_command"),
            )

        output_mesh_path.write_bytes(response.content)
        return self._finalize_result(
            payload=payload,
            status="succeeded",
            reason=None,
            render_attempted=True,
            stdout="",
            stderr="",
            returncode=0,
            command=payload.get("api_server_command"),
        )

    def _finalize_result(
        self,
        *,
        payload: dict[str, Any],
        status: str,
        reason: str | None,
        render_attempted: bool,
        stdout: str = "",
        stderr: str = "",
        returncode: int | None = None,
        binary_path: str | None = None,
        command: list[str] | None = None,
    ) -> dict[str, Any]:
        path = payload["output_asset_path"]
        mesh_path = payload.get("generated_mesh_path")
        if mesh_path:
            path = mesh_path
        result = {
            **payload,
            "kind": "character_asset_package",
            "path": path,
            "status": status,
            "reason": reason,
            "render_attempted": render_attempted,
            "stdout": stdout,
            "stderr": stderr,
            "returncode": returncode,
            "binary_path": binary_path,
            "command": command,
        }
        Path(payload["output_asset_path"]).write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result

    def generate_character_asset(self, character: Character, visual_style: str, output_dir: str) -> dict[str, Any]:
        payload = build_hunyuan_character_payload(
            character=character,
            visual_style=visual_style,
            output_dir=output_dir,
            profile=self.profile,
        )

        binary_path = self.resolve_binary()
        repo_root = self.resolve_repo_root()
        entrypoint_path = self.resolve_entrypoint_path()
        api_server_path = self.resolve_api_server_path()
        if not binary_path:
            return self._finalize_result(
                payload=payload,
                status="unavailable",
                reason="hunyuan_binary_not_found",
                render_attempted=False,
            )
        if repo_root is None:
            return self._finalize_result(
                payload=payload,
                status="unavailable",
                reason="hunyuan_repo_not_found",
                render_attempted=False,
                binary_path=binary_path,
            )
        if entrypoint_path is None and api_server_path is None:
            return self._finalize_result(
                payload=payload,
                status="unavailable",
                reason="hunyuan_entrypoint_missing",
                render_attempted=False,
                binary_path=binary_path,
            )

        if self.profile.prefer_api_server and api_server_path is not None and entrypoint_path is None:
            try:
                payload["generated_mesh_path"] = str(
                    Path(output_dir) / f"{safe_slug(character.name)}_hunyuan_character.glb"
                )
                return self._call_api_server(payload=payload, output_dir=Path(output_dir))
            except requests.RequestException as exc:
                return self._finalize_result(
                    payload=payload,
                    status="setup_required",
                    reason="hunyuan_api_server_unreachable",
                    render_attempted=False,
                    stderr=str(exc),
                    binary_path=binary_path,
                    command=payload.get("api_server_command"),
                )

        if entrypoint_path is None and api_server_path is not None:
            return self._finalize_result(
                payload=payload,
                status="setup_required",
                reason="hunyuan_api_server_required",
                render_attempted=False,
                binary_path=binary_path,
                command=payload.get("api_server_command"),
            )

        command = build_hunyuan_command(binary_path, payload)
        completed = subprocess.run(command, capture_output=True, text=True)
        status = "succeeded" if completed.returncode == 0 else "failed"
        reason = None if completed.returncode == 0 else "hunyuan_generation_failed"
        return self._finalize_result(
            payload=payload,
            status=status,
            reason=reason,
            render_attempted=True,
            stdout=completed.stdout,
            stderr=completed.stderr,
            returncode=completed.returncode,
            binary_path=binary_path,
            command=command,
        )

    def generate_scene_asset(self, prompt: str, output_dir: str) -> dict[str, Any]:
        render_dir = Path(output_dir)
        render_dir.mkdir(parents=True, exist_ok=True)
        slug = safe_slug(prompt[:48] if prompt else "scene")
        payload_path = render_dir / f"{slug}_scene_reference_payload.json"
        output_asset_path = render_dir / f"{slug}_scene_reference_package.json"
        payload: dict[str, Any] = {
            "provider": self.name,
            "status": "prepared",
            "reason": None,
            "kind": "scene_reference_package",
            "prompt": prompt,
            "payload_path": str(payload_path),
            "output_asset_path": str(output_asset_path),
            "notes": [
                "Scene scaffolding is intentionally lightweight in this free-first provider.",
                "Use the returned package as a prompt/reference manifest for downstream scene generation.",
            ],
        }
        payload["command_preview"] = []
        payload_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        output_asset_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return {
            **payload,
            "path": str(output_asset_path),
        }
