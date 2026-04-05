from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Iterable, Sequence

from app.models.common import ContentMode, VisualMode, VisualPipelineType, VisualStyle
from app.models.episode import DialogueLine, Episode, ShotPlan


STOPWORDS = {
    "a",
    "about",
    "after",
    "all",
    "and",
    "are",
    "as",
    "at",
    "be",
    "because",
    "but",
    "by",
    "can",
    "do",
    "does",
    "for",
    "from",
    "had",
    "has",
    "have",
    "he",
    "her",
    "hers",
    "him",
    "his",
    "how",
    "i",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "just",
    "me",
    "my",
    "no",
    "not",
    "of",
    "on",
    "or",
    "our",
    "out",
    "she",
    "so",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "they",
    "this",
    "those",
    "to",
    "too",
    "up",
    "was",
    "we",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
    "you",
    "your",
}

META_STOPWORDS = {
    "beat",
    "beats",
    "character",
    "characters",
    "closeup",
    "everyone",
    "narrator",
    "reply",
    "reusable",
    "scene",
    "stage",
    "shot",
}


@dataclass(frozen=True)
class LayoutBox:
    x: int
    y: int
    width: int
    height: int
    padding: int
    corner_radius: int
    background_opacity: float

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class ColorPalette:
    gradient_start: str
    gradient_end: str
    surface: str
    accent: str
    accent_soft: str
    text: str
    muted: str
    highlight: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class TextPanelSpec:
    area: LayoutBox
    text: str
    emphasis_words: tuple[str, ...]
    style_hint: str
    max_lines: int
    weight: str
    alignment: str = "left"

    def to_dict(self) -> dict[str, object]:
        return {
            "area": self.area.to_dict(),
            "text": self.text,
            "emphasis_words": list(self.emphasis_words),
            "style_hint": self.style_hint,
            "max_lines": self.max_lines,
            "weight": self.weight,
            "alignment": self.alignment,
        }


@dataclass(frozen=True)
class CharacterChipSpec:
    character_id: str
    label: str
    accent_hex: str
    role_hint: str
    is_narrator: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class CallToActionBadgeSpec:
    text: str
    accent_hex: str
    text_hex: str
    urgency: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class MotionTreatmentSpec:
    camera_move: str
    overlay_motion: str
    accent_motion: str
    intensity: int
    notes: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        return {
            "camera_move": self.camera_move,
            "overlay_motion": self.overlay_motion,
            "accent_motion": self.accent_motion,
            "intensity": self.intensity,
            "notes": list(self.notes),
        }


@dataclass(frozen=True)
class DialogueContext:
    dialogue_lines: tuple[DialogueLine, ...] = field(default_factory=tuple)
    narrator_lines: tuple[str, ...] = field(default_factory=tuple)
    subtitle_lines: tuple[str, ...] = field(default_factory=tuple)
    cta: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "dialogue_lines": [line.model_dump(mode="json") for line in self.dialogue_lines],
            "narrator_lines": list(self.narrator_lines),
            "subtitle_lines": list(self.subtitle_lines),
            "cta": self.cta,
        }


@dataclass(frozen=True)
class MotionGraphicsSceneSpec:
    episode_id: str
    shot_id: str
    shot_order: int
    scene_role: str
    content_mode: ContentMode
    visual_mode: VisualMode
    visual_style: VisualStyle
    visual_pipeline: VisualPipelineType
    canvas_width: int
    canvas_height: int
    palette: ColorPalette
    headline_area: TextPanelSpec
    body_area: TextPanelSpec
    footer_area: TextPanelSpec
    speaker_chips: tuple[CharacterChipSpec, ...]
    emphasis_words: tuple[str, ...]
    cta_badge: CallToActionBadgeSpec | None
    motion_treatment: MotionTreatmentSpec
    subtitle_preview: tuple[str, ...]
    supporting_notes: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "episode_id": self.episode_id,
            "shot_id": self.shot_id,
            "shot_order": self.shot_order,
            "scene_role": self.scene_role,
            "content_mode": self.content_mode.value,
            "visual_mode": self.visual_mode.value,
            "visual_style": self.visual_style.value,
            "visual_pipeline": self.visual_pipeline.value,
            "canvas_width": self.canvas_width,
            "canvas_height": self.canvas_height,
            "palette": self.palette.to_dict(),
            "headline_area": self.headline_area.to_dict(),
            "body_area": self.body_area.to_dict(),
            "footer_area": self.footer_area.to_dict(),
            "speaker_chips": [chip.to_dict() for chip in self.speaker_chips],
            "emphasis_words": list(self.emphasis_words),
            "cta_badge": self.cta_badge.to_dict() if self.cta_badge else None,
            "motion_treatment": self.motion_treatment.to_dict(),
            "subtitle_preview": list(self.subtitle_preview),
            "supporting_notes": list(self.supporting_notes),
        }


def build_dialogue_context(
    dialogue_lines: Sequence[DialogueLine] | None = None,
    narrator_lines: Sequence[str] | None = None,
    subtitle_lines: Sequence[str] | None = None,
    cta: str | None = None,
) -> DialogueContext:
    return DialogueContext(
        dialogue_lines=tuple(dialogue_lines or ()),
        narrator_lines=tuple(sanitize_text(line) for line in narrator_lines or () if sanitize_text(line)),
        subtitle_lines=tuple(sanitize_text(line) for line in subtitle_lines or () if sanitize_text(line)),
        cta=sanitize_text(cta) or None,
    )


def build_motion_graphics_scene_spec(
    episode: Episode,
    shot: ShotPlan,
    dialogue_context: DialogueContext | Sequence[DialogueLine] | None = None,
) -> MotionGraphicsSceneSpec:
    context = _coerce_dialogue_context(episode, dialogue_context)
    relevant_lines = _select_relevant_dialogue_lines(shot, context.dialogue_lines)
    speaker_chips = _build_speaker_chips(episode, relevant_lines, context)

    headline_text = _build_headline_text(episode, shot, relevant_lines, context)
    body_text = _build_body_text(shot, relevant_lines, context)
    footer_text = _build_footer_text(episode, shot, context)

    headline_area = TextPanelSpec(
        area=_headline_box(episode, shot),
        text=headline_text,
        emphasis_words=extract_emphasis_words(headline_text, shot.setting, shot.subtitle_text or ""),
        style_hint=_headline_style_hint(episode),
        max_lines=2 if shot.order == 1 else 1,
        weight="bold",
    )
    body_area = TextPanelSpec(
        area=_body_box(episode, shot),
        text=body_text,
        emphasis_words=extract_emphasis_words(body_text, shot.subtitle_text or "", *context.narrator_lines),
        style_hint=_body_style_hint(episode),
        max_lines=4 if episode.visual_mode == VisualMode.PREMIUM else 3,
        weight="regular",
    )
    footer_area = TextPanelSpec(
        area=_footer_box(episode, shot),
        text=footer_text,
        emphasis_words=extract_emphasis_words(footer_text, shot.camera, shot.setting),
        style_hint="meta-strip",
        max_lines=2,
        weight="medium",
    )

    cta_badge = None
    if _should_show_cta(episode, shot, context):
        cta_text = context.cta or episode.cta
        cta_badge = CallToActionBadgeSpec(
            text=cta_text,
            accent_hex=_cta_accent_for_episode(episode),
            text_hex="#0f172a",
            urgency="high" if episode.cliffhanger_intensity >= 7 else "medium",
        )

    motion_treatment = _motion_treatment_for_shot(episode, shot, context)
    subtitle_preview = tuple(context.subtitle_lines[:3]) if context.subtitle_lines else tuple(
        line.text for line in relevant_lines[:3]
    )

    return MotionGraphicsSceneSpec(
        episode_id=episode.episode_id,
        shot_id=shot.shot_id,
        shot_order=shot.order,
        scene_role=_scene_role_for_shot(episode, shot),
        content_mode=episode.content_mode,
        visual_mode=episode.visual_mode,
        visual_style=episode.visual_style,
        visual_pipeline=episode.visual_pipeline,
        canvas_width=720,
        canvas_height=1280,
        palette=choose_palette(episode),
        headline_area=headline_area,
        body_area=body_area,
        footer_area=footer_area,
        speaker_chips=speaker_chips,
        emphasis_words=extract_emphasis_words(
            body_text,
            episode.hook,
            episode.title,
            shot.setting,
            footer_text,
        ),
        cta_badge=cta_badge,
        motion_treatment=motion_treatment,
        subtitle_preview=subtitle_preview,
        supporting_notes=tuple(_supporting_notes(episode, shot, context, relevant_lines)),
    )


def choose_palette(episode: Episode) -> ColorPalette:
    palette = _palette_for_mode(episode.content_mode)
    palette = _palette_for_style(palette, episode.visual_style)
    if episode.visual_mode == VisualMode.CHEAP:
        return ColorPalette(
            gradient_start=palette.gradient_start,
            gradient_end=palette.gradient_end,
            surface=palette.surface,
            accent=palette.accent,
            accent_soft=palette.accent_soft,
            text=palette.text,
            muted=palette.muted,
            highlight=palette.highlight,
        )
    if episode.visual_mode == VisualMode.PREMIUM:
        return ColorPalette(
            gradient_start=palette.gradient_start,
            gradient_end=palette.gradient_end,
            surface=palette.surface,
            accent=palette.accent,
            accent_soft=palette.accent_soft,
            text=palette.text,
            muted=palette.muted,
            highlight=palette.highlight,
        )
    return palette


def extract_emphasis_words(*texts: str, limit: int = 4) -> tuple[str, ...]:
    scored: dict[str, float] = {}
    order: dict[str, int] = {}

    for index, raw_text in enumerate(texts):
        for token in re.findall(r"[A-Za-z][A-Za-z']+", raw_text or ""):
            normalized = token.lower()
            if normalized in STOPWORDS or normalized in META_STOPWORDS or len(normalized) < 4:
                continue
            if normalized not in order:
                order[normalized] = index
            score = float(len(normalized))
            if token[0].isupper():
                score += 0.75
            if token.isupper():
                score += 0.5
            scored[normalized] = scored.get(normalized, 0.0) + score

    ranked = sorted(scored, key=lambda word: (-scored[word], order[word], word))
    return tuple(ranked[:limit])


def sanitize_text(text: str | None) -> str:
    if not text:
        return ""
    normalized = text.replace("\x00", " ")
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def _coerce_dialogue_context(
    episode: Episode,
    dialogue_context: DialogueContext | Sequence[DialogueLine] | None,
) -> DialogueContext:
    if isinstance(dialogue_context, DialogueContext):
        return dialogue_context
    if dialogue_context is None:
        return build_dialogue_context(
            dialogue_lines=episode.dialogue,
            narrator_lines=episode.optional_narrator_track,
            subtitle_lines=episode.subtitle_lines,
            cta=episode.cta,
        )
    return build_dialogue_context(
        dialogue_lines=dialogue_context,
        narrator_lines=episode.optional_narrator_track,
        subtitle_lines=episode.subtitle_lines,
        cta=episode.cta,
    )


def _select_relevant_dialogue_lines(shot: ShotPlan, dialogue_lines: Sequence[DialogueLine]) -> tuple[DialogueLine, ...]:
    matching = [line for line in dialogue_lines if line.beat_id and line.beat_id == shot.beat_id]
    if matching:
        return tuple(matching)
    if dialogue_lines:
        return tuple(dialogue_lines[:3])
    return tuple()


def _build_speaker_chips(
    episode: Episode,
    dialogue_lines: Sequence[DialogueLine],
    context: DialogueContext,
) -> tuple[CharacterChipSpec, ...]:
    chips: list[CharacterChipSpec] = []
    seen: set[str] = set()
    accent_cycle = _speaker_accent_cycle(episode)
    display_names = {
        str(key): str(value)
        for key, value in (episode.metadata.get("character_display_names", {}) or {}).items()
        if key and value
    }

    for line in dialogue_lines:
        if line.character_id in seen:
            continue
        seen.add(line.character_id)
        chips.append(
            CharacterChipSpec(
                character_id=line.character_id,
                label=line.speaker_name,
                accent_hex=next(accent_cycle),
                role_hint=_chip_role_hint(line.speaker_name, episode),
            )
        )

    if episode.content_mode == ContentMode.FICTIONAL_SERIES:
        for character_id in episode.character_ids:
            if len(chips) >= 3:
                break
            if character_id in seen:
                continue
            seen.add(character_id)
            chips.append(
                CharacterChipSpec(
                    character_id=character_id,
                    label=display_names.get(character_id, character_id.replace("_", " ").title()),
                    accent_hex=next(accent_cycle),
                    role_hint="cast member",
                )
            )

    if context.narrator_lines:
        chips.append(
            CharacterChipSpec(
                character_id="narrator",
                label="Narrator",
                accent_hex=_palette_for_mode(episode.content_mode).accent_soft,
                role_hint="guiding voice",
                is_narrator=True,
            )
        )

    if not chips and episode.character_ids:
        for character_id in episode.character_ids[:2]:
            if character_id in seen:
                continue
            chips.append(
                CharacterChipSpec(
                    character_id=character_id,
                    label=display_names.get(character_id, character_id.replace("_", " ").title()),
                    accent_hex=next(accent_cycle),
                    role_hint=_fallback_role_hint(episode),
                )
            )

    return tuple(chips[:3])


def _build_headline_text(
    episode: Episode,
    shot: ShotPlan,
    dialogue_lines: Sequence[DialogueLine],
    context: DialogueContext,
) -> str:
    if shot.order == 1:
        if episode.content_mode == ContentMode.FICTIONAL_SERIES:
            return episode.title
        return episode.hook or episode.title

    if shot.subtitle_text:
        return _trim_text(shot.subtitle_text, 96)

    if dialogue_lines:
        first_line = dialogue_lines[0]
        return _trim_text(f"{first_line.speaker_name}: {first_line.text}", 96)

    return _trim_text(f"Beat {shot.order}", 96)


def _build_body_text(
    shot: ShotPlan,
    dialogue_lines: Sequence[DialogueLine],
    context: DialogueContext,
) -> str:
    lines: list[str] = []
    if dialogue_lines:
        for line in dialogue_lines[:3]:
            lines.append(f"{line.speaker_name}: {sanitize_text(line.text)}")
    elif context.subtitle_lines:
        lines.extend(context.subtitle_lines[:2])
    elif shot.subtitle_text:
        lines.append(sanitize_text(shot.subtitle_text))
    else:
        lines.append(sanitize_text(shot.setting))

    if context.narrator_lines:
        lines.append(f"Narrator: {context.narrator_lines[0]}")

    return "\n\n".join(part for part in lines if part)


def _build_footer_text(episode: Episode, shot: ShotPlan, context: DialogueContext) -> str:
    footer_bits = [shot.setting, shot.camera]
    footer = " | ".join(bit for bit in footer_bits if bit)
    if shot.order == len(episode.shot_plan) and context.cta:
        footer = f"{footer}\nCTA: {context.cta}" if footer else f"CTA: {context.cta}"
    return footer


def _should_show_cta(episode: Episode, shot: ShotPlan, context: DialogueContext) -> bool:
    return shot.order == len(episode.shot_plan) and bool(context.cta or episode.cta)


def _scene_role_for_shot(episode: Episode, shot: ShotPlan) -> str:
    if shot.order == 1:
        return "hook"
    if shot.order == len(episode.shot_plan):
        return "climax"
    if episode.content_mode == ContentMode.FICTIONAL_SERIES:
        return "argument"
    return "development"


def _headline_box(episode: Episode, shot: ShotPlan) -> LayoutBox:
    top_margin = 72
    height = 220 if shot.order == 1 else 180
    if episode.visual_mode == VisualMode.PREMIUM:
        height += 20
    return LayoutBox(x=48, y=top_margin, width=624, height=height, padding=24, corner_radius=28, background_opacity=0.12)


def _body_box(episode: Episode, shot: ShotPlan) -> LayoutBox:
    y = 320 if shot.order == 1 else 304
    height = 560 if episode.visual_mode != VisualMode.CHEAP else 500
    return LayoutBox(x=48, y=y, width=624, height=height, padding=28, corner_radius=24, background_opacity=0.18)


def _footer_box(episode: Episode, shot: ShotPlan) -> LayoutBox:
    y = 1080 if shot.order == 1 else 1100
    if shot.order == len(episode.shot_plan):
        y -= 20
    return LayoutBox(x=48, y=y, width=624, height=120, padding=20, corner_radius=22, background_opacity=0.1)


def _headline_style_hint(episode: Episode) -> str:
    if episode.content_mode == ContentMode.FICTIONAL_SERIES:
        return "big-conflict headline"
    if episode.content_mode in {
        ContentMode.FACELESS_COMMENTARY,
        ContentMode.EXPLAINER_STORYTELLING,
        ContentMode.CUSTOM_SHORTS,
        ContentMode.AUTO_AI_SHORTS,
    }:
        return "editorial headline"
    if episode.content_mode == ContentMode.MEME_SKETCH:
        return "meme punchline headline"
    return "creator-led headline"


def _body_style_hint(episode: Episode) -> str:
    if episode.content_mode == ContentMode.FICTIONAL_SERIES:
        return "dialogue stack"
    if episode.content_mode == ContentMode.EXPLAINER_STORYTELLING:
        return "fast explainer block"
    if episode.content_mode == ContentMode.CLIP_REMIX_REACTION:
        return "reaction summary"
    return "caption-forward body"


def _palette_for_mode(content_mode: ContentMode) -> ColorPalette:
    palettes = {
        ContentMode.FICTIONAL_SERIES: ColorPalette(
            gradient_start="#0f172a",
            gradient_end="#312e81",
            surface="#111827",
            accent="#93c5fd",
            accent_soft="#60a5fa",
            text="#f8fafc",
            muted="#cbd5e1",
            highlight="#1d4ed8",
        ),
        ContentMode.FACELESS_COMMENTARY: ColorPalette(
            gradient_start="#0f172a",
            gradient_end="#1f2937",
            surface="#111827",
            accent="#f59e0b",
            accent_soft="#fbbf24",
            text="#f8fafc",
            muted="#d1d5db",
            highlight="#92400e",
        ),
        ContentMode.EXPLAINER_STORYTELLING: ColorPalette(
            gradient_start="#06283d",
            gradient_end="#065f46",
            surface="#0f172a",
            accent="#34d399",
            accent_soft="#6ee7b7",
            text="#f8fafc",
            muted="#d1fae5",
            highlight="#0f766e",
        ),
        ContentMode.MEME_SKETCH: ColorPalette(
            gradient_start="#3b0764",
            gradient_end="#be185d",
            surface="#111827",
            accent="#f472b6",
            accent_soft="#f9a8d4",
            text="#fdf2f8",
            muted="#fbcfe8",
            highlight="#db2777",
        ),
        ContentMode.HOST_PERSONA_UGC: ColorPalette(
            gradient_start="#7c2d12",
            gradient_end="#ea580c",
            surface="#1f2937",
            accent="#fdba74",
            accent_soft="#fed7aa",
            text="#fff7ed",
            muted="#ffedd5",
            highlight="#c2410c",
        ),
        ContentMode.CUSTOM_SHORTS: ColorPalette(
            gradient_start="#0f172a",
            gradient_end="#4c1d95",
            surface="#111827",
            accent="#a78bfa",
            accent_soft="#c4b5fd",
            text="#f8fafc",
            muted="#ddd6fe",
            highlight="#7c3aed",
        ),
        ContentMode.AUTO_AI_SHORTS: ColorPalette(
            gradient_start="#111827",
            gradient_end="#0f766e",
            surface="#0f172a",
            accent="#2dd4bf",
            accent_soft="#99f6e4",
            text="#ecfeff",
            muted="#ccfbf1",
            highlight="#0f766e",
        ),
        ContentMode.CLIP_REMIX_REACTION: ColorPalette(
            gradient_start="#111827",
            gradient_end="#0f766e",
            surface="#0f172a",
            accent="#22d3ee",
            accent_soft="#67e8f9",
            text="#ecfeff",
            muted="#cffafe",
            highlight="#155e75",
        ),
    }
    return palettes[content_mode]


def _palette_for_style(palette: ColorPalette, visual_style: VisualStyle) -> ColorPalette:
    if visual_style == VisualStyle.SURREAL_MEME:
        return ColorPalette(
            gradient_start=palette.gradient_start,
            gradient_end="#fb7185",
            surface=palette.surface,
            accent="#f9a8d4",
            accent_soft="#fbcfe8",
            text=palette.text,
            muted=palette.muted,
            highlight="#ec4899",
        )
    if visual_style == VisualStyle.TOY_PLASTIC:
        return ColorPalette(
            gradient_start="#1f2937",
            gradient_end="#4b5563",
            surface="#374151",
            accent="#fcd34d",
            accent_soft="#fde68a",
            text=palette.text,
            muted=palette.muted,
            highlight="#f59e0b",
        )
    if visual_style == VisualStyle.CINEMATIC_SEMI_REAL:
        return ColorPalette(
            gradient_start=palette.gradient_start,
            gradient_end="#020617",
            surface="#0b1120",
            accent=palette.accent,
            accent_soft=palette.accent_soft,
            text=palette.text,
            muted=palette.muted,
            highlight="#38bdf8",
        )
    return palette


def _motion_treatment_for_shot(
    episode: Episode,
    shot: ShotPlan,
    context: DialogueContext,
) -> MotionTreatmentSpec:
    if episode.content_mode == ContentMode.FICTIONAL_SERIES:
        if shot.order == 1:
            return MotionTreatmentSpec(
                camera_move="slow_push_in",
                overlay_motion="title_stagger",
                accent_motion="speaker-chip-pop",
                intensity=7 if episode.visual_mode != VisualMode.CHEAP else 5,
                notes=(
                    "Open with a social-status hook.",
                    "Let dialogue chips land before the punchline.",
                ),
            )
        if shot.order == len(episode.shot_plan):
            return MotionTreatmentSpec(
                camera_move="tight_push_in",
                overlay_motion="cta-badge-bounce",
                accent_motion="reaction-hit",
                intensity=8,
                notes=("End on pressure, embarrassment, or betrayal.",),
            )
        return MotionTreatmentSpec(
            camera_move="shot_reverse_shot",
            overlay_motion="line-pop",
            accent_motion="speaker-swap",
            intensity=6,
            notes=("Keep the conflict readable to mainstream viewers.",),
        )

    if episode.content_mode in {
        ContentMode.FACELESS_COMMENTARY,
        ContentMode.EXPLAINER_STORYTELLING,
        ContentMode.CUSTOM_SHORTS,
        ContentMode.AUTO_AI_SHORTS,
    }:
        return MotionTreatmentSpec(
            camera_move="gentle_pan",
            overlay_motion="caption-build",
            accent_motion="keyword-pop",
            intensity=4 if episode.visual_mode == VisualMode.CHEAP else 6,
            notes=("Use clean editorial motion that stays readable.",),
        )

    if episode.content_mode == ContentMode.MEME_SKETCH:
        return MotionTreatmentSpec(
            camera_move="hard_cut_bounce",
            overlay_motion="meme-card-pop",
            accent_motion="reaction-stamp",
            intensity=8,
            notes=("Lean into fast comedic beats and abrupt visual contrast.",),
        )

    if episode.content_mode == ContentMode.HOST_PERSONA_UGC:
        return MotionTreatmentSpec(
            camera_move="direct_to_camera_zoom",
            overlay_motion="lower_third_slide",
            accent_motion="credibility-pulse",
            intensity=5,
            notes=("Keep the creator persona feeling personal and confident.",),
        )

    return MotionTreatmentSpec(
        camera_move="reaction_push",
        overlay_motion="caption-sweep",
        accent_motion="highlight-flash",
        intensity=6,
        notes=("Favor quick clarity over visual clutter.",),
    )


def _speaker_accent_cycle(episode: Episode) -> Iterable[str]:
    palette = _palette_for_mode(episode.content_mode)
    accents = (
        palette.accent,
        palette.accent_soft,
        palette.highlight,
    )
    while True:
        for accent in accents:
            yield accent


def _chip_role_hint(speaker_name: str, episode: Episode) -> str:
    if episode.content_mode == ContentMode.FICTIONAL_SERIES:
        return "cast member"
    if episode.content_mode == ContentMode.EXPLAINER_STORYTELLING:
        return "explainer voice"
    if episode.content_mode == ContentMode.AUTO_AI_SHORTS:
        return "trend voice"
    if episode.content_mode == ContentMode.MEME_SKETCH:
        return "comedy beat"
    return speaker_name.lower()


def _fallback_role_hint(episode: Episode) -> str:
    if episode.content_mode == ContentMode.FICTIONAL_SERIES:
        return "cast member"
    return "voice"


def _cta_accent_for_episode(episode: Episode) -> str:
    palette = _palette_for_mode(episode.content_mode)
    return palette.accent_soft if episode.visual_mode == VisualMode.CHEAP else palette.accent


def _supporting_notes(
    episode: Episode,
    shot: ShotPlan,
    context: DialogueContext,
    dialogue_lines: Sequence[DialogueLine],
) -> list[str]:
    notes = [
        f"Shot camera: {shot.camera}",
        f"Shot setting: {shot.setting}",
        f"Duration target: {shot.estimated_duration_seconds:.2f}s",
    ]
    if dialogue_lines:
        notes.append(f"Dialogue speakers: {', '.join(line.speaker_name for line in dialogue_lines[:3])}")
    if context.narrator_lines:
        notes.append("Narration present")
    if episode.content_mode == ContentMode.FICTIONAL_SERIES:
        notes.append("Foreground the social clash and status pressure.")
    return notes


def _trim_text(text: str, max_chars: int) -> str:
    clean = sanitize_text(text)
    if len(clean) <= max_chars:
        return clean
    return clean[: max_chars - 3].rstrip() + "..."
