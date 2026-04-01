from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field, computed_field

from app.models.common import (
    JobStatus,
    ModelBase,
    PublishState,
    ProviderTaskState,
    RenderPhase,
    RenderState,
    TimestampedModel,
    VisualMode,
    VisualPipelineType,
    generate_id,
)


class ProviderTask(ModelBase):
    task_id: str = Field(default_factory=lambda: generate_id("task"))
    provider_name: str
    task_kind: str
    model_name: str | None = None
    external_id: str | None = None
    state: ProviderTaskState = ProviderTaskState.QUEUED
    input_reference: str | None = None
    output_references: list[str] = Field(default_factory=list)
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RenderJob(TimestampedModel):
    render_job_id: str = Field(default_factory=lambda: generate_id("render"))
    project_id: str
    episode_id: str
    provider_name: str
    pipeline_type: VisualPipelineType
    visual_mode: VisualMode
    status: JobStatus = JobStatus.PENDING
    state: RenderState = RenderState.QUEUED
    phase: RenderPhase = RenderPhase.RESOLVE_IDENTITY
    render_strategy: str = "whole_scene"
    input_assets: list[str] = Field(default_factory=list)
    output_video_path: str | None = None
    decision_log: list[str] = Field(default_factory=list)
    asset_manifest: dict[str, Any] = Field(default_factory=dict)
    scene_plan: list[dict[str, Any]] = Field(default_factory=list)
    provider_trace: list[str] = Field(default_factory=list)
    provider_tasks: list[ProviderTask] = Field(default_factory=list)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    actual_cost_usd: float = Field(default=0.0, ge=0.0)
    degraded: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None

    @computed_field
    @property
    def show_id(self) -> str:
        return self.project_id


class PublishJob(TimestampedModel):
    publish_job_id: str = Field(default_factory=lambda: generate_id("publish"))
    project_id: str
    episode_id: str | None = None
    output_id: str | None = None
    output_kind: str | None = None
    output_title: str | None = None
    output_path: str | None = None
    render_job_id: str | None = None
    clip_job_id: str | None = None
    source_id: str | None = None
    platform: str = "tiktok"
    provider_name: str
    status: JobStatus = JobStatus.PENDING
    state: PublishState = PublishState.QUEUED
    caption: str
    hashtags: list[str]
    scheduled_at: datetime | None = None
    published_at: datetime | None = None
    last_checked_at: datetime | None = None
    attempts: int = Field(default=0, ge=0)
    external_id: str | None = None
    audit_log: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None

    @computed_field
    @property
    def show_id(self) -> str:
        return self.project_id
