from __future__ import annotations

from pathlib import Path

from app.config.settings import Settings
from app.continuity.service import ContinuityService
from app.providers.gemini_text import (
    GeminiTextProfile,
    GeminiTextProvider,
    _command_env,
    gemini_connection_status,
    start_gemini_login_session,
)
from app.providers.mock import TemplateScriptProvider
from app.projects.samples import build_ai_wars_project
from app.scoring.service import ScoreService
from app.story_engine.originality import OriginalityGuardrailService
from app.story_engine.service import StoryEngineService


def test_gemini_text_provider_normalizes_episode_packet(monkeypatch) -> None:
    project = build_ai_wars_project()
    project.project_id = "project_gemini_text"
    project.config.show_bible.show_id = project.project_id

    story = StoryEngineService(
        ContinuityService(),
        ScoreService(OriginalityGuardrailService(), ContinuityService()),
        OriginalityGuardrailService(),
        TemplateScriptProvider(),
    )
    idea = story.generate_episode_ideas(project, count=1)[0]

    provider = GeminiTextProvider(
        GeminiTextProfile(
            client_secret_path=Path("/tmp/client.json"),
            token_path=Path("/tmp/token.json"),
            model="gemini-2.5-flash",
            idea_model="gemini-2.5-flash-lite",
            script_model="gemini-2.5-flash",
            publish_model="gemini-2.5-flash-lite",
        )
    )

    monkeypatch.setattr(
        provider,
        "_generate_json",
        lambda **_kwargs: {
            "dialogue_lines": [
                {
                    "character_id": project.show_bible.cast[0].character_id,
                    "speaker_name": project.show_bible.cast[0].name,
                    "text": "The second this looked casual, the room started lying to itself.",
                    "delivery_note": "clipped and controlled",
                    "emotion": "annoyed",
                }
            ],
            "narrator_lines": ["Everybody hears the shift before they admit it."],
            "animation_notes": ["Push into the first line for immediate readability."],
            "subtitle_lines": ["The room started lying to itself."],
            "cta": "Who is performing the hardest here?",
            "hashtags": ["AIWars", "#ShortDrama"],
        },
    )

    payload = provider.generate_script(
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

    assert payload["cta"] == "Who is performing the hardest here?"
    assert payload["hashtags"] == ["#AIWars", "#ShortDrama"]
    assert payload["subtitle_lines"] == ["The room started lying to itself."]


def test_gemini_connection_status_reports_saved_client_secret_without_token(
    monkeypatch,
    tmp_path: Path,
) -> None:
    client_secret = tmp_path / "gemini_client_secret.json"
    client_secret.write_text("{}", encoding="utf-8")
    profile = GeminiTextProfile(
        client_secret_path=client_secret,
        token_path=tmp_path / "gemini_token.json",
        gcloud_config_dir=tmp_path / "gcloud",
        model="gemini-2.5-flash",
    )
    monkeypatch.setattr("app.providers.gemini_text.shutil.which", lambda _name: None)

    status = gemini_connection_status(profile)

    assert status["connected"] is False
    assert status["client_secret_saved"] is True
    assert status["ready_for_login"] is True
    assert status["idea_model"] == "gemini-2.5-flash"
    assert status["script_model"] == "gemini-2.5-flash"
    assert status["publish_model"] == "gemini-2.5-flash"


def test_settings_prefer_gemini_when_local_token_exists(monkeypatch, tmp_path: Path) -> None:
    token_path = tmp_path / "gemini_oauth_token.json"
    token_path.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("GEMINI_OAUTH_TOKEN_PATH", str(token_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    settings = Settings(_env_file=None)

    assert settings.default_script_provider == "gemini_text"


def test_settings_prefer_gemini_when_adc_exists(monkeypatch, tmp_path: Path) -> None:
    gcloud_config_dir = tmp_path / "gcloud"
    gcloud_config_dir.mkdir(parents=True)
    (gcloud_config_dir / "application_default_credentials.json").write_text("{}", encoding="utf-8")
    monkeypatch.delenv("GEMINI_OAUTH_TOKEN_PATH", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("GCLOUD_CONFIG_DIR", str(gcloud_config_dir))

    settings = Settings(_env_file=None)

    assert settings.default_script_provider == "gemini_text"


def test_settings_use_free_tier_gemini_model_split_by_default() -> None:
    settings = Settings(_env_file=None)

    assert settings.gemini_idea_model == "gemini-2.5-flash-lite"
    assert settings.gemini_script_model == "gemini-2.5-flash"
    assert settings.gemini_publish_model == "gemini-2.5-flash-lite"


def test_gemini_connection_status_ready_for_gcloud_login(monkeypatch, tmp_path: Path) -> None:
    profile = GeminiTextProfile(
        client_secret_path=tmp_path / "gemini_client_secret.json",
        token_path=tmp_path / "gemini_token.json",
        gcloud_config_dir=tmp_path / "gcloud",
        model="gemini-2.5-flash",
    )
    monkeypatch.setattr("app.providers.gemini_text.shutil.which", lambda _name: "/tmp/fake-gcloud")

    status = gemini_connection_status(profile)

    assert status["connected"] is False
    assert status["gcloud_available"] is True
    assert status["ready_for_login"] is True


def test_start_gemini_login_uses_gcloud_without_client_file(monkeypatch, tmp_path: Path) -> None:
    profile = GeminiTextProfile(
        client_secret_path=tmp_path / "gemini_client_secret.json",
        token_path=tmp_path / "gemini_token.json",
        gcloud_config_dir=tmp_path / "gcloud",
        model="gemini-2.5-flash",
    )
    monkeypatch.setattr("app.providers.gemini_text._resolve_binary", lambda _name: "/tmp/fake-gcloud")
    monkeypatch.setattr(
        "app.providers.gemini_text._launch_login_command",
        lambda command, cwd, env: {
            "launch_mode": "terminal",
            "launcher_path": "/tmp/gemini-login.command",
            "pid": 123,
            "command": command,
            "cwd": cwd,
            "env": env,
        },
    )

    status = start_gemini_login_session(profile)

    assert status["status"] == "login_started"
    assert status["auth_mode"] == "gcloud_adc"
    assert "application-default" in status["login_hint"]


def test_command_env_sets_workspace_gcloud_config(tmp_path: Path) -> None:
    profile = GeminiTextProfile(
        client_secret_path=tmp_path / "gemini_client_secret.json",
        token_path=tmp_path / "gemini_token.json",
        gcloud_config_dir=tmp_path / "gcloud",
        model="gemini-2.5-flash",
    )

    env = _command_env(profile)

    assert env["CLOUDSDK_CONFIG"] == str(profile.gcloud_config_dir)
