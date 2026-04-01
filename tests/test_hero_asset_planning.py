from __future__ import annotations

from pathlib import Path

from app.assets.hero_generation import HeroAssetPlanningService
from app.assets.service import AssetService
from app.config.settings import Settings
from app.projects.samples import build_ai_wars_project
from app.providers.registry import ProviderRegistry
from app.storage.repositories import (
    AnimationPresetRepository,
    AssetBundleRepository,
    CharacterAssetRepository,
    SceneTemplateRepository,
)


def make_asset_service(base_dir: Path) -> AssetService:
    return AssetService(
        CharacterAssetRepository(base_dir),
        SceneTemplateRepository(base_dir),
        AnimationPresetRepository(base_dir),
        AssetBundleRepository(base_dir),
    )


def test_hero_cast_plan_imports_references_and_builds_specs(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    output_dir = tmp_path / "output"
    repo_dir = tmp_path / "hunyuan_repo"
    repo_dir.mkdir(parents=True, exist_ok=True)
    (repo_dir / "api_server.py").write_text("print('api server stub')", encoding="utf-8")
    settings = Settings(
        data_dir=data_dir,
        output_dir=output_dir,
        hunyuan_repo_path=repo_dir,
    )
    asset_service = make_asset_service(data_dir)
    registry = ProviderRegistry(settings)
    planning_service = HeroAssetPlanningService(asset_service, registry, settings)

    project = build_ai_wars_project(name="AI Wars")
    project.project_id = "project_test"
    asset_service.bootstrap_project_assets(project)

    reference = tmp_path / "reference_board.png"
    reference.write_bytes(b"fake-image")

    plan = planning_service.plan_hero_cast(
        project=project,
        reference_image_paths=[str(reference)],
        style_notes="rounded human commercial 3d library quality",
    )

    assert plan.project_id == project.project_id
    assert len(plan.imported_reference_images) == 1
    assert plan.imported_reference_images[0].imported_path.endswith("reference_board.png")
    assert plan.generation_specs
    assert all(spec.reference_image_paths for spec in plan.generation_specs)
    assert all(not spec.generation_reference_paths for spec in plan.generation_specs)
    assert all(spec.inspiration_reference_paths for spec in plan.generation_specs)
    assert all(spec.payload_path is None for spec in plan.generation_specs)
    assert all("rounded human" in spec.metadata["style_summary"] for spec in plan.generation_specs)
    assert all(spec.status == "needs_direct_refs" for spec in plan.generation_specs)

    project_assets = asset_service.list_project_assets(project.project_id)["character_assets"]
    assert project_assets
    assert all(asset.reference_paths for asset in project_assets)
    assert all(asset.metadata.get("hero_inspiration_reference_paths") for asset in project_assets)


def test_generate_hero_cast_runs_provider_and_updates_assets(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "data"
    output_dir = tmp_path / "output"
    repo_dir = tmp_path / "hunyuan_repo"
    repo_dir.mkdir(parents=True, exist_ok=True)
    (repo_dir / "api_server.py").write_text("print('api server stub')", encoding="utf-8")
    settings = Settings(
        data_dir=data_dir,
        output_dir=output_dir,
        hunyuan_repo_path=repo_dir,
    )
    asset_service = make_asset_service(data_dir)
    registry = ProviderRegistry(settings)
    planning_service = HeroAssetPlanningService(asset_service, registry, settings)

    project = build_ai_wars_project(name="AI Wars")
    project.project_id = "project_generate"
    asset_service.bootstrap_project_assets(project)

    inspiration = tmp_path / "reference_board.png"
    inspiration.write_bytes(b"fake-image")
    direct = tmp_path / "rex_front_body.png"
    direct.write_bytes(b"fake-image")

    def fake_generate_character_asset(self, character, visual_style, output_dir):
        mesh_path = Path(output_dir) / f"{character.character_id}.glb"
        mesh_path.write_bytes(b"mesh")
        return {
            "provider": "hunyuan_character",
            "status": "succeeded",
            "path": str(mesh_path),
            "output_asset_path": str(Path(output_dir) / f"{character.character_id}.json"),
        }

    def fake_render_mesh_preview(*, blender_binary, mesh_path, preview_output_path, timeout_seconds=300):
        preview_path = Path(preview_output_path)
        preview_path.write_bytes(b"preview")
        return {
            "status": "succeeded",
            "preview_path": str(preview_path),
            "command": [blender_binary, mesh_path],
            "returncode": 0,
            "stdout": "",
            "stderr": "",
        }

    monkeypatch.setattr("app.providers.hunyuan_character.HunyuanCharacterProvider.generate_character_asset", fake_generate_character_asset)
    monkeypatch.setattr("app.assets.hero_generation.render_mesh_preview", fake_render_mesh_preview)

    result = planning_service.generate_hero_cast(
        project=project,
        reference_image_paths=[str(inspiration), str(direct)],
        style_notes="premium stylized human",
    )

    assert result.metadata["requested_count"] == len(project.show_bible.cast)
    assert result.metadata["successful_count"] == len(project.show_bible.cast)
    assert result.metadata["generation_reference_count"] == len(project.show_bible.cast)
    assert result.metadata["inspiration_reference_count"] == len(project.show_bible.cast)
    assert all(item.preview_path for item in result.generation_results)
    assert all(item.generation_reference_paths for item in result.generation_results)
    project_assets = asset_service.list_project_assets(project.project_id)["character_assets"]
    assert all(asset.metadata.get("generated_mesh_path") for asset in project_assets)
    assert all(asset.metadata.get("generated_preview_path") for asset in project_assets)


def test_hero_cast_plan_prepares_payload_when_direct_refs_exist(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    output_dir = tmp_path / "output"
    repo_dir = tmp_path / "hunyuan_repo"
    repo_dir.mkdir(parents=True, exist_ok=True)
    (repo_dir / "api_server.py").write_text("print('api server stub')", encoding="utf-8")
    settings = Settings(
        data_dir=data_dir,
        output_dir=output_dir,
        hunyuan_repo_path=repo_dir,
    )
    asset_service = make_asset_service(data_dir)
    registry = ProviderRegistry(settings)
    planning_service = HeroAssetPlanningService(asset_service, registry, settings)

    project = build_ai_wars_project(name="AI Wars")
    project.project_id = "project_direct_refs"
    asset_service.bootstrap_project_assets(project)

    inspiration = tmp_path / "reference_board.png"
    inspiration.write_bytes(b"fake-image")
    direct = tmp_path / "rex_front_body.png"
    direct.write_bytes(b"fake-image")

    plan = planning_service.plan_hero_cast(
        project=project,
        reference_image_paths=[str(inspiration), str(direct)],
        style_notes="premium stylized human",
    )

    assert all(spec.status == "prepared" for spec in plan.generation_specs)
    assert all(spec.payload_path for spec in plan.generation_specs)
    assert all(spec.generation_reference_paths == [plan.imported_reference_images[1].imported_path] for spec in plan.generation_specs)
    assert all(spec.inspiration_reference_paths == [plan.imported_reference_images[0].imported_path] for spec in plan.generation_specs)


def test_hero_cast_plan_supports_per_character_reference_packs(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    output_dir = tmp_path / "output"
    repo_dir = tmp_path / "hunyuan_repo"
    repo_dir.mkdir(parents=True, exist_ok=True)
    (repo_dir / "api_server.py").write_text("print('api server stub')", encoding="utf-8")
    settings = Settings(
        data_dir=data_dir,
        output_dir=output_dir,
        hunyuan_repo_path=repo_dir,
    )
    asset_service = make_asset_service(data_dir)
    registry = ProviderRegistry(settings)
    planning_service = HeroAssetPlanningService(asset_service, registry, settings)

    project = build_ai_wars_project(name="AI Wars")
    project.project_id = "project_character_refs"
    asset_service.bootstrap_project_assets(project)

    mood = tmp_path / "style_board.png"
    mood.write_bytes(b"fake-image")
    rex_front = tmp_path / "rex_front_body.png"
    rex_front.write_bytes(b"fake-image")

    target_character_id = project.show_bible.cast[0].character_id
    plan = planning_service.plan_hero_cast(
        project=project,
        reference_image_paths=[str(mood)],
        character_reference_image_paths={target_character_id: [str(rex_front)]},
        style_notes="premium stylized human",
    )

    first_spec = next(spec for spec in plan.generation_specs if spec.character_id == target_character_id)
    other_specs = [spec for spec in plan.generation_specs if spec.character_id != target_character_id]

    assert first_spec.status == "prepared"
    assert len(first_spec.generation_reference_paths) == 1
    assert first_spec.inspiration_reference_paths
    assert all(spec.status == "needs_direct_refs" for spec in other_specs)
