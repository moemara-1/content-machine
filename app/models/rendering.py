from __future__ import annotations

from enum import Enum

from pydantic import Field

from app.models.common import ModelBase, generate_id


class ShotUnitType(str, Enum):
    SPEAKER_LINE = "speaker_line"
    REACTION = "reaction"
    NARRATOR_BRIDGE = "narrator_bridge"


class ShotUnit(ModelBase):
    unit_id: str = Field(default_factory=lambda: generate_id("unit"))
    order: int = Field(ge=1)
    unit_type: ShotUnitType
    shot_role: str = "speaker_single"
    shot_id: str | None = None
    beat_id: str | None = None
    speaker_id: str | None = None
    speaker_name: str | None = None
    active_speaker_id: str | None = None
    active_speaker_name: str | None = None
    on_screen_character_ids: list[str] = Field(default_factory=list)
    on_screen_character_names: list[str] = Field(default_factory=list)
    focus_character_id: str | None = None
    text: str | None = None
    delivery_note: str | None = None
    target_shot_type: str
    camera_hint: str
    camera_movement: str = "locked subtle push-in"
    dialogue_strategy: str = "speaker single"
    body_language: str = "restrained emotional readability"
    setting: str
    environment_anchor_key: str | None = None
    estimated_duration_seconds: float = Field(gt=0)
    active_refs: list[str] = Field(default_factory=list)
    voice_profile_key: str | None = None
    source_line_id: str | None = None
    source_kind: str = "dialogue"
    allow_motion_generation: bool = True
    attempt_lipsync: bool = False
    metadata: dict[str, object] = Field(default_factory=dict)


class TimedShotUnit(ModelBase):
    unit_id: str
    order: int = Field(ge=1)
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(gt=0)
    duration_seconds: float = Field(gt=0)
    subtitle_text: str | None = None
    speaker_name: str | None = None
    shot_id: str | None = None
    unit_type: ShotUnitType
