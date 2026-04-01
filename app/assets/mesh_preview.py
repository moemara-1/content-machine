from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def _resolve_blender_binary(raw_path: str) -> str | None:
    candidate = Path(raw_path).expanduser()
    if candidate.exists():
        return str(candidate)
    return shutil.which(raw_path)


def render_mesh_preview(
    *,
    blender_binary: str,
    mesh_path: str,
    preview_output_path: str,
    timeout_seconds: int = 300,
) -> dict[str, object]:
    resolved_binary = _resolve_blender_binary(blender_binary)
    if not resolved_binary:
        return {
            "status": "unavailable",
            "reason": "blender_binary_not_found",
            "preview_path": None,
        }

    script_path = Path(__file__).resolve().parents[1] / "rendering" / "blender_mesh_preview.py"
    preview_path = Path(preview_output_path).expanduser().resolve()
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        resolved_binary,
        "--background",
        "--factory-startup",
        "--python",
        str(script_path),
        "--",
        str(Path(mesh_path).expanduser().resolve()),
        str(preview_path),
    ]
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        check=False,
    )
    return {
        "status": "succeeded" if completed.returncode == 0 and preview_path.exists() else "failed",
        "reason": None if completed.returncode == 0 and preview_path.exists() else "preview_render_failed",
        "preview_path": str(preview_path) if preview_path.exists() else None,
        "command": command,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }
