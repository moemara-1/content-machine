from __future__ import annotations

from pathlib import Path

import trimesh

from app.assets.mesh_postprocess import postprocess_mesh


def test_postprocess_mesh_exports_cleaned_glb(tmp_path: Path) -> None:
    mesh = trimesh.creation.box(extents=(1.0, 2.0, 0.5))
    source = tmp_path / "source.glb"
    cleaned = tmp_path / "cleaned.glb"
    mesh.export(source)

    result = postprocess_mesh(mesh_path=str(source), cleaned_output_path=str(cleaned))

    assert result["status"] == "succeeded"
    assert cleaned.exists()
    assert result["original_stats"]["vertices"] > 0
    assert result["cleaned_stats"]["faces"] > 0


def test_postprocess_mesh_handles_invalid_input(tmp_path: Path) -> None:
    source = tmp_path / "bad.glb"
    cleaned = tmp_path / "bad_cleaned.glb"
    source.write_bytes(b"not-a-real-glb")

    result = postprocess_mesh(mesh_path=str(source), cleaned_output_path=str(cleaned))

    assert result["status"] == "failed"
    assert result["cleaned_mesh_path"] is None
