from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import Field

from app.models.common import JobStatus, ModelBase, TimestampedModel, generate_id


class ProjectAssetKind(str, Enum):
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"
    TRANSCRIPT = "transcript"


class ProjectAsset(TimestampedModel):
    asset_id: str = Field(default_factory=lambda: generate_id("asset"))
    project_id: str
    kind: ProjectAssetKind
    label: str
    path: str
    original_filename: str
    media_type: str | None = None
    source_url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProjectSourceKind(str, Enum):
    UPLOADED_ASSET = "uploaded_asset"
    YOUTUBE_URL = "youtube_url"


class ProjectSource(TimestampedModel):
    source_id: str = Field(default_factory=lambda: generate_id("source"))
    project_id: str
    kind: ProjectSourceKind
    rights_confirmed: bool = False
    asset_id: str | None = None
    source_url: str | None = None
    title: str
    local_media_path: str | None = None
    transcript_path: str | None = None
    transcript_text: str | None = None
    duration_seconds: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ClipCandidate(TimestampedModel):
    candidate_id: str = Field(default_factory=lambda: generate_id("candidate"))
    source_id: str
    title: str
    start_seconds: float = Field(ge=0.0)
    end_seconds: float = Field(gt=0.0)
    score: float = Field(default=0.0, ge=0.0)
    transcript_excerpt: str | None = None
    hook_reason: str
    vertical_strategy: str = "center_crop"
    subtitle_strategy: str = "burned_subtitles"
    metadata: dict[str, Any] = Field(default_factory=dict)


class ClipJobState(str, Enum):
    QUEUED = "queued"
    ANALYZING = "analyzing"
    REVIEW_REQUIRED = "review_required"
    RENDERING = "rendering"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ClipJob(TimestampedModel):
    clip_job_id: str = Field(default_factory=lambda: generate_id("clipjob"))
    project_id: str
    source_id: str
    status: JobStatus = JobStatus.PENDING
    state: ClipJobState = ClipJobState.QUEUED
    candidates: list[ClipCandidate] = Field(default_factory=list)
    approved_candidate_ids: list[str] = Field(default_factory=list)
    output_video_paths: list[str] = Field(default_factory=list)
    analysis_notes: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None

