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
from app.rendering.caption_timing import build_caption_timeline, build_shot_windows, estimate_total_duration


def build_episode(*, include_dialogue: bool = True, include_narrator: bool = True) -> Episode:
    beats = [
        EpisodeBeat(
            beat_id="beat_1",
            order=1,
            purpose="set up tension",
            conflict_type=ConflictType.STATUS_CLASH,
            summary="Rex insists he is the main character.",
            emotional_turn="confidence turns to irritation",
            duration_seconds_target=4.0,
        ),
        EpisodeBeat(
            beat_id="beat_2",
            order=2,
            purpose="pushback",
            conflict_type=ConflictType.MISUNDERSTANDING,
            summary="Claressa calls out the performance.",
            emotional_turn="smugness turns to embarrassment",
            duration_seconds_target=5.0,
        ),
        EpisodeBeat(
            beat_id="beat_3",
            order=3,
            purpose="closing punch",
            conflict_type=ConflictType.BETRAYAL,
            summary="Jemma reframes the entire fight.",
            emotional_turn="everyone realizes they were exposed",
            duration_seconds_target=3.0,
        ),
    ]
    shots = [
        ShotPlan(
            shot_id="shot_1",
            beat_id="beat_1",
            order=1,
            setting="shared apartment living room",
            camera="push-in closeup",
            visual_style=VisualStyle.GLOSSY_STYLIZED,
            animation_notes=["hold the stare", "small eyebrow lift"],
            subtitle_text="Rex enters with confidence.",
            estimated_duration_seconds=4.0,
        ),
        ShotPlan(
            shot_id="shot_2",
            beat_id="beat_2",
            order=2,
            setting="shared apartment living room",
            camera="shot-reverse-shot",
            visual_style=VisualStyle.GLOSSY_STYLIZED,
            animation_notes=["cut on reaction", "keep the tension tight"],
            subtitle_text="Claressa pushes back.",
            estimated_duration_seconds=5.0,
        ),
        ShotPlan(
            shot_id="shot_3",
            beat_id="beat_3",
            order=3,
            setting="shared apartment living room",
            camera="reaction closeup",
            visual_style=VisualStyle.GLOSSY_STYLIZED,
            animation_notes=["end on silence", "hold the CTA beat"],
            subtitle_text="Jemma changes the whole reading of the scene.",
            estimated_duration_seconds=3.0,
        ),
    ]
    dialogue: list[DialogueLine] = []
    if include_dialogue:
        dialogue = [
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
        ]
    narrator_lines = [
        "Everyone in the room says they hate drama.",
    ] if include_narrator else []

    return Episode(
        episode_id="ep_caption_test",
        project_id="project_caption_test",
        content_mode=ContentMode.FICTIONAL_SERIES,
        source_idea_id="idea_caption_test",
        title="The Loud Font Incident",
        premise="A confidence contest turns into a public self-own.",
        hook="Who started the whole embarrassment spiral?",
        format_type="friend_group_sitcom",
        narrator_mode=NarratorMode.NARRATOR_LED,
        tone_mode=ToneMode.MILDLY_SPICY,
        duration_band=DurationBand.SHORT_STORY,
        visual_mode=VisualMode.BALANCED,
        visual_style=VisualStyle.GLOSSY_STYLIZED,
        visual_pipeline=VisualPipelineType.CHARACTER_FAKE_3D,
        hook_style=HookStyle.STATUS_FLIP,
        script="Rex talks big. Claressa counters. Jemma lands the punch.",
        dialogue=dialogue,
        optional_narrator_track=narrator_lines,
        beats=beats,
        shot_plan=shots,
        animation_notes=["tight reaction timing", "keep the camera active"],
        subtitle_lines=[
            "Rex opens with a confident line.",
            "Claressa cuts through the pose.",
            "Jemma reframes the whole exchange.",
        ],
        cta="Who was actually embarrassing themselves here?",
        hashtags=["#AIWars", "#TikTokComedy"],
        character_ids=["rex", "claressa", "jemma"],
        conflict_type=ConflictType.STATUS_CLASH,
        metadata={},
    )


def test_build_caption_timeline_scales_to_voice_duration_and_serializes_cleanly():
    episode = build_episode()
    timeline = build_caption_timeline(episode, voice_duration_seconds=18.0)

    assert timeline.total_duration_seconds == 18.0
    assert len(timeline.caption_windows) == 3
    assert timeline.caption_windows[0].start_seconds == 0.0
    assert timeline.caption_windows[-1].end_seconds == 18.0
    assert timeline.caption_windows[0].text == "Rex opens with a confident line."
    assert timeline.caption_windows[0].speaker_name == "Rex Reply"
    assert timeline.caption_windows[0].shot_order == 1
    assert timeline.caption_windows[1].shot_order == 2
    assert timeline.caption_windows[2].shot_order == 3

    payload = timeline.to_dict()
    assert payload["total_duration_seconds"] == 18.0
    assert payload["caption_windows"][0]["text"].startswith("Rex")
    assert payload["shot_windows"][0]["duration_seconds"] == 6.0


def test_build_caption_timeline_falls_back_to_shot_durations_when_voice_metadata_is_missing():
    episode = build_episode()
    timeline = build_caption_timeline(episode)

    assert timeline.total_duration_seconds == 12.0
    assert timeline.caption_windows[-1].end_seconds == 12.0
    assert timeline.caption_windows[0].shot_id == "shot_1"
    assert timeline.caption_windows[1].shot_id == "shot_2"
    assert timeline.caption_windows[2].shot_id == "shot_3"
    assert build_shot_windows(episode.shot_plan)[-1].end_seconds == 12.0
    assert estimate_total_duration(episode.shot_plan) == 12.0


def test_build_caption_timeline_uses_subtitle_lines_when_dialogue_is_missing():
    episode = build_episode(include_dialogue=False, include_narrator=False)
    timeline = build_caption_timeline(episode, subtitle_lines=["First beat", "Second beat"])

    assert timeline.source_count == 2
    assert not timeline.fallback_used
    assert [window.text for window in timeline.caption_windows] == ["First beat", "Second beat"]
    assert timeline.caption_windows[0].start_seconds == 0.0
    assert timeline.caption_windows[-1].end_seconds == 12.0


def test_build_caption_timeline_falls_back_to_hook_when_everything_is_empty():
    episode = build_episode(include_dialogue=False, include_narrator=False).model_copy(
        update={
            "subtitle_lines": [],
            "hook": "",
            "title": "Fallback Title",
        }
    )

    timeline = build_caption_timeline(episode)

    assert timeline.fallback_used
    assert timeline.source_count == 1
    assert timeline.caption_windows[0].text == "Fallback Title"
    assert timeline.caption_windows[0].kind == "fallback"
