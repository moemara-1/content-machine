from __future__ import annotations

from pathlib import Path

from app.assets.assembly import AssetAssemblyService
from app.assets.service import AssetService
from app.config.settings import Settings
from app.continuity.service import ContinuityService
from app.projects.samples import build_ai_wars_project
from app.providers.registry import ProviderRegistry
from app.scoring.service import ScoreService
from app.storage.repositories import (
    AnimationPresetRepository,
    AssetBundleRepository,
    CharacterAssetRepository,
    SceneTemplateRepository,
)
from app.story_engine.originality import OriginalityGuardrailService
from app.story_engine.service import StoryEngineService


def test_asset_assembly_builds_structured_episode_package(tmp_path: Path):
    project = build_ai_wars_project()
    project.project_id = "project_asset_assembly"
    project.config.show_bible.show_id = project.project_id

    asset_service = AssetService(
        CharacterAssetRepository(tmp_path),
        SceneTemplateRepository(tmp_path),
        AnimationPresetRepository(tmp_path),
        AssetBundleRepository(tmp_path),
    )
    asset_service.bootstrap_project_assets(project)

    registry = ProviderRegistry(
        Settings(
            data_dir=tmp_path / "data",
            output_dir=tmp_path / "output",
            default_script_provider="template",
            openai_api_key=None,
        )
    )
    originality = OriginalityGuardrailService()
    continuity = ContinuityService()
    score = ScoreService(originality, continuity)
    story = StoryEngineService(continuity, score, originality, registry.get_script_provider())

    idea = story.generate_episode_ideas(project, count=1)[0]
    episode = story.create_episode(project, idea)

    assembly = AssetAssemblyService(asset_service).assemble_episode_assets(episode)

    assert assembly.project_id == project.project_id
    assert assembly.episode_id == episode.episode_id
    assert assembly.bundle_id is not None
    assert assembly.scene is not None
    assert assembly.motion is not None
    assert len(assembly.characters) >= 1
    assert len(assembly.shots) == len(episode.shot_plan)
    assert all(binding.character_asset_id for binding in assembly.characters)
    assert "visual_profile" in assembly.characters[0].metadata
    assert assembly.characters[0].metadata["visual_profile"]["style_directives"][0] == "premium_collectible_toy_grade"
    assert "line" in assembly.characters[0].metadata["visual_profile"]["palette"]
    assert assembly.characters[0].metadata["visual_profile"]["materials"]["finish"] == "collectible_toy_grade_gloss"
    assert "visual_profile" in assembly.scene.metadata
    assert assembly.scene.metadata["visual_profile"]["toy_grade_lighting"] is True
    assert "visual_profile" in assembly.motion.metadata
    assert assembly.motion.metadata["visual_profile"]["motion_style"] == assembly.motion.motion_style
