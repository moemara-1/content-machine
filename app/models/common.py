from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


class ModelBase(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True, use_enum_values=False)


class TimestampedModel(ModelBase):
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class HumorFormat(str, Enum):
    FRIEND_GROUP_SITCOM = "friend_group_sitcom"
    WORKPLACE_SITCOM = "workplace_sitcom"
    REALITY_DRAMA = "reality_drama"
    MOCKUMENTARY = "mockumentary"
    MEME_SKETCH = "meme_sketch"


class NarratorMode(str, Enum):
    NARRATOR_LED = "narrator_led"
    DIALOGUE_ONLY = "dialogue_only"


class ToneMode(str, Enum):
    FAMILY_SAFE = "family_safe"
    MILDLY_SPICY = "mildly_spicy"
    CHAOTIC = "chaotic"


class VisualMode(str, Enum):
    CHEAP = "cheap"
    BALANCED = "balanced"
    PREMIUM = "premium"


class VisualStyle(str, Enum):
    SURREAL_MEME = "surreal_meme"
    GLOSSY_STYLIZED = "glossy_stylized"
    TOY_PLASTIC = "toy_plastic"
    CINEMATIC_SEMI_REAL = "cinematic_semi_real"


class ContentMode(str, Enum):
    FICTIONAL_SERIES = "fictional_series"
    FACELESS_COMMENTARY = "faceless_commentary"
    EXPLAINER_STORYTELLING = "explainer_storytelling"
    MEME_SKETCH = "meme_sketch"
    HOST_PERSONA_UGC = "host_persona_ugc"
    CUSTOM_SHORTS = "custom_shorts"
    AUTO_AI_SHORTS = "auto_ai_shorts"
    CLIP_REMIX_REACTION = "clip_remix_reaction"


class RecipeFamily(str, Enum):
    SERIES_3D = "series_3d"
    CLIP_REMIX = "clip_remix"
    MEME_VIDEO = "meme_video"
    CUSTOM_MODE = "custom_mode"
    AUTO_AI_MODE = "auto_ai_mode"


class ProjectFeature(str, Enum):
    GENERATIVE_STUDIO = "generative_studio"
    CLIP_REMIX_STUDIO = "clip_remix_studio"


class VisualPipelineType(str, Enum):
    CHARACTER_FAKE_3D = "character_fake_3d"
    FACELESS_MOTION_GRAPHICS = "faceless_motion_graphics"
    MEME_COMPOSITOR = "meme_compositor"
    AVATAR_TALKING_HEAD = "avatar_talking_head"


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    ARCHIVED = "archived"


class ContentPlatform(str, Enum):
    TIKTOK = "tiktok"
    INSTAGRAM_REELS = "instagram_reels"
    YOUTUBE_SHORTS = "youtube_shorts"


class ConflictType(str, Enum):
    STATUS_CLASH = "status_clash"
    HUMILIATION = "humiliation"
    MISUNDERSTANDING = "misunderstanding"
    BETRAYAL = "betrayal"
    SABOTAGE = "sabotage"
    ROMANTIC_FALLOUT = "romantic_fallout"
    ALLIANCE_SHIFT = "alliance_shift"
    INSECURITY_SPIRAL = "insecurity_spiral"


class DurationBand(str, Enum):
    ULTRA_SHORT = "ultra_short"
    SHORT_STORY = "short_story"
    HIGH_DRAMA = "high_drama"


class HookStyle(str, Enum):
    COLD_OPEN_SHOCK = "cold_open_shock"
    CONFESSIONAL_BOMB = "confessional_bomb"
    STATUS_FLIP = "status_flip"
    ABSURD_REVEAL = "absurd_reveal"
    ESCALATING_ARGUMENT = "escalating_argument"


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


class RenderState(str, Enum):
    QUEUED = "queued"
    RENDERING = "rendering"
    REVIEW_REQUIRED = "review_required"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class RenderPhase(str, Enum):
    RESOLVE_IDENTITY = "resolve_identity"
    BUILD_SHOT_TIMELINE = "build_shot_timeline"
    BUILD_PROMPT_PACKET = "build_prompt_packet"
    AWAIT_PLAN_APPROVAL = "await_plan_approval"
    GENERATE_PREVIEW_AUDIO = "generate_preview_audio"
    GENERATE_PREVIEW_STILLS = "generate_preview_stills"
    ASSEMBLE_PAPER_CUT = "assemble_paper_cut"
    AWAIT_PREVIEW_APPROVAL = "await_preview_approval"
    GENERATE_MOTION_SHOTS = "generate_motion_shots"
    ASSEMBLE_FINAL = "assemble_final"
    COMPLETE = "complete"


class ProviderTaskState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class PublishState(str, Enum):
    QUEUED = "queued"
    DRAFTING = "drafting"
    SCHEDULED = "scheduled"
    POSTED = "posted"
    FAILED = "failed"
    REVIEW_REQUIRED = "review_required"
