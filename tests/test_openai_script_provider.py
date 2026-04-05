from __future__ import annotations

import json
from pathlib import Path

import httpx

from app.config.settings import Settings
from app.continuity.service import ContinuityService
from app.providers.mock import TemplateScriptProvider
from app.providers.openai_script import OpenAIScriptProfile, OpenAIScriptProvider
from app.projects.samples import build_ai_wars_project
from app.scoring.service import ScoreService
from app.story_engine.originality import OriginalityGuardrailService
from app.story_engine.service import StoryEngineService


def test_openai_script_provider_parses_structured_response() -> None:
    project = build_ai_wars_project()
    project.project_id = "project_openai_script"
    project.config.show_bible.show_id = project.project_id

    story = StoryEngineService(
        ContinuityService(),
        ScoreService(OriginalityGuardrailService(), ContinuityService()),
        OriginalityGuardrailService(),
        TemplateScriptProvider(),
    )
    idea = story.generate_episode_ideas(project, count=1)[0]

    response_payload = {
        "output_text": json.dumps(
            {
                "dialogue_lines": [
                    {
                        "character_id": project.show_bible.cast[0].character_id,
                        "speaker_name": project.show_bible.cast[0].name,
                        "text": "You do not get to call it casual after you rehearsed the entrance twice.",
                        "delivery_note": "tight, incredulous",
                        "emotion": "annoyed",
                    },
                    {
                        "character_id": project.show_bible.cast[1].character_id,
                        "speaker_name": project.show_bible.cast[1].name,
                        "text": "I rehearsed it because everyone else showed up hoping chaos would do the writing for them.",
                        "delivery_note": "smooth and cutting",
                        "emotion": "cold",
                    },
                ],
                "narrator_lines": ["Nobody in the room says 'status war,' but everyone can feel it."],
                "animation_notes": ["Keep the opener readable in the first second."],
                "subtitle_lines": [
                    "You do not get to call it casual after you rehearsed the entrance twice.",
                    "I rehearsed it because everyone else showed up hoping chaos would do the writing for them.",
                ],
                "cta": "Who started acting weird first?",
                "hashtags": ["#AIWars", "#ShortDrama"],
            }
        )
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == httpx.URL("https://api.openai.com/v1/responses")
        assert request.headers["Authorization"] == "Bearer test-key"
        return httpx.Response(200, json=response_payload, request=request)

    provider = OpenAIScriptProvider(
        OpenAIScriptProfile(
            api_key="test-key",
            base_url="https://api.openai.com/v1",
            model="gpt-5-mini",
            timeout_seconds=30,
        ),
        transport=httpx.MockTransport(handler),
    )

    result = provider.generate_script(
        project,
        idea,
        {
            "characters": project.show_bible.cast[:2],
            "beat_count": 4,
            "visual_mode": "cheap",
            "visual_style": "glossy_stylized",
            "visual_pipeline": idea.visual_pipeline.value,
            "fallback_cta": "Fallback CTA",
            "fallback_hashtags": ["#fallback"],
        },
    )

    assert len(result["dialogue_lines"]) == 2
    assert result["dialogue_lines"][0]["speaker_name"] == project.show_bible.cast[0].name
    assert result["dialogue_lines"][1]["character_id"] == project.show_bible.cast[1].character_id
    assert result["narrator_lines"] == ["Nobody in the room says 'status war,' but everyone can feel it."]
    assert result["animation_notes"] == ["Keep the opener readable in the first second."]
    assert result["subtitle_lines"][0].startswith("You do not get to call it casual")
    assert result["cta"] == "Who started acting weird first?"
    assert result["hashtags"] == ["#AIWars", "#ShortDrama"]


def test_settings_resolve_openai_key_from_codex_auth(monkeypatch, tmp_path: Path) -> None:
    codex_dir = tmp_path / ".codex"
    codex_dir.mkdir(parents=True, exist_ok=True)
    (codex_dir / "auth.json").write_text(
        json.dumps({"OPENAI_API_KEY": "sk-from-codex-auth"}),
        encoding="utf-8",
    )

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_OAUTH_TOKEN_PATH", str(tmp_path / "missing-gemini-token.json"))
    monkeypatch.setenv("GCLOUD_CONFIG_DIR", str(tmp_path / "missing-gcloud"))

    settings = Settings(_env_file=None)

    assert settings.openai_api_key == "sk-from-codex-auth"
    assert settings.default_script_provider == "openai_script"
