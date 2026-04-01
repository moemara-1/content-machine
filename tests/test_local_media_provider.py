from __future__ import annotations

from pathlib import Path

import pytest

from app.providers.local_media import (
    SayVoiceProfile,
    build_say_command,
    build_transcript,
    build_voice_output_paths,
    estimate_duration_seconds,
    safe_slug,
    sanitize_text,
)


def test_sanitize_text_normalizes_whitespace_and_nulls():
    assert sanitize_text("  Hello,\r\nworld\x00!\n\n ") == "Hello, world!"


def test_build_transcript_combines_speaker_lines():
    transcript = build_transcript(
        [
            {"speaker_name": "Rex Reply", "text": "  I am not dramatic.  "},
            {"speaker_name": "Claressa Quill", "text": "\nThat is exactly what a dramatic person says.\r\n"},
            {"speaker_name": "Ignored", "text": "   "},
        ]
    )

    assert transcript == (
        "Rex Reply: I am not dramatic.\n"
        "Claressa Quill: That is exactly what a dramatic person says."
    )


def test_safe_slug_and_output_paths_are_filesystem_safe(tmp_path: Path):
    assert safe_slug("AI Wars / Episode #1!") == "AI_Wars_Episode_1"

    paths = build_voice_output_paths(tmp_path, "AI Wars / Episode #1!")
    assert paths["script"].name == "AI_Wars_Episode_1_transcript.txt"
    assert paths["audio"].name == "AI_Wars_Episode_1_voice.aiff"
    assert paths["metadata"].name == "AI_Wars_Episode_1_voice.json"


def test_build_say_command_uses_expected_flags(tmp_path: Path):
    script_path = tmp_path / "script.txt"
    audio_path = tmp_path / "voice.aiff"
    command = build_say_command(script_path, audio_path, SayVoiceProfile())

    assert command == [
        "say",
        "-v",
        "Samantha",
        "-r",
        "210",
        "-f",
        str(script_path),
        "-o",
        str(audio_path),
    ]


@pytest.mark.parametrize(
    "transcript,rate,expected_min",
    [
        ("hello world", 120, 1.0),
        ("this is a slightly longer transcript with more words", 210, 1.0),
    ],
)
def test_estimate_duration_seconds_returns_positive(transcript: str, rate: int, expected_min: float):
    assert estimate_duration_seconds(transcript, rate) >= expected_min
