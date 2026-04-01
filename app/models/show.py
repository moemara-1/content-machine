from __future__ import annotations

from typing import Any

from pydantic import Field

from app.models.common import (
    ConflictType,
    HumorFormat,
    ModelBase,
    NarratorMode,
    TimestampedModel,
    ToneMode,
    VisualStyle,
    generate_id,
)


class CharacterRelationship(ModelBase):
    relationship_id: str = Field(default_factory=lambda: generate_id("rel"))
    target_character_id: str
    public_dynamic: str
    private_dynamic: str
    tension_level: int = Field(default=5, ge=1, le=10)
    trust_level: int = Field(default=5, ge=1, le=10)
    recurring_trigger: str
    comic_angle: str


class Character(ModelBase):
    character_id: str = Field(default_factory=lambda: generate_id("char"))
    name: str
    inspiration_source: str
    social_role: str
    archetype: str
    flaws: list[str]
    strengths: list[str]
    insecurities: list[str]
    speech_style: str
    voice_style: str
    visual_design_rules: list[str]
    recurring_conflict_triggers: list[str]
    relationships: list[CharacterRelationship] = Field(default_factory=list)


class FormatWrapper(ModelBase):
    wrapper_id: str = Field(default_factory=lambda: generate_id("wrap"))
    name: str
    format_type: HumorFormat
    premise: str
    comedic_lens: str
    pacing_rules: list[str]
    default_settings: list[str]
    preferred_narrator_modes: list[NarratorMode]


class ShowBible(TimestampedModel):
    show_id: str = Field(default_factory=lambda: generate_id("show"))
    title: str
    universe_name: str
    world_premise: str
    target_audience: list[str]
    comedic_promise: str
    cast: list[Character]
    format_wrappers: list[FormatWrapper]
    visual_style_rules: list[str]
    humor_rules: list[str]
    tone_modes: list[ToneMode]
    allowed_conflict_types: list[ConflictType]
    recurring_settings: list[str]
    continuity_state: dict[str, Any] = Field(default_factory=dict)
    banned_imitation_patterns: list[str]
    originality_constraints: list[str]
    allowed_visual_styles: list[VisualStyle]
    notes: list[str] = Field(default_factory=list)
