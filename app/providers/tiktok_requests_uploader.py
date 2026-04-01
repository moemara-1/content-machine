from __future__ import annotations

import os
import platform
import shlex
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.models.jobs import PublishJob
from app.providers.base import PublishingProvider


def _slug(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in {"-", "_", "."} else "_" for ch in value).strip("._-")
    return cleaned or "upload"


@dataclass(frozen=True)
class TikTokRequestsUploaderProfile:
    repo_path: str
    python_binary: str = "python3"
    cli_path: str | None = None
    username: str | None = None
    videos_dir: str | None = None
    cookies_dir: str | None = None
    timeout_seconds: int = 900


class TikTokRequestsUploaderProvider(PublishingProvider):
    name = "tiktok_requests_uploader"

    def __init__(self, profile: TikTokRequestsUploaderProfile) -> None:
        self.profile = profile

    def initiate_upload(self, publish_job: PublishJob, asset_path: str) -> dict[str, Any]:
        validation_error = self._validate_configuration()
        if validation_error:
            return {
                "status": "uploader_not_configured",
                "provider": self.name,
                "error": validation_error,
                "manual_review_required": True,
            }

        upload_options = self._effective_upload_options(publish_job)
        username = str(upload_options.get("account_alias") or self.profile.username or "").strip()
        cookie_check = self._find_cookie_session(username)
        if not cookie_check:
            cli_path = self._cli_path()
            return {
                "status": "uploader_login_required",
                "provider": self.name,
                "error": f"No saved TikTok session found for user '{username}'.",
                "login_hint": f"{self.profile.python_binary} {cli_path} login -n {username}",
                "manual_review_required": True,
                "upload_options": upload_options,
            }

        option_error = self._validate_upload_options(upload_options, publish_job.scheduled_at)
        if option_error:
            return {
                "status": "uploader_invalid_options",
                "provider": self.name,
                "error": option_error,
                "manual_review_required": True,
                "upload_options": upload_options,
            }

        staged_asset = self._stage_video(asset_path, publish_job.publish_job_id)
        command = self._build_upload_command(
            username=username,
            staged_asset=staged_asset,
            caption=publish_job.caption,
            scheduled_at=publish_job.scheduled_at,
            upload_options=upload_options,
        )

        try:
            completed = subprocess.run(
                command,
                cwd=str(Path(self.profile.repo_path).expanduser()),
                capture_output=True,
                text=True,
                timeout=self.profile.timeout_seconds,
                check=False,
                env=self._command_env(),
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "status": "uploader_timeout",
                "provider": self.name,
                "error": str(exc),
                "manual_review_required": True,
                "staged_asset_path": str(staged_asset),
                "upload_options": upload_options,
            }

        stdout = completed.stdout.strip()
        stderr = completed.stderr.strip()
        if completed.returncode != 0:
            return {
                "status": "uploader_failed",
                "provider": self.name,
                "error": stderr or stdout or f"Uploader exited with code {completed.returncode}.",
                "manual_review_required": True,
                "staged_asset_path": str(staged_asset),
                "command": command,
                "upload_options": upload_options,
            }

        scheduled = publish_job.scheduled_at is not None and publish_job.scheduled_at > datetime.now(timezone.utc)
        provider_status = "scheduled" if scheduled else "posted"
        return {
            "status": provider_status,
            "provider": self.name,
            "external_id": f"tiktok_uploader_{publish_job.publish_job_id}",
            "staged_asset_path": str(staged_asset),
            "command": command,
            "stdout": stdout,
            "stderr": stderr,
            "uploader_mode": "requests_cli",
            "upload_options": upload_options,
        }

    def check_status(self, publish_job: PublishJob) -> dict[str, Any]:
        if publish_job.published_at:
            return {"status": "posted", "provider": self.name}
        if publish_job.scheduled_at and publish_job.scheduled_at > datetime.now(timezone.utc):
            return {"status": "scheduled", "provider": self.name}
        if publish_job.external_id:
            return {"status": "posted", "provider": self.name}
        return {
            "status": "pending_review",
            "provider": self.name,
            "manual_review_required": True,
        }

    def connection_status(self) -> dict[str, Any]:
        validation_error = self._validate_configuration()
        username = self.profile.username or ""
        cookie_path = self._find_cookie_session(username) if username else None
        status = "ready" if cookie_path else "login_required"
        if validation_error:
            status = "not_configured"
        saved_sessions = self._list_saved_sessions()
        return {
            "provider": self.name,
            "status": status,
            "configured": validation_error is None,
            "error": validation_error,
            "username": username,
            "saved_sessions": saved_sessions,
            "repo_path": str(Path(self.profile.repo_path).expanduser()),
            "videos_dir": str(self._videos_dir()),
            "cookies_dir": str(self._cookies_dir()),
            "has_saved_session": cookie_path is not None,
            "cookie_path": str(cookie_path) if cookie_path else None,
            "login_hint": " ".join(self._build_login_command(username)) if username else None,
        }

    def start_login_session(self, username_override: str | None = None) -> dict[str, Any]:
        validation_error = self._validate_configuration()
        if validation_error:
            return {
                "provider": self.name,
                "status": "not_configured",
                "error": validation_error,
            }
        username = (username_override or self.profile.username or "").strip()
        command = self._build_login_command(username)
        launch = self._launch_login_command(command)
        return {
            "provider": self.name,
            "status": "login_started",
            "username": username,
            "pid": launch.get("pid"),
            "launch_mode": launch.get("launch_mode"),
            "launcher_path": launch.get("launcher_path"),
            "login_hint": " ".join(command),
        }

    def _validate_configuration(self) -> str | None:
        repo_path = Path(self.profile.repo_path).expanduser()
        if not repo_path.exists():
            return f"TikTok uploader repo not found at {repo_path}."
        cli_path = self._cli_path()
        if not cli_path.exists():
            return f"TikTok uploader CLI not found at {cli_path}."
        if not self.profile.username:
            return "TIKTOK_UPLOADER_USERNAME is not configured."
        if shutil.which(self.profile.python_binary) is None and not Path(self.profile.python_binary).exists():
            return f"TikTok uploader python binary not found: {self.profile.python_binary}."
        videos_dir = self._videos_dir()
        videos_dir.mkdir(parents=True, exist_ok=True)
        cookies_dir = self._cookies_dir()
        cookies_dir.mkdir(parents=True, exist_ok=True)
        return None

    def _cli_path(self) -> Path:
        if self.profile.cli_path:
            cli_path = Path(self.profile.cli_path).expanduser()
            if cli_path.is_absolute():
                return cli_path
            return Path(self.profile.repo_path).expanduser() / cli_path
        return Path(self.profile.repo_path).expanduser() / "cli.py"

    def _videos_dir(self) -> Path:
        if self.profile.videos_dir:
            path = Path(self.profile.videos_dir).expanduser()
            return path if path.is_absolute() else Path(self.profile.repo_path).expanduser() / path
        return Path(self.profile.repo_path).expanduser() / "VideosDirPath"

    def _cookies_dir(self) -> Path:
        if self.profile.cookies_dir:
            path = Path(self.profile.cookies_dir).expanduser()
            return path if path.is_absolute() else Path(self.profile.repo_path).expanduser() / path
        return Path(self.profile.repo_path).expanduser() / "CookiesDir"

    def _find_cookie_session(self, username: str) -> Path | None:
        prefix = f"tiktok_session-{username}"
        for candidate in self._cookies_dir().glob(f"{prefix}*"):
            if candidate.is_file():
                return candidate
        return None

    def _list_saved_sessions(self) -> list[str]:
        sessions: list[str] = []
        for candidate in sorted(self._cookies_dir().glob("tiktok_session-*")):
            if not candidate.is_file():
                continue
            name = candidate.name.removeprefix("tiktok_session-")
            if name.endswith(".cookie"):
                name = name[:-7]
            if name.endswith(".json"):
                name = name[:-5]
            if name and name not in sessions:
                sessions.append(name)
        if self.profile.username and self.profile.username not in sessions:
            sessions.insert(0, self.profile.username)
        return sessions

    def _stage_video(self, asset_path: str, publish_job_id: str) -> Path:
        source = Path(asset_path)
        suffix = source.suffix or ".mp4"
        staged_name = f"{_slug(publish_job_id)}{suffix}"
        destination = self._videos_dir() / staged_name
        if source.resolve() != destination.resolve():
            shutil.copy2(source, destination)
        return destination

    def _build_upload_command(
        self,
        *,
        username: str,
        staged_asset: Path,
        caption: str,
        scheduled_at: datetime | None,
        upload_options: dict[str, Any],
    ) -> list[str]:
        command = [
            self.profile.python_binary,
            str(self._cli_path()),
            "upload",
            "--users",
            username,
            "-v",
            staged_asset.name,
            "-t",
            caption[:2200],
            "-ct",
            self._int_flag(upload_options.get("allow_comment"), default=1),
            "-d",
            self._int_flag(upload_options.get("allow_duet"), default=0),
            "-st",
            self._int_flag(upload_options.get("allow_stitch"), default=0),
            "-vi",
            self._visibility_flag(upload_options.get("visibility")),
            "-bo",
            self._int_flag(upload_options.get("brand_organic"), default=0),
            "-bc",
            self._int_flag(upload_options.get("branded_content"), default=0),
            "-ai",
            self._int_flag(upload_options.get("ai_label"), default=0),
        ]
        schedule_seconds = self._schedule_seconds(scheduled_at)
        if schedule_seconds:
            command.extend(["--schedule", str(schedule_seconds)])
        proxy = str(upload_options.get("proxy") or "").strip()
        if proxy:
            command.extend(["--proxy", proxy])
        return command

    def _build_login_command(self, username: str) -> list[str]:
        return [
            self.profile.python_binary,
            str(self._cli_path()),
            "login",
            "-n",
            username,
        ]

    def _launch_login_command(self, command: list[str]) -> dict[str, Any]:
        cwd = str(Path(self.profile.repo_path).expanduser())
        env = self._command_env()
        if platform.system() == "Darwin":
            terminal_command = f"cd {shlex.quote(cwd)} && " + " ".join(shlex.quote(part) for part in command)
            launcher = self._write_login_launcher(terminal_command, env)
            script = ["open", str(launcher)]
            process = subprocess.Popen(
                script,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return {
                "pid": process.pid,
                "launch_mode": "terminal",
                "launcher_path": str(launcher),
            }

        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return {"pid": process.pid, "launch_mode": "background"}

    def _write_login_launcher(self, terminal_command: str, env: dict[str, str]) -> Path:
        launcher_dir = Path(tempfile.gettempdir()) / "short_form_content_engine"
        launcher_dir.mkdir(parents=True, exist_ok=True)
        launcher_path = launcher_dir / "tiktok_uploader_login.command"
        export_lines = []
        for key in ("PYTHONUNBUFFERED", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
            value = env.get(key)
            if value:
                export_lines.append(f"export {key}={shlex.quote(value)}")
        launcher_path.write_text(
            "\n".join(
                [
                    "#!/bin/zsh",
                    "set -e",
                    *export_lines,
                    terminal_command,
                    "exit_code=$?",
                    'echo ""',
                    'if [ "$exit_code" -eq 0 ]; then',
                    '  echo "TikTok login command finished. You can close this window."',
                    "else",
                    '  echo "TikTok login failed with status $exit_code."',
                    "fi",
                    'echo "Press Return to close..."',
                    "read -r _",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        launcher_path.chmod(0o700)
        return launcher_path

    def _schedule_seconds(self, scheduled_at: datetime | None) -> int:
        if not scheduled_at:
            return 0
        target = scheduled_at if scheduled_at.tzinfo else scheduled_at.replace(tzinfo=timezone.utc)
        delta = int((target - datetime.now(timezone.utc)).total_seconds())
        return max(delta, 0)

    def _effective_upload_options(self, publish_job: PublishJob) -> dict[str, Any]:
        options = publish_job.metadata.get("upload_options")
        if isinstance(options, dict):
            return dict(options)
        return {}

    def _validate_upload_options(self, upload_options: dict[str, Any], scheduled_at: datetime | None) -> str | None:
        schedule_seconds = self._schedule_seconds(scheduled_at)
        visibility = str(upload_options.get("visibility") or "public").strip().lower()
        if schedule_seconds and (schedule_seconds > 864000 or schedule_seconds < 900):
            return "TikTok scheduling must be between 20 minutes and 10 days from now."
        if schedule_seconds and visibility == "private":
            return "Private visibility cannot be used with a scheduled TikTok post."
        return None

    def _int_flag(self, value: Any, *, default: int) -> str:
        if value is None:
            return str(default)
        return "1" if bool(value) else "0"

    def _visibility_flag(self, value: Any) -> str:
        return "1" if str(value or "public").strip().lower() == "private" else "0"

    def _command_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env.setdefault("PYTHONUNBUFFERED", "1")
        cert_bundle = self._resolve_cert_bundle()
        if cert_bundle:
            env.setdefault("SSL_CERT_FILE", cert_bundle)
            env.setdefault("REQUESTS_CA_BUNDLE", cert_bundle)
            env.setdefault("CURL_CA_BUNDLE", cert_bundle)
        return env

    def _resolve_cert_bundle(self) -> str | None:
        try:
            completed = subprocess.run(
                [
                    self.profile.python_binary,
                    "-c",
                    "import certifi; print(certifi.where())",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None

        if completed.returncode != 0:
            return None
        path = completed.stdout.strip()
        if path and Path(path).exists():
            return path
        return None
