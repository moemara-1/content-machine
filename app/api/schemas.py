from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field

from app.models.common import (
    ContentMode,
    DurationBand,
    HookStyle,
    ModelBase,
    NarratorMode,
    ProjectFeature,
    RecipeFamily,
    ToneMode,
    VisualMode,
    VisualStyle,
)
from app.models.experiments import ExperimentDimension
from app.models.project import IdentityReference


class CreateProjectRequest(ModelBase):
    name: str = "AI Wars"
    project_feature: ProjectFeature | None = None
    recipe_family: RecipeFamily = RecipeFamily.SERIES_3D
    content_mode: ContentMode = ContentMode.FICTIONAL_SERIES
    preset_id: str | None = "ai_wars"
    bootstrap_sample: bool = True
    overrides: dict[str, Any] = Field(default_factory=dict)


class CreateProjectFromBriefRequest(ModelBase):
    name: str
    project_feature: ProjectFeature | None = None
    recipe_family: RecipeFamily | None = None
    master_brief: str
    attachment_asset_ids: list[str] = Field(default_factory=list)
    reference_urls: list[str] = Field(default_factory=list)
    feature_defaults: dict[str, Any] = Field(default_factory=dict)
    overrides: dict[str, Any] = Field(default_factory=dict)
    initial_idea_count: int = Field(default=4, ge=0, le=12)


class RefineProjectBriefRequest(ModelBase):
    master_brief: str | None = None
    attachment_asset_ids: list[str] | None = None
    reference_urls: list[str] | None = None
    note: str | None = None
    regenerate_ideas: bool = False
    initial_idea_count: int = Field(default=4, ge=0, le=12)


class CreateShowRequest(ModelBase):
    title: str = "AI Wars"
    preset_id: str | None = "ai_wars"
    bootstrap_sample: bool = True
    overrides: dict[str, Any] = Field(default_factory=dict)


class GenerateIdeasRequest(ModelBase):
    count: int = Field(default=6, ge=1, le=20)
    format_types: list[str] | None = None
    narrator_modes: list[NarratorMode] | None = None
    tone_modes: list[ToneMode] | None = None
    duration_bands: list[DurationBand] | None = None
    hook_styles: list[HookStyle] | None = None


class CreateEpisodeRequest(ModelBase):
    idea_id: str | None = None
    variant_id: str | None = None
    auto_select_best: bool = True
    count_if_missing: int = Field(default=4, ge=1, le=10)
    visual_mode: VisualMode | None = None
    visual_style: VisualStyle | None = None


class CreateVariantsRequest(ModelBase):
    idea_id: str
    experiment_name: str = "Starter Variant Sweep"
    description: str = "Controlled creative sweep across wrapper, narrator, visual, and tone dimensions."
    dimensions: list[ExperimentDimension]
    max_variants: int = Field(default=4, ge=1, le=20)


class RenderEpisodeRequest(ModelBase):
    visual_mode: VisualMode | None = None
    provider_name: str | None = None


class ApprovePreviewRequest(ModelBase):
    approved_unit_ids: list[str] | None = None
    selected_stills: dict[str, str] = Field(default_factory=dict)
    premium_unit_ids: list[str] = Field(default_factory=list)


class ApprovePlanRequest(ModelBase):
    approved_unit_ids: list[str] | None = None


class PublishEpisodeRequest(ModelBase):
    provider_name: str | None = None
    caption_override: str | None = None
    schedule_at: datetime | None = None
    tiktok_account_alias: str | None = None
    tiktok_visibility: str = Field(default="public", pattern="^(public|private)$")
    tiktok_allow_comment: bool = True
    tiktok_allow_duet: bool = False
    tiktok_allow_stitch: bool = False
    tiktok_brand_organic: bool = False
    tiktok_branded_content: bool = False
    tiktok_ai_label: bool = False
    tiktok_proxy: str | None = None


class PublishOutputRequest(ModelBase):
    output_id: str
    provider_name: str | None = None
    caption_override: str | None = None
    schedule_at: datetime | None = None
    tiktok_account_alias: str | None = None
    tiktok_visibility: str = Field(default="public", pattern="^(public|private)$")
    tiktok_allow_comment: bool = True
    tiktok_allow_duet: bool = False
    tiktok_allow_stitch: bool = False
    tiktok_brand_organic: bool = False
    tiktok_branded_content: bool = False
    tiktok_ai_label: bool = False
    tiktok_proxy: str | None = None


class StartTikTokUploaderLoginRequest(ModelBase):
    username: str | None = None


class UpdatePublishJobStatusRequest(ModelBase):
    status: str
    external_id: str | None = None
    scheduled_at: datetime | None = None
    published_at: datetime | None = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    note: str | None = None


class UpdateProjectIdentityRequest(ModelBase):
    style_reference_paths: list[str] = Field(default_factory=list)
    character_references: list[IdentityReference] = Field(default_factory=list)
    environment_references: list[IdentityReference] = Field(default_factory=list)
    shot_seed_paths: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    merge: bool = True


class HeroCastPlanRequest(ModelBase):
    reference_image_paths: list[str] = Field(default_factory=list)
    character_reference_image_paths: dict[str, list[str]] = Field(default_factory=dict)
    style_notes: str | None = None
    provider_name: str = "hunyuan_character"
    assign_references: bool = True


class HeroCastGenerateRequest(HeroCastPlanRequest):
    pass


class GenerateCharacterSetRequest(ModelBase):
    count: int = Field(default=4, ge=2, le=6)
    style_note: str | None = None


class CreateProjectSourceRequest(ModelBase):
    title: str
    rights_confirmed: bool = False
    asset_id: str | None = None
    youtube_url: str | None = None


class UpdateProjectAssetRequest(ModelBase):
    label: str = Field(min_length=1, max_length=160)


class UpdateProjectSourceRequest(ModelBase):
    title: str = Field(min_length=1, max_length=200)
    youtube_url: str | None = None


class AnalyzeClipJobRequest(ModelBase):
    source_id: str
    preferred_clip_count: int = Field(default=5, ge=1, le=24)
    analysis_mode: str = Field(default="viral_intelligence", pattern="^(viral_intelligence|consecutive_parts|hook_first|speaker_turns|story_beats)$")
    framing_mode: str = Field(default="auto", pattern="^(auto|center_crop|face_focus|speaker_focus)$")
    subtitle_preset: str = Field(default="clean", pattern="^(clean|hook|karaoke)$")
    min_clip_seconds: float = Field(default=10.0, ge=4.0, le=60.0)
    max_clip_seconds: float = Field(default=24.0, ge=6.0, le=90.0)


class ApproveClipJobRequest(ModelBase):
    candidate_ids: list[str] = Field(default_factory=list)


class UpdateOpenAIConnectionRequest(ModelBase):
    api_key: str = Field(min_length=20)


class UpdateGeminiConnectionRequest(ModelBase):
    client_secret_path: str | None = None
    client_secret_json: str | None = None
