from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import Field, HttpUrl

from app.models.common import ModelBase, generate_id


class ProviderKind(str, Enum):
    SCRIPT_LLM = "script_llm"
    SCORING_LLM = "scoring_llm"
    IMAGE_GENERATION = "image_generation"
    ANIMATION = "animation"
    TTS = "tts"
    LIPSYNC = "lipsync"
    SUBTITLES = "subtitles"
    MUSIC_SFX = "music_sfx"
    PUBLISHING = "publishing"


class ProviderConfig(ModelBase):
    provider_config_id: str = Field(default_factory=lambda: generate_id("provider"))
    kind: ProviderKind
    provider_name: str
    model_name: str | None = None
    enabled: bool = True
    base_url: HttpUrl | None = None
    timeout_seconds: int = Field(default=60, ge=1)
    cost_tier: str = "cheap"
    metadata: dict[str, Any] = Field(default_factory=dict)
