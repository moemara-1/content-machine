from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import Field

from app.models.common import (
    ContentMode,
    ModelBase,
    TimestampedModel,
    VisualMode,
    VisualPipelineType,
    VisualStyle,
    generate_id,
)


def _merge_unique_strings(values: list[str]) -> list[str]:
    seen: set[str] = set()
    merged: list[str] = []
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        merged.append(value)
    return merged


class AssetOrigin(str, Enum):
    GENERATED = "generated"
    CURATED = "curated"
    IMPORTED = "imported"
    HYBRID = "hybrid"


class AssetQualityTier(str, Enum):
    DRAFT = "draft"
    TEST = "test"
    PRODUCTION = "production"


class AssetScope(str, Enum):
    PROJECT = "project"
    GLOBAL = "global"


class CharacterAsset(TimestampedModel):
    character_asset_id: str = Field(default_factory=lambda: generate_id("char_asset"))
    project_id: str
    name: str
    inspiration_source: str
    social_role: str
    archetype: str
    flaws: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    insecurities: list[str] = Field(default_factory=list)
    speech_style: str
    voice_style: str
    visual_design_rules: list[str] = Field(default_factory=list)
    recurring_conflict_triggers: list[str] = Field(default_factory=list)
    relationship_notes: list[str] = Field(default_factory=list)
    asset_origin: AssetOrigin = AssetOrigin.GENERATED
    quality_tier: AssetQualityTier = AssetQualityTier.DRAFT
    scope: AssetScope = AssetScope.PROJECT
    visual_style: VisualStyle = VisualStyle.GLOSSY_STYLIZED
    visual_mode: VisualMode = VisualMode.CHEAP
    content_modes: list[ContentMode] = Field(default_factory=lambda: [ContentMode.FICTIONAL_SERIES])
    reference_paths: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def asset_id(self) -> str:
        return self.character_asset_id


class HeroCharacterAssetBlueprint(ModelBase):
    hero_key: str = "hero"
    name: str
    inspiration_source: str
    social_role: str
    archetype: str
    reference_paths: list[str] = Field(default_factory=list)
    reference_notes: list[str] = Field(default_factory=list)
    silhouette_rules: list[str] = Field(default_factory=list)
    face_read_rules: list[str] = Field(default_factory=list)
    pose_rules: list[str] = Field(default_factory=list)
    lighting_rules: list[str] = Field(default_factory=list)
    flaws: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    insecurities: list[str] = Field(default_factory=list)
    speech_style: str
    voice_style: str
    visual_design_rules: list[str] = Field(default_factory=list)
    recurring_conflict_triggers: list[str] = Field(default_factory=list)
    relationship_notes: list[str] = Field(default_factory=list)
    asset_origin: AssetOrigin = AssetOrigin.CURATED
    quality_tier: AssetQualityTier = AssetQualityTier.TEST
    scope: AssetScope = AssetScope.PROJECT
    visual_style: VisualStyle = VisualStyle.GLOSSY_STYLIZED
    visual_mode: VisualMode = VisualMode.BALANCED
    content_modes: list[ContentMode] = Field(default_factory=lambda: [ContentMode.FICTIONAL_SERIES])
    tags: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def build_character_asset(self, project_id: str, character_asset_id: str | None = None) -> CharacterAsset:
        visual_design_rules = _merge_unique_strings(
            [
                *self.visual_design_rules,
                *self.silhouette_rules,
                *self.face_read_rules,
                *self.pose_rules,
                *self.lighting_rules,
            ]
        )
        metadata = {
            **self.metadata,
            "hero_key": self.hero_key,
            "reference_count": len(self.reference_paths),
            "reference_notes": self.reference_notes,
            "asset_goal": "reference-driven hero anchor",
        }
        payload: dict[str, Any] = {
            "project_id": project_id,
            "name": self.name,
            "inspiration_source": self.inspiration_source,
            "social_role": self.social_role,
            "archetype": self.archetype,
            "flaws": self.flaws,
            "strengths": self.strengths,
            "insecurities": self.insecurities,
            "speech_style": self.speech_style,
            "voice_style": self.voice_style,
            "visual_design_rules": visual_design_rules,
            "recurring_conflict_triggers": self.recurring_conflict_triggers,
            "relationship_notes": self.relationship_notes,
            "asset_origin": self.asset_origin,
            "quality_tier": self.quality_tier,
            "scope": self.scope,
            "visual_style": self.visual_style,
            "visual_mode": self.visual_mode,
            "content_modes": self.content_modes,
            "reference_paths": self.reference_paths,
            "tags": _merge_unique_strings([*self.tags, "hero", f"hero:{self.hero_key}", "reference-driven"]),
            "notes": _merge_unique_strings(
                [
                    *self.notes,
                    *self.reference_notes,
                    "Reference-driven hero asset blueprint for reusable project pipelines.",
                ]
            ),
            "metadata": metadata,
        }
        if character_asset_id is not None:
            payload["character_asset_id"] = character_asset_id
        return CharacterAsset(**payload)


class SceneTemplate(TimestampedModel):
    scene_template_id: str = Field(default_factory=lambda: generate_id("scene"))
    project_id: str
    name: str
    format_types: list[str] = Field(default_factory=list)
    environment_type: str
    set_description: str
    camera_rules: list[str] = Field(default_factory=list)
    lighting_rules: list[str] = Field(default_factory=list)
    props: list[str] = Field(default_factory=list)
    reusable_character_count: int = Field(default=0, ge=0)
    asset_origin: AssetOrigin = AssetOrigin.GENERATED
    quality_tier: AssetQualityTier = AssetQualityTier.DRAFT
    scope: AssetScope = AssetScope.PROJECT
    visual_styles: list[VisualStyle] = Field(default_factory=lambda: [VisualStyle.GLOSSY_STYLIZED])
    visual_pipelines: list[VisualPipelineType] = Field(default_factory=lambda: [VisualPipelineType.CHARACTER_FAKE_3D])
    content_modes: list[ContentMode] = Field(default_factory=lambda: [ContentMode.FICTIONAL_SERIES])
    tags: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def asset_id(self) -> str:
        return self.scene_template_id


class AnimationPreset(TimestampedModel):
    animation_preset_id: str = Field(default_factory=lambda: generate_id("anim"))
    project_id: str
    name: str
    motion_style: str
    camera_moves: list[str] = Field(default_factory=list)
    expression_rules: list[str] = Field(default_factory=list)
    reaction_beats: list[str] = Field(default_factory=list)
    transition_rules: list[str] = Field(default_factory=list)
    lip_sync_mode: str = "basic_visemes"
    duration_band: str = "short_story"
    asset_origin: AssetOrigin = AssetOrigin.GENERATED
    quality_tier: AssetQualityTier = AssetQualityTier.DRAFT
    scope: AssetScope = AssetScope.PROJECT
    supported_pipelines: list[VisualPipelineType] = Field(default_factory=lambda: [VisualPipelineType.CHARACTER_FAKE_3D])
    supported_modes: list[ContentMode] = Field(default_factory=lambda: [ContentMode.FICTIONAL_SERIES])
    tags: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def asset_id(self) -> str:
        return self.animation_preset_id


class AssetBundleType(str, Enum):
    SHOW_BIBLE = "show_bible"
    CHARACTER_SET = "character_set"
    SCENE_SYSTEM = "scene_system"
    MOTION_LIBRARY = "motion_library"
    COMPLETE_PRESET = "complete_preset"


class AssetBundle(TimestampedModel):
    bundle_id: str = Field(default_factory=lambda: generate_id("bundle"))
    project_id: str
    name: str
    bundle_type: AssetBundleType = AssetBundleType.COMPLETE_PRESET
    content_modes: list[ContentMode] = Field(default_factory=list)
    visual_styles: list[VisualStyle] = Field(default_factory=list)
    visual_pipelines: list[VisualPipelineType] = Field(default_factory=list)
    visual_modes: list[VisualMode] = Field(default_factory=list)
    character_asset_ids: list[str] = Field(default_factory=list)
    scene_template_ids: list[str] = Field(default_factory=list)
    animation_preset_ids: list[str] = Field(default_factory=list)
    asset_scope: AssetScope = AssetScope.PROJECT
    asset_origin: AssetOrigin = AssetOrigin.GENERATED
    quality_tier: AssetQualityTier = AssetQualityTier.DRAFT
    notes: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def asset_id(self) -> str:
        return self.bundle_id


class AssetRegistrySummary(ModelBase):
    project_id: str
    character_asset_count: int = Field(default=0, ge=0)
    scene_template_count: int = Field(default=0, ge=0)
    animation_preset_count: int = Field(default=0, ge=0)
    bundle_count: int = Field(default=0, ge=0)
    quality_tiers: dict[AssetQualityTier, int] = Field(default_factory=dict)
    asset_origins: dict[AssetOrigin, int] = Field(default_factory=dict)


class CharacterRenderBinding(ModelBase):
    character_asset_id: str
    character_id: str | None = None
    name: str
    social_role: str
    archetype: str
    voice_style: str
    speech_style: str
    role_in_episode: str = "supporting"
    visual_design_rules: list[str] = Field(default_factory=list)
    recurring_conflict_triggers: list[str] = Field(default_factory=list)
    dialogue_line_ids: list[str] = Field(default_factory=list)
    beat_ids: list[str] = Field(default_factory=list)
    shot_ids: list[str] = Field(default_factory=list)
    lip_sync_mode: str = "basic_visemes"
    reference_paths: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SceneRenderBinding(ModelBase):
    scene_template_id: str
    name: str
    environment_type: str
    set_description: str
    format_type: str | None = None
    camera_rules: list[str] = Field(default_factory=list)
    lighting_rules: list[str] = Field(default_factory=list)
    props: list[str] = Field(default_factory=list)
    reusable_character_count: int = Field(default=0, ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class MotionRenderBinding(ModelBase):
    animation_preset_id: str
    name: str
    motion_style: str
    camera_moves: list[str] = Field(default_factory=list)
    expression_rules: list[str] = Field(default_factory=list)
    reaction_beats: list[str] = Field(default_factory=list)
    transition_rules: list[str] = Field(default_factory=list)
    lip_sync_mode: str = "basic_visemes"
    duration_band: str = "short_story"
    metadata: dict[str, Any] = Field(default_factory=dict)


class ShotRenderBinding(ModelBase):
    shot_id: str
    order: int = Field(ge=1)
    beat_id: str | None = None
    camera: str
    setting: str
    duration_seconds: float = Field(gt=0)
    caption: str | None = None
    speaker_character_id: str | None = None
    speaker_asset_id: str | None = None
    animation_notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class EpisodeAssetAssembly(ModelBase):
    project_id: str
    episode_id: str
    visual_pipeline: VisualPipelineType
    visual_mode: VisualMode
    visual_style: VisualStyle
    bundle_id: str | None = None
    characters: list[CharacterRenderBinding] = Field(default_factory=list)
    scene: SceneRenderBinding | None = None
    motion: MotionRenderBinding | None = None
    shots: list[ShotRenderBinding] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class HeroReferenceImageKind(str, Enum):
    MOOD_BOARD = "mood_board"
    FACE_CLOSEUP = "face_closeup"
    FULL_BODY = "full_body"
    GROUP_SHOT = "group_shot"
    ENVIRONMENT = "environment"
    MATERIAL = "material"
    OTHER = "other"


class ImportedReferenceImage(ModelBase):
    source_path: str
    imported_path: str
    kind: HeroReferenceImageKind = HeroReferenceImageKind.OTHER
    label: str | None = None
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class HeroGenerationSpec(ModelBase):
    character_asset_id: str
    character_id: str | None = None
    name: str
    archetype: str
    provider_name: str
    prompt: str
    reference_image_paths: list[str] = Field(default_factory=list)
    generation_reference_paths: list[str] = Field(default_factory=list)
    inspiration_reference_paths: list[str] = Field(default_factory=list)
    payload_path: str | None = None
    output_asset_path: str | None = None
    status: str = "planned"
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class HeroCastGenerationPlan(TimestampedModel):
    hero_plan_id: str = Field(default_factory=lambda: generate_id("hero_plan"))
    project_id: str
    provider_name: str
    style_summary: str
    imported_reference_images: list[ImportedReferenceImage] = Field(default_factory=list)
    generation_specs: list[HeroGenerationSpec] = Field(default_factory=list)
    setup_steps: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class HeroGenerationResult(ModelBase):
    character_asset_id: str
    character_id: str | None = None
    name: str
    provider_name: str
    status: str = "planned"
    reason: str | None = None
    asset_path: str | None = None
    cleaned_asset_path: str | None = None
    preview_path: str | None = None
    payload_path: str | None = None
    reference_image_paths: list[str] = Field(default_factory=list)
    generation_reference_paths: list[str] = Field(default_factory=list)
    inspiration_reference_paths: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class HeroCastGenerationRun(TimestampedModel):
    hero_run_id: str = Field(default_factory=lambda: generate_id("hero_run"))
    project_id: str
    provider_name: str
    style_summary: str
    imported_reference_images: list[ImportedReferenceImage] = Field(default_factory=list)
    generation_results: list[HeroGenerationResult] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


AssetRecord = CharacterAsset | SceneTemplate | AnimationPreset | AssetBundle
AssetRecordType = Literal["character_asset", "scene_template", "animation_preset", "asset_bundle"]
