from __future__ import annotations

import json
from pathlib import Path
import subprocess

from app.config.settings import Settings, codex_chatgpt_status
from app.continuity.service import ContinuityService
from app.providers.codex_chatgpt import CodexChatGPTProfile, CodexChatGPTProvider
from app.providers.mock import TemplateScriptProvider
from app.projects.samples import build_ai_wars_project
from app.scoring.service import ScoreService
from app.story_engine.originality import OriginalityGuardrailService
from app.story_engine.service import StoryEngineService


def test_settings_prefer_codex_chatgpt_when_chatgpt_auth_exists(monkeypatch, tmp_path: Path) -> None:
    codex_dir = tmp_path / ".codex"
    codex_dir.mkdir(parents=True, exist_ok=True)
    (codex_dir / "auth.json").write_text(
        json.dumps({"auth_mode": "chatgpt", "OPENAI_API_KEY": None, "tokens": {"id_token": "test-token"}}),
        encoding="utf-8",
    )

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_OAUTH_TOKEN_PATH", str(tmp_path / "missing-gemini-token.json"))
    monkeypatch.setenv("GCLOUD_CONFIG_DIR", str(tmp_path / "missing-gcloud"))

    settings = Settings(_env_file=None)

    assert codex_chatgpt_status()["chatgpt_logged_in"] is True
    assert settings.openai_api_key is None
    assert settings.default_script_provider == "codex_chatgpt"


def test_codex_chatgpt_provider_parses_structured_result(monkeypatch, tmp_path: Path) -> None:
    project = build_ai_wars_project()
    project.project_id = "project_codex_chatgpt"
    project.config.show_bible.show_id = project.project_id

    story = StoryEngineService(
        ContinuityService(),
        ScoreService(OriginalityGuardrailService(), ContinuityService()),
        OriginalityGuardrailService(),
        TemplateScriptProvider(),
    )
    idea = story.generate_episode_ideas(project, count=1)[0]

    def fake_run(command, *, input, text, capture_output, cwd, timeout, check):  # noqa: ANN001
        assert command[0] == "codex"
        assert command[1] == "exec"
        assert "--output-schema" in command
        assert "--model" in command
        output_path = Path(command[command.index("-o") + 1])
        output_path.write_text(
            json.dumps(
                {
                    "dialogue_lines": [
                        {
                            "character_id": project.show_bible.cast[0].character_id,
                            "speaker_name": project.show_bible.cast[0].name,
                            "text": "You do not get to call it casual after rehearsing the apology.",
                            "delivery_note": "tight and irritated",
                            "emotion": "annoyed",
                        }
                    ],
                    "narrator_lines": ["The room hears the status war before anyone admits it."],
                    "animation_notes": ["Start on the accusation."],
                    "subtitle_lines": ["You do not get to call it casual after rehearsing the apology."],
                    "cta": "Who is faking casual here?",
                    "hashtags": ["#AIWars", "#OfficeDrama"],
                }
            ),
            encoding="utf-8",
        )
        return subprocess.CompletedProcess(command, 0, stdout='{"ok":true}', stderr="")

    monkeypatch.setattr("app.providers.codex_chatgpt.subprocess.run", fake_run)

    provider = CodexChatGPTProvider(
        CodexChatGPTProfile(
            binary="codex",
            model="gpt-5.4",
            timeout_seconds=30,
            workspace_root=tmp_path,
        )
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

    assert result["cta"] == "Who is faking casual here?"
    assert result["hashtags"] == ["#AIWars", "#OfficeDrama"]
    assert result["subtitle_lines"] == ["You do not get to call it casual after rehearsing the apology."]
