from __future__ import annotations

from app.models.common import (
    ConflictType,
    ContentMode,
    DurationBand,
    HookStyle,
    NarratorMode,
    ToneMode,
    VisualMode,
    VisualPipelineType,
    VisualStyle,
)
from app.models.episode import DialogueLine, Episode, EpisodeBeat, ShotPlan
from app.rendering.motion_graphics_art import (
    build_dialogue_context,
    build_motion_graphics_scene_spec,
    extract_emphasis_words,
)


def build_episode() -> Episode:
    beat_one = EpisodeBeat(
        beat_id="beat_1",
        order=1,
        purpose="Hook the social clash",
        conflict_type=ConflictType.STATUS_CLASH,
        summary="Rex starts a loud argument.",
        emotional_turn="Confidence becomes embarrassment.",
        duration_seconds_target=5.5,
    )
    beat_two = EpisodeBeat(
        beat_id="beat_2",
        order=2,
        purpose="Escalate the humiliation",
        conflict_type=ConflictType.BETRAYAL,
        summary="Claressa turns the tables.",
        emotional_turn="Control flips sides.",
        duration_seconds_target=6.0,
    )
    shot_one = ShotPlan(
        shot_id="shot_1",
        beat_id="beat_1",
        order=1,
        setting="reusable character stage",
        camera="push-in closeup",
        visual_style=VisualStyle.GLOSSY_STYLIZED,
        animation_notes=["emphasize eye contact"],
        subtitle_text="Rex refuses to be the embarrassing one.",
        estimated_duration_seconds=5.5,
    )
    shot_two = ShotPlan(
        shot_id="shot_2",
        beat_id="beat_2",
        order=2,
        setting="reusable character stage",
        camera="shot-reverse-shot",
        visual_style=VisualStyle.GLOSSY_STYLIZED,
        animation_notes=["cut on reaction"],
        subtitle_text="Claressa says the part nobody wants to hear.",
        estimated_duration_seconds=6.0,
    )
    return Episode(
        episode_id="ep_1",
        project_id="project_1",
        content_mode=ContentMode.FICTIONAL_SERIES,
        source_idea_id="idea_1",
        title="Rex and Claressa Fight for Main Character Energy",
        premise="A small argument turns into a full status war.",
        hook="Two friends try to stay calm and fail in public.",
        format_wrapper_id="wrap_1",
        format_type="friend_group_sitcom",
        narrator_mode=NarratorMode.DIALOGUE_ONLY,
        tone_mode=ToneMode.MILDLY_SPICY,
        duration_band=DurationBand.SHORT_STORY,
        visual_mode=VisualMode.BALANCED,
        visual_style=VisualStyle.GLOSSY_STYLIZED,
        visual_pipeline=VisualPipelineType.CHARACTER_FAKE_3D,
        hook_style=HookStyle.STATUS_FLIP,
        cliffhanger_intensity=8,
        script="Rex talks too loud. Claressa knows it.",
        dialogue=[
            DialogueLine(
                line_id="line_1",
                beat_id="beat_1",
                character_id="rex",
                speaker_name="Rex Reply",
                text="I am not dramatic. I am just correct in a louder font than everyone else.",
                delivery_note="defensive confidence",
                emotion="annoyed",
            ),
            DialogueLine(
                line_id="line_2",
                beat_id="beat_2",
                character_id="claressa",
                speaker_name="Claressa Quill",
                text="That would hit harder if you had not started this whole problem on purpose.",
                delivery_note="deadpan",
                emotion="skeptical",
            ),
        ],
        optional_narrator_track=["Everyone acts calm until the room gets expensive."],
        beats=[beat_one, beat_two],
        shot_plan=[shot_one, shot_two],
        animation_notes=["push in on the first line", "cut to reaction on beat two"],
        subtitle_lines=[
            "Rex refuses to be the embarrassing one.",
            "Claressa says the part nobody wants to hear.",
        ],
        cta="Comment who was actually embarrassing themselves.",
        hashtags=["#aiwars"],
        character_ids=["rex", "claressa"],
        conflict_type=ConflictType.STATUS_CLASH,
    )


def test_scene_spec_builds_richer_fictional_series_layout():
    episode = build_episode()
    shot = episode.shot_plan[0]
    context = build_dialogue_context(
        episode.dialogue,
        episode.optional_narrator_track,
        episode.subtitle_lines,
        episode.cta,
    )

    spec = build_motion_graphics_scene_spec(episode, shot, context)

    assert spec.episode_id == "ep_1"
    assert spec.canvas_width == 720
    assert spec.canvas_height == 1280
    assert spec.palette.gradient_start == "#0f172a"
    assert spec.palette.accent == "#93c5fd"
    assert spec.headline_area.text == episode.title
    assert spec.headline_area.area.height >= 220
    assert spec.body_area.text.startswith("Rex Reply:")
    assert spec.footer_area.text.startswith("reusable character stage")
    assert len(spec.speaker_chips) == 3
    assert spec.speaker_chips[0].label == "Rex Reply"
    assert spec.speaker_chips[0].role_hint == "cast member"
    assert spec.speaker_chips[1].label == "Claressa"
    assert any(word in spec.emphasis_words for word in ("dramatic", "embarrassing", "problem"))
    assert spec.cta_badge is None
    assert spec.motion_treatment.camera_move == "slow_push_in"
    assert "social-status hook" in spec.motion_treatment.notes[0]
    assert spec.subtitle_preview[0] == "Rex refuses to be the embarrassing one."


def test_scene_spec_shows_cta_and_fallback_text_for_last_shot():
    episode = build_episode()
    shot = episode.shot_plan[1]
    context = build_dialogue_context(cta=episode.cta)

    spec = build_motion_graphics_scene_spec(episode, shot, context)

    assert spec.scene_role == "climax"
    assert spec.headline_area.text == shot.subtitle_text
    assert spec.body_area.text == shot.subtitle_text
    assert spec.cta_badge is not None
    assert spec.cta_badge.text == episode.cta
    assert spec.cta_badge.urgency == "high"
    assert spec.motion_treatment.overlay_motion == "cta-badge-bounce"
    assert len(spec.speaker_chips) == 2
    assert spec.speaker_chips[0].label == "Rex"
    assert spec.speaker_chips[1].label == "Claressa"


def test_extract_emphasis_words_ignores_stopwords_and_keeps_rank_order():
    emphasis = extract_emphasis_words(
        "The loudest person in the room acts calm.",
        "Main character energy turns into public embarrassment.",
        limit=3,
    )

    assert emphasis[0] == "embarrassment"
    assert "loudest" in emphasis
    assert "character" not in emphasis
