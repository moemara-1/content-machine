from __future__ import annotations

from pathlib import Path

from app.models.assets import (
    AnimationPreset,
    AssetBundle,
    AssetBundleType,
    AssetOrigin,
    AssetQualityTier,
    CharacterAsset,
    SceneTemplate,
)
from app.models.common import ContentMode, VisualMode, VisualPipelineType, VisualStyle
from app.storage.repositories import (
    AnimationPresetRepository,
    AssetBundleRepository,
    CharacterAssetRepository,
    SceneTemplateRepository,
)


def build_character_asset() -> CharacterAsset:
    return CharacterAsset(
        project_id="project_ai_wars",
        name="Rex Reply",
        inspiration_source="overconfident star",
        social_role="main cast instigator",
        archetype="status-chaser",
        flaws=["overbearing", "self-serious"],
        strengths=["confident", "quick-witted"],
        insecurities=["being ignored"],
        speech_style="fast and performative",
        voice_style="bright and sharp",
        visual_design_rules=["big silhouette", "clear face shape", "high-contrast outfit"],
        recurring_conflict_triggers=["someone else gets attention", "public correction"],
        relationship_notes=["sparks with Claressa", "annoys Jemma"],
        asset_origin=AssetOrigin.GENERATED,
        quality_tier=AssetQualityTier.TEST,
        visual_style=VisualStyle.GLOSSY_STYLIZED,
        visual_mode=VisualMode.BALANCED,
        content_modes=[ContentMode.FICTIONAL_SERIES],
        reference_paths=["/assets/rex/concept.png"],
        tags=["hero", "core-cast"],
        notes=["lock the silhouette before generating variants"],
        metadata={"rig_hint": "humanoid_biped"},
    )


def build_scene_template() -> SceneTemplate:
    return SceneTemplate(
        project_id="project_ai_wars",
        name="Apartment Blowup Set",
        format_types=["friend_group_sitcom", "mockumentary"],
        environment_type="shared apartment living room",
        set_description="A compact living room that reads well in vertical video.",
        camera_rules=["favor push-ins", "save wide shots for reversals"],
        lighting_rules=["keep faces bright", "use a soft practical rim"],
        props=["couch", "lamp", "coffee table"],
        reusable_character_count=3,
        asset_origin=AssetOrigin.CURATED,
        quality_tier=AssetQualityTier.TEST,
        visual_styles=[VisualStyle.GLOSSY_STYLIZED, VisualStyle.CINEMATIC_SEMI_REAL],
        visual_pipelines=[VisualPipelineType.CHARACTER_FAKE_3D],
        content_modes=[ContentMode.FICTIONAL_SERIES],
        tags=["main-set"],
        notes=["designed for argument scenes and status flips"],
        metadata={"aspect_ratio": "9:16"},
    )


def build_animation_preset() -> AnimationPreset:
    return AnimationPreset(
        project_id="project_ai_wars",
        name="Status Flip Beat Pack",
        motion_style="snappy sitcom escalation",
        camera_moves=["slow_push_in", "shot_reverse_shot", "reaction_cut"],
        expression_rules=["raise eyebrows on the turn", "hold disbelief one beat longer"],
        reaction_beats=["awkward silence", "smug pause", "embarrassed lookaway"],
        transition_rules=["hard cut on punchline", "linger on reaction"],
        lip_sync_mode="basic_visemes",
        duration_band="short_story",
        asset_origin=AssetOrigin.HYBRID,
        quality_tier=AssetQualityTier.PRODUCTION,
        supported_pipelines=[VisualPipelineType.CHARACTER_FAKE_3D],
        supported_modes=[ContentMode.FICTIONAL_SERIES],
        tags=["core", "reuse"],
        notes=["works for the main cast and can be reused across episodes"],
        metadata={"camera_speed": "medium"},
    )


def build_bundle(character: CharacterAsset, scene: SceneTemplate, animation: AnimationPreset) -> AssetBundle:
    return AssetBundle(
        project_id="project_ai_wars",
        name="AI Wars Launch Kit",
        bundle_type=AssetBundleType.COMPLETE_PRESET,
        content_modes=[ContentMode.FICTIONAL_SERIES],
        visual_styles=[VisualStyle.GLOSSY_STYLIZED],
        visual_pipelines=[VisualPipelineType.CHARACTER_FAKE_3D],
        visual_modes=[VisualMode.CHEAP, VisualMode.BALANCED],
        character_asset_ids=[character.character_asset_id],
        scene_template_ids=[scene.scene_template_id],
        animation_preset_ids=[animation.animation_preset_id],
        asset_origin=AssetOrigin.GENERATED,
        quality_tier=AssetQualityTier.TEST,
        notes=["bundle the starter cast, main set, and first motion pack"],
        tags=["starter-kit"],
        metadata={"priority": "high"},
    )


def test_asset_models_round_trip_through_json_serialization():
    character = build_character_asset()
    payload = character.model_dump(mode="json")

    restored = CharacterAsset.model_validate(payload)

    assert restored.character_asset_id == character.character_asset_id
    assert restored.asset_origin == AssetOrigin.GENERATED
    assert restored.quality_tier == AssetQualityTier.TEST
    assert restored.content_modes == [ContentMode.FICTIONAL_SERIES]
    assert restored.reference_paths == ["/assets/rex/concept.png"]
    assert restored.metadata["rig_hint"] == "humanoid_biped"


def test_asset_repositories_save_get_list_and_delete(tmp_path: Path):
    character_repo = CharacterAssetRepository(tmp_path)
    scene_repo = SceneTemplateRepository(tmp_path)
    animation_repo = AnimationPresetRepository(tmp_path)
    bundle_repo = AssetBundleRepository(tmp_path)

    character = build_character_asset()
    scene = build_scene_template()
    animation = build_animation_preset()
    bundle = build_bundle(character, scene, animation)

    character_repo.save(character)
    scene_repo.save(scene)
    animation_repo.save(animation)
    bundle_repo.save(bundle)

    assert character_repo.get(character.character_asset_id) == character
    assert scene_repo.get(scene.scene_template_id) == scene
    assert animation_repo.get(animation.animation_preset_id) == animation
    assert bundle_repo.get(bundle.bundle_id) == bundle

    assert character_repo.list()[0].character_asset_id == character.character_asset_id
    assert scene_repo.list()[0].scene_template_id == scene.scene_template_id
    assert animation_repo.list()[0].animation_preset_id == animation.animation_preset_id
    assert bundle_repo.list()[0].bundle_id == bundle.bundle_id

    assert (tmp_path / "assets" / "characters" / f"{character.character_asset_id}.json").exists()
    assert (tmp_path / "assets" / "scenes" / f"{scene.scene_template_id}.json").exists()
    assert (tmp_path / "assets" / "animations" / f"{animation.animation_preset_id}.json").exists()
    assert (tmp_path / "assets" / "bundles" / f"{bundle.bundle_id}.json").exists()

    bundle_repo.delete(bundle.bundle_id)
    assert bundle_repo.get(bundle.bundle_id) is None


def test_asset_bundle_serializes_references_cleanly():
    character = build_character_asset()
    scene = build_scene_template()
    animation = build_animation_preset()
    bundle = build_bundle(character, scene, animation)

    payload = bundle.model_dump(mode="json")

    assert payload["bundle_type"] == "complete_preset"
    assert payload["content_modes"] == ["fictional_series"]
    assert payload["visual_pipelines"] == ["character_fake_3d"]
    assert payload["character_asset_ids"] == [character.character_asset_id]
    assert payload["scene_template_ids"] == [scene.scene_template_id]
    assert payload["animation_preset_ids"] == [animation.animation_preset_id]
