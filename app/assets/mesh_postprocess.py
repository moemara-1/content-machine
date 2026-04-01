from __future__ import annotations

from pathlib import Path

import trimesh
from trimesh.smoothing import filter_taubin


def _mesh_stats(mesh: trimesh.Trimesh) -> dict[str, object]:
    return {
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "watertight": bool(mesh.is_watertight),
        "extents": [float(value) for value in mesh.extents],
    }


def postprocess_mesh(
    *,
    mesh_path: str,
    cleaned_output_path: str,
    smoothing_iterations: int = 5,
) -> dict[str, object]:
    source_path = Path(mesh_path).expanduser().resolve()
    cleaned_path = Path(cleaned_output_path).expanduser().resolve()
    cleaned_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        mesh = trimesh.load(source_path, force="mesh")
    except Exception as exc:
        return {
            "status": "failed",
            "reason": "mesh_load_failed",
            "error": str(exc),
            "cleaned_mesh_path": None,
        }
    if not isinstance(mesh, trimesh.Trimesh):
        return {
            "status": "failed",
            "reason": "mesh_load_failed",
            "cleaned_mesh_path": None,
        }

    original_stats = _mesh_stats(mesh)
    mesh.remove_unreferenced_vertices()
    mesh.remove_infinite_values()
    mesh.update_faces(mesh.nondegenerate_faces())
    mesh.remove_unreferenced_vertices()
    mesh.update_faces(mesh.unique_faces())
    mesh.remove_unreferenced_vertices()
    mesh.process(validate=False)
    if smoothing_iterations > 0:
        filter_taubin(mesh, lamb=0.4, nu=-0.35, iterations=smoothing_iterations)
    mesh.remove_unreferenced_vertices()
    mesh.export(cleaned_path)

    return {
        "status": "succeeded",
        "reason": None,
        "cleaned_mesh_path": str(cleaned_path),
        "original_stats": original_stats,
        "cleaned_stats": _mesh_stats(mesh),
    }
