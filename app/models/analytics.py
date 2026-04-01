from __future__ import annotations

from datetime import datetime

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


class PerformanceMetric(TimestampedModel):
    metric_id: str = Field(default_factory=lambda: generate_id("metric"))
    project_id: str
    episode_id: str
    platform: str = "tiktok"
    publish_time: datetime
    video_length_seconds: float = Field(gt=0)
    content_mode: ContentMode
    format_type: str
    narrator_mode: NarratorMode
    visual_mode: VisualMode
    visual_style: VisualStyle
    visual_pipeline: VisualPipelineType
    tone_mode: ToneMode
    duration_band: DurationBand
    characters_used: list[str]
    conflict_type: ConflictType
    hook_style: HookStyle
    views: int = Field(default=0, ge=0)
    likes: int = Field(default=0, ge=0)
    shares: int = Field(default=0, ge=0)
    comments: int = Field(default=0, ge=0)
    completion_rate: float | None = Field(default=None, ge=0, le=1)
    average_watch_time_seconds: float | None = Field(default=None, ge=0)
    retention_curve_available: bool = False
    source: str = "manual_ingest"
    format_wrapper_id: str | None = None
    edginess_level: str | None = None

    @computed_field
    @property
    def show_id(self) -> str:
        return self.project_id


class PerformanceInsight(TimestampedModel):
    insight_id: str = Field(default_factory=lambda: generate_id("insight"))
    project_id: str
    dimension: str
    winning_value: str
    confidence: float = Field(ge=0, le=1)
    evidence_count: int = Field(ge=0)
    summary: str
    recommended_prompt_bias: str
    supporting_metrics: dict[str, float] = Field(default_factory=dict)

    @computed_field
    @property
    def show_id(self) -> str:
        return self.project_id
