from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from app.models.common import (
    ContentMode,
    ContentPlatform,
    ModelBase,
    ProjectFeature,
    ProjectStatus,
    RecipeFamily,
    TimestampedModel,
    VisualPipelineType,
    generate_id,
)
from app.models.show import Character, ShowBible


class VisualPipelineProfile(ModelBase):
    pipeline_id: str = Field(default_factory=lambda: generate_id("pipeline"))
    pipeline_type: VisualPipelineType
    label: str
    description: str
    provider_profile: str
    asset_strategy: list[str]
    render_strategy: list[str]


class IdentityReference(ModelBase):
    key: str
    label: str
    reference_paths: list[str] = Field(default_factory=list)
    locked_asset_path: str | None = None
    prompt_notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class VisualIdentityPack(ModelBase):
    style_reference_paths: list[str] = Field(default_factory=list)
    character_references: list[IdentityReference] = Field(default_factory=list)
    environment_references: list[IdentityReference] = Field(default_factory=list)
    shot_seed_paths: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class VoiceCastingProfile(ModelBase):
    key: str
    character_id: str
    character_name: str
    presentation: str = "neutral"
    preview_voice_name: str = "Samantha"
    replicate_voice_name: str = "Rachel"
    speaking_style: str = "clear, emotional, social-series readable"
    pitch_direction: str = "neutral"
    notes: list[str] = Field(default_factory=list)


class CanonCharacter(ModelBase):
    character_id: str
    character_name: str
    silhouette_notes: list[str] = Field(default_factory=list)
    styling_notes: list[str] = Field(default_factory=list)
    identity_reference_key: str | None = None
    voice_key: str | None = None


class CanonEnvironment(ModelBase):
    key: str
    label: str
    anchor_notes: list[str] = Field(default_factory=list)
    identity_reference_key: str | None = None


class ProjectCanonPack(ModelBase):
    style_rules: list[str] = Field(default_factory=list)
    negative_rules: list[str] = Field(default_factory=list)
    characters: list[CanonCharacter] = Field(default_factory=list)
    environments: list[CanonEnvironment] = Field(default_factory=list)
    voice_casting: list[VoiceCastingProfile] = Field(default_factory=list)
    coverage_rules: list[str] = Field(default_factory=list)
    version: str = "v1"


class ProjectProviderPreferences(ModelBase):
    image_provider_name: str = "replicate_image"
    video_provider_name: str = "replicate_video"
    voice_provider_name: str = "replicate_voice"
    image_model_name: str | None = None
    video_model_name: str | None = None
    voice_model_name: str | None = None
    monthly_budget_usd: float = Field(default=300.0, ge=0.0)
    manual_approval_clip_count: int = Field(default=20, ge=0)
    auto_publish_enabled: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProjectRecipeProfile(ModelBase):
    master_brief: str = ""
    attachment_asset_ids: list[str] = Field(default_factory=list)
    reference_urls: list[str] = Field(default_factory=list)
    tone_rules: list[str] = Field(default_factory=list)
    platform_goals: list[str] = Field(default_factory=list)
    model_defaults: dict[str, Any] = Field(default_factory=dict)
    publish_defaults: dict[str, Any] = Field(default_factory=dict)
    last_refined_at: str | None = None
    notes: list[str] = Field(default_factory=list)


class FictionalSeriesConfig(ModelBase):
    content_mode: Literal[ContentMode.FICTIONAL_SERIES] = ContentMode.FICTIONAL_SERIES
    series_title: str
    show_bible: ShowBible
    narrative_style: str
    continuity_enabled: bool = True


class CommentaryConfig(ModelBase):
    content_mode: Literal[ContentMode.FACELESS_COMMENTARY] = ContentMode.FACELESS_COMMENTARY
    topic_domain: str
    narrator_persona: str
    commentary_angle: str
    source_rules: list[str]
    forbidden_claims: list[str] = Field(default_factory=list)


class ExplainerConfig(ModelBase):
    content_mode: Literal[ContentMode.EXPLAINER_STORYTELLING] = ContentMode.EXPLAINER_STORYTELLING
    topic_domain: str
    teaching_style: str
    target_outcome: str
    source_rules: list[str]
    recurring_segments: list[str] = Field(default_factory=list)


class MemeSketchConfig(ModelBase):
    content_mode: Literal[ContentMode.MEME_SKETCH] = ContentMode.MEME_SKETCH
    meme_topic_space: list[str]
    recurring_formats: list[str]
    pacing_style: str


class HostPersonaConfig(ModelBase):
    content_mode: Literal[ContentMode.HOST_PERSONA_UGC] = ContentMode.HOST_PERSONA_UGC
    host_name: str
    persona_summary: str
    voice_tone: str
    recurring_segments: list[str] = Field(default_factory=list)


class CustomShortsConfig(ModelBase):
    content_mode: Literal[ContentMode.CUSTOM_SHORTS] = ContentMode.CUSTOM_SHORTS
    creative_direction: str
    format_preferences: list[str] = Field(default_factory=list)
    narration_style: str = "adapt to the brief"
    source_rules: list[str] = Field(default_factory=list)


class AutoAIShortsConfig(ModelBase):
    content_mode: Literal[ContentMode.AUTO_AI_SHORTS] = ContentMode.AUTO_AI_SHORTS
    trend_focus: str
    research_sources: list[str] = Field(default_factory=lambda: ["reddit", "google_news", "hacker_news"])
    posting_goal: str = "Ship trend-aware short-form clips that are ready for review and publishing."
    topic_guardrails: list[str] = Field(default_factory=list)


class ClipRemixConfig(ModelBase):
    content_mode: Literal[ContentMode.CLIP_REMIX_REACTION] = ContentMode.CLIP_REMIX_REACTION
    source_policy: list[str]
    reaction_style: str
    transformation_rules: list[str]


ProjectConfig = Annotated[
    FictionalSeriesConfig
    | CommentaryConfig
    | ExplainerConfig
    | MemeSketchConfig
    | HostPersonaConfig
    | CustomShortsConfig
    | AutoAIShortsConfig
    | ClipRemixConfig,
    Field(discriminator="content_mode"),
]


class ContentProject(TimestampedModel):
    project_id: str = Field(default_factory=lambda: generate_id("project"))
    name: str
    project_feature: ProjectFeature = ProjectFeature.GENERATIVE_STUDIO
    recipe_family: RecipeFamily = RecipeFamily.SERIES_3D
    content_mode: ContentMode
    audience: list[str]
    brand_rules: list[str]
    platform_targets: list[ContentPlatform]
    default_visual_pipeline: VisualPipelineProfile
    default_experiment_profile: str | None = None
    status: ProjectStatus = ProjectStatus.ACTIVE
    config: ProjectConfig
    visual_identity_pack: VisualIdentityPack = Field(default_factory=VisualIdentityPack)
    canon_pack: ProjectCanonPack = Field(default_factory=ProjectCanonPack)
    provider_preferences: ProjectProviderPreferences = Field(default_factory=ProjectProviderPreferences)
    recipe_profile: ProjectRecipeProfile = Field(default_factory=ProjectRecipeProfile)
    notes: list[str] = Field(default_factory=list)

    @property
    def show_bible(self) -> ShowBible | None:
        if isinstance(self.config, FictionalSeriesConfig):
            return self.config.show_bible
        return None

    @property
    def generated_cast(self) -> list[Character]:
        raw_cast = self.recipe_profile.model_defaults.get("generated_cast")
        if not isinstance(raw_cast, list):
            return []
        cast: list[Character] = []
        for item in raw_cast:
            try:
                cast.append(Character.model_validate(item))
            except Exception:
                continue
        return cast

    @property
    def active_characters(self) -> list[Character]:
        if self.show_bible and self.show_bible.cast:
            return self.show_bible.cast
        return self.generated_cast
