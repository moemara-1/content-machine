from __future__ import annotations

from typing import Any

from pydantic import Field, computed_field

from app.models.common import (
    ContentMode,
    ConflictType,
    DurationBand,
    HookStyle,
    ModelBase,
    NarratorMode,
    TimestampedModel,
    ToneMode,
    VisualMode,
    VisualPipelineType,
    VisualStyle,
    generate_id,
)


class DialogueLine(ModelBase):
    line_id: str = Field(default_factory=lambda: generate_id("line"))
    beat_id: str | None = None
    character_id: str
    speaker_name: str
    text: str
    delivery_note: str
    emotion: str


class EpisodeBeat(ModelBase):
    beat_id: str = Field(default_factory=lambda: generate_id("beat"))
    order: int = Field(ge=1)
    purpose: str
    conflict_type: ConflictType
    summary: str
    emotional_turn: str
    duration_seconds_target: float = Field(gt=0)


class ShotPlan(ModelBase):
    shot_id: str = Field(default_factory=lambda: generate_id("shot"))
    beat_id: str | None = None
    order: int = Field(ge=1)
    setting: str
    camera: str
    visual_style: VisualStyle
    animation_notes: list[str]
    subtitle_text: str | None = None
    estimated_duration_seconds: float = Field(gt=0)


class EpisodeIdea(ModelBase):
    idea_id: str = Field(default_factory=lambda: generate_id("idea"))
    project_id: str
    content_mode: ContentMode
    title: str
    premise: str
    hook: str
    format_wrapper_id: str | None = None
    format_type: str
    character_ids: list[str]
    conflict_type: ConflictType
    narrator_mode: NarratorMode
    tone_mode: ToneMode
    duration_band: DurationBand
    hook_style: HookStyle
    visual_pipeline: VisualPipelineType
    cliffhanger_intensity: int = Field(default=5, ge=1, le=10)
    originality_notes: list[str]
    experiment_tags: list[str] = Field(default_factory=list)
    analytics_tags: list[str] = Field(default_factory=list)
    score_breakdown: dict[str, float] = Field(default_factory=dict)

    @computed_field
    @property
    def show_id(self) -> str:
        return self.project_id


class EpisodeVariant(ModelBase):
    variant_id: str = Field(default_factory=lambda: generate_id("variant"))
    project_id: str
    content_mode: ContentMode
    episode_idea_id: str
    title: str
    format_type: str
    narrator_mode: NarratorMode
    tone_mode: ToneMode
    duration_band: DurationBand
    visual_mode: VisualMode
    visual_style: VisualStyle
    visual_pipeline: VisualPipelineType
    hook_style: HookStyle
    transformations: dict[str, Any] = Field(default_factory=dict)
    experiment_tags: list[str] = Field(default_factory=list)
    analytics_tags: list[str] = Field(default_factory=list)
    score_breakdown: dict[str, float] = Field(default_factory=dict)


class Episode(TimestampedModel):
    episode_id: str = Field(default_factory=lambda: generate_id("ep"))
    project_id: str
    content_mode: ContentMode
    source_idea_id: str
    source_variant_id: str | None = None
    title: str
    premise: str
    hook: str
    format_wrapper_id: str | None = None
    format_type: str
    narrator_mode: NarratorMode
    tone_mode: ToneMode
    duration_band: DurationBand
    visual_mode: VisualMode
    visual_style: VisualStyle
    visual_pipeline: VisualPipelineType
    hook_style: HookStyle
    cliffhanger_intensity: int = Field(default=5, ge=1, le=10)
    script: str
    dialogue: list[DialogueLine]
    optional_narrator_track: list[str] = Field(default_factory=list)
    beats: list[EpisodeBeat]
    shot_plan: list[ShotPlan]
    animation_notes: list[str]
    subtitle_lines: list[str]
    cta: str
    hashtags: list[str]
    experiment_tags: list[str] = Field(default_factory=list)
    analytics_tags: list[str] = Field(default_factory=list)
    character_ids: list[str]
    conflict_type: ConflictType
    metadata: dict[str, Any] = Field(default_factory=dict)

    @computed_field
    @property
    def show_id(self) -> str:
        return self.project_id
