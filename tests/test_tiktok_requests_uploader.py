from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.models.jobs import PublishJob
from app.providers.tiktok_requests_uploader import (
    TikTokRequestsUploaderProfile,
    TikTokRequestsUploaderProvider,
)


def _write_fake_cli(repo_path: Path) -> Path:
    cli_path = repo_path / "cli.py"
    cli_path.write_text(
        "\n".join(
            [
                "import json",
                "import pathlib",
                "import sys",
                "args = sys.argv[1:]",
                "pathlib.Path('last_command.json').write_text(json.dumps(args))",
                "print('Published successfully')",
            ]
        ),
        encoding="utf-8",
    )
    return cli_path


def test_tiktok_requests_uploader_posts_video_via_external_cli(tmp_path: Path):
    repo = tmp_path / "TiktokAutoUploader"
    videos_dir = repo / "VideosDirPath"
    cookies_dir = repo / "CookiesDir"
    videos_dir.mkdir(parents=True)
    cookies_dir.mkdir(parents=True)
    _write_fake_cli(repo)
    (cookies_dir / "tiktok_session-my_account.json").write_text("{}", encoding="utf-8")

    asset_path = tmp_path / "render.mp4"
    asset_path.write_bytes(b"video")
    provider = TikTokRequestsUploaderProvider(
        TikTokRequestsUploaderProfile(
            repo_path=str(repo),
            python_binary="python3",
            username="my_account",
        )
    )
    publish_job = PublishJob(
        project_id="project_requests",
        episode_id="episode_requests",
        provider_name="tiktok_requests_uploader",
        caption="Caption text",
        hashtags=["#test"],
        metadata={
            "upload_options": {
                "account_alias": "my_account",
                "visibility": "private",
                "allow_comment": False,
                "allow_duet": True,
                "allow_stitch": True,
                "brand_organic": True,
                "branded_content": True,
                "ai_label": True,
                "proxy": "http://proxy.test:8080",
            }
        },
    )

    response = provider.initiate_upload(publish_job, str(asset_path))

    assert response["status"] == "posted"
    assert response["provider"] == "tiktok_requests_uploader"
    assert response["external_id"] == f"tiktok_uploader_{publish_job.publish_job_id}"
    staged = Path(response["staged_asset_path"])
    assert staged.exists()
    assert staged.parent == videos_dir
    assert "Published successfully" in response["stdout"]
    command = (repo / "last_command.json").read_text(encoding="utf-8")
    assert "--users" in command
    assert staged.name in command
    assert "\"-vi\", \"1\"" in command
    assert "\"-ct\", \"0\"" in command
    assert "\"-d\", \"1\"" in command
    assert "\"-st\", \"1\"" in command
    assert "\"-bo\", \"1\"" in command
    assert "\"-bc\", \"1\"" in command
    assert "\"-ai\", \"1\"" in command
    assert "\"--proxy\", \"http://proxy.test:8080\"" in command


def test_tiktok_requests_uploader_requires_saved_login(tmp_path: Path):
    repo = tmp_path / "TiktokAutoUploader"
    (repo / "VideosDirPath").mkdir(parents=True)
    (repo / "CookiesDir").mkdir(parents=True)
    cli_path = _write_fake_cli(repo)

    asset_path = tmp_path / "render.mp4"
    asset_path.write_bytes(b"video")
    provider = TikTokRequestsUploaderProvider(
        TikTokRequestsUploaderProfile(
            repo_path=str(repo),
            python_binary="python3",
            username="missing_user",
        )
    )
    publish_job = PublishJob(
        project_id="project_requests",
        episode_id="episode_requests",
        provider_name="tiktok_requests_uploader",
        caption="Caption text",
        hashtags=["#test"],
    )

    response = provider.initiate_upload(publish_job, str(asset_path))

    assert response["status"] == "uploader_login_required"
    assert "missing_user" in response["error"]
    assert str(cli_path) in response["login_hint"]


def test_tiktok_requests_uploader_marks_future_schedule(tmp_path: Path):
    repo = tmp_path / "TiktokAutoUploader"
    videos_dir = repo / "VideosDirPath"
    cookies_dir = repo / "CookiesDir"
    videos_dir.mkdir(parents=True)
    cookies_dir.mkdir(parents=True)
    _write_fake_cli(repo)
    (cookies_dir / "tiktok_session-my_account.json").write_text("{}", encoding="utf-8")

    asset_path = tmp_path / "render.mp4"
    asset_path.write_bytes(b"video")
    provider = TikTokRequestsUploaderProvider(
        TikTokRequestsUploaderProfile(
            repo_path=str(repo),
            python_binary="python3",
            username="my_account",
        )
    )
    publish_job = PublishJob(
        project_id="project_requests",
        episode_id="episode_requests",
        provider_name="tiktok_requests_uploader",
        caption="Caption text",
        hashtags=["#test"],
        scheduled_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )

    response = provider.initiate_upload(publish_job, str(asset_path))

    assert response["status"] == "scheduled"
    command = (repo / "last_command.json").read_text(encoding="utf-8")
    assert "--schedule" in command


def test_tiktok_requests_uploader_command_env_includes_cert_bundle(tmp_path: Path, monkeypatch):
    repo = tmp_path / "TiktokAutoUploader"
    (repo / "VideosDirPath").mkdir(parents=True)
    (repo / "CookiesDir").mkdir(parents=True)
    _write_fake_cli(repo)

    provider = TikTokRequestsUploaderProvider(
        TikTokRequestsUploaderProfile(
            repo_path=str(repo),
            python_binary="python3",
            username="my_account",
        )
    )

    cert_path = tmp_path / "certifi.pem"
    cert_path.write_text("bundle", encoding="utf-8")
    monkeypatch.setattr(provider, "_resolve_cert_bundle", lambda: str(cert_path))

    env = provider._command_env()

    assert env["SSL_CERT_FILE"] == str(cert_path)
    assert env["REQUESTS_CA_BUNDLE"] == str(cert_path)
    assert env["CURL_CA_BUNDLE"] == str(cert_path)


def test_tiktok_requests_uploader_connection_status_lists_saved_sessions(tmp_path: Path):
    repo = tmp_path / "TiktokAutoUploader"
    cookies_dir = repo / "CookiesDir"
    videos_dir = repo / "VideosDirPath"
    videos_dir.mkdir(parents=True)
    cookies_dir.mkdir(parents=True)
    _write_fake_cli(repo)
    (cookies_dir / "tiktok_session-alpha.cookie").write_text("{}", encoding="utf-8")
    (cookies_dir / "tiktok_session-beta.json").write_text("{}", encoding="utf-8")

    provider = TikTokRequestsUploaderProvider(
        TikTokRequestsUploaderProfile(
            repo_path=str(repo),
            python_binary="python3",
            username="alpha",
        )
    )

    status = provider.connection_status()

    assert status["status"] == "ready"
    assert status["saved_sessions"] == ["alpha", "beta"]
