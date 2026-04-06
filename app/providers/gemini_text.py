from __future__ import annotations

from dataclasses import dataclass
import json
import os
import platform
import configparser
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from app.models.episode import Episode, EpisodeIdea
from app.models.project import ContentProject
from app.models.show import Character
from app.providers.ai_text_common import (
    build_character_blueprint_prompt,
    build_clip_candidate_selection_prompt,
    build_episode_packet_prompt,
    build_idea_text_prompt,
    build_publish_caption_prompt,
    build_remix_caption_prompt,
    normalize_character_blueprints,
    normalize_clip_candidate_selection,
    normalize_episode_packet,
    normalize_idea_payload,
    normalize_publish_caption,
    normalize_remix_caption,
    parse_json_response,
    serialize_character,
)
from app.providers.base import ScriptGenerationProvider

GEMINI_OAUTH_SCOPES = (
    "https://www.googleapis.com/auth/cloud-platform",
)


@dataclass(frozen=True)
class GeminiTextProfile:
    client_secret_path: Path
    token_path: Path
    model: str
    idea_model: str | None = None
    script_model: str | None = None
    publish_model: str | None = None
    gcloud_config_dir: Path = Path(".secrets/gcloud")
    gcp_project: str | None = None
    location: str = "global"
    timeout_seconds: int = 60
    python_binary: str = "python3"
    login_entrypoint: str = ""
    gcloud_binary: str = "gcloud"


class GeminiTextProvider(ScriptGenerationProvider):
    name = "gemini_text"

    def __init__(self, profile: GeminiTextProfile) -> None:
        self.profile = profile

    def generate_idea_text(
        self,
        project: ContentProject,
        idea: EpisodeIdea,
        context: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        parsed = self._generate_json(
            system_instruction=self._idea_instructions(),
            prompt=build_idea_text_prompt(project, idea, context),
            model_name=self.profile.idea_model or self.profile.model,
        )
        return normalize_idea_payload(parsed, fallback=idea)

    def generate_character_blueprints(
        self,
        project: ContentProject,
        *,
        count: int,
        context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        parsed = self._generate_json(
            system_instruction=self._character_instructions(),
            prompt=build_character_blueprint_prompt(project, count=count, context=context),
            model_name=self.profile.idea_model or self.profile.model,
        )
        return normalize_character_blueprints(parsed, fallback_count=count)

    def generate_script(self, project: ContentProject, idea: EpisodeIdea, context: dict[str, Any]) -> dict[str, Any]:
        character_payload = [
            serialize_character(character)
            for character in context.get("characters", [])
            if isinstance(character, Character)
        ]
        prompt_context = {
            "beat_count": int(context.get("beat_count") or 4),
            "visual_mode": context.get("visual_mode"),
            "visual_style": context.get("visual_style"),
            "visual_pipeline": context.get("visual_pipeline"),
            "fallback_cta": context.get("fallback_cta"),
            "fallback_hashtags": context.get("fallback_hashtags"),
        }
        parsed = self._generate_json(
            system_instruction=self._script_instructions(),
            prompt=build_episode_packet_prompt(project, idea, prompt_context, character_payload=character_payload),
            model_name=self.profile.script_model or self.profile.model,
        )
        fallback_subtitles = context.get("fallback_subtitles") or []
        if not isinstance(fallback_subtitles, list):
            fallback_subtitles = []
        fallback_cta = str(context.get("fallback_cta") or "").strip()
        fallback_hashtags = context.get("fallback_hashtags") or []
        if not isinstance(fallback_hashtags, list):
            fallback_hashtags = []
        return normalize_episode_packet(
            parsed,
            fallback_subtitles=[str(item).strip() for item in fallback_subtitles if isinstance(item, str) and str(item).strip()],
            fallback_cta=fallback_cta,
            fallback_hashtags=[str(item).strip() for item in fallback_hashtags if isinstance(item, str) and str(item).strip()],
        )

    def generate_publish_caption(self, episode: Episode, context: dict[str, Any] | None = None) -> str:
        context = context or {}
        if caption_override := context.get("caption_override"):
            return str(caption_override)
        parsed = self._generate_json(
            system_instruction=self._publish_instructions(),
            prompt=build_publish_caption_prompt(episode, context),
            model_name=self.profile.publish_model or self.profile.model,
        )
        fallback_caption = super().generate_publish_caption(episode, context)
        return normalize_publish_caption(parsed, fallback_caption=fallback_caption)

    def generate_remix_caption(
        self,
        project: ContentProject | None,
        source: Any,
        candidate: Any,
        context: dict[str, Any] | None = None,
    ) -> str:
        context = context or {}
        if caption_override := context.get("caption_override"):
            return str(caption_override)
        parsed = self._generate_json(
            system_instruction=self._remix_caption_instructions(),
            prompt=build_remix_caption_prompt(project, source, candidate, context),
            model_name=self.profile.publish_model or self.profile.model,
        )
        fallback_caption = super().generate_remix_caption(project, source, candidate, context)
        return normalize_remix_caption(parsed, fallback_caption=fallback_caption)

    def select_viral_clip_candidates(
        self,
        project: ContentProject,
        source: Any,
        candidates: list[dict[str, Any]],
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        candidate_map = {
            str(candidate.get("candidate_id")): candidate
            for candidate in candidates
            if isinstance(candidate, dict) and candidate.get("candidate_id")
        }
        if not candidate_map:
            return None
        parsed = self._generate_json(
            system_instruction=self._clip_selection_instructions(),
            prompt=build_clip_candidate_selection_prompt(project, source, list(candidate_map.values()), context),
            model_name=self.profile.script_model or self.profile.model,
        )
        return normalize_clip_candidate_selection(
            parsed,
            available_candidates=candidate_map,
            preferred_clip_count=int((context or {}).get("preferred_clip_count") or len(candidate_map)),
        )

    def connection_status(self) -> dict[str, object]:
        return gemini_connection_status(self.profile)

    def start_login_session(self) -> dict[str, object]:
        return start_gemini_login_session(self.profile)

    def _generate_json(self, *, system_instruction: str, prompt: str, model_name: str) -> dict[str, Any]:
        creds = load_gemini_credentials(self.profile)
        project_id = resolve_gcp_project(self.profile, creds_project=getattr(creds, "quota_project_id", None))
        access_token = ensure_access_token(creds)
        try:
            import httpx
        except ImportError as exc:  # pragma: no cover - dependency managed in project
            raise RuntimeError("httpx is required for Gemini text generation.") from exc

        endpoint = (
            "https://aiplatform.googleapis.com/v1/projects/"
            f"{project_id}/locations/{self.profile.location}/publishers/google/models/{model_name}:generateContent"
        )
        payload = {
            "systemInstruction": {"role": "system", "parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.8,
            },
        }
        response = httpx.post(
            endpoint,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self.profile.timeout_seconds,
        )
        try:
            response.raise_for_status()
        except Exception as exc:
            error_detail = _extract_google_error(response)
            raise RuntimeError(
                f"Gemini Vertex request failed. {error_detail or str(exc)}"
            ) from exc

        data = response.json()
        text = _extract_vertex_text(data)
        if not text:
            raise RuntimeError("Gemini returned no readable text output.")
        return parse_json_response(text)

    def _idea_instructions(self) -> str:
        return (
            "You rewrite seed episode ideas for a short-form content engine. "
            "Return JSON only. "
            "Make the title, premise, and hook feel specific, emotionally readable, and native to short-form video."
        )

    def _character_instructions(self) -> str:
        return (
            "You design a stable recurring cast for short-form video projects. "
            "Return JSON only. "
            "Create original reusable character blueprints that match the project brief, are easy to recognize on mobile, and feel distinct from each other."
        )

    def _script_instructions(self) -> str:
        return (
            "You write short-form episode scripts and support text for a content engine. "
            "Return JSON only. "
            "Generate dialogue, narrator lines when appropriate, animation notes, subtitle lines, a CTA, and hashtags. "
            "Keep the copy original, short-form readable, and specific to the supplied project and idea."
        )

    def _publish_instructions(self) -> str:
        return (
            "You write short-form social video captions. "
            "Return JSON only. "
            "Create a concise creator-native publish caption that preserves the episode hook and invites comments."
        )

    def _remix_caption_instructions(self) -> str:
        return (
            "You write short-form publish captions for remixed long-form video clips. "
            "Return JSON only. "
            "Keep consecutive story parts labeled clearly when the context says they are sequential uploads. "
            "Do not mention part numbers for standalone viral clips. "
            "Write clean creator-native copy that removes transcript repetition and feels ready to post."
        )

    def _clip_selection_instructions(self) -> str:
        return (
            "You are an editorial intelligence layer for short-form vertical clip selection. "
            "Return JSON only. "
            "Choose the candidates most likely to perform as viral-ready clips. "
            "Prefer openings with fast curiosity, self-contained context, a clean payoff, emotional readability, and transcript moments that subtitle well on mobile."
        )


def load_gemini_credentials(profile: GeminiTextProfile):
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
    except ImportError as exc:  # pragma: no cover - depends on local env
        raise RuntimeError(
            "Gemini OAuth support is not installed. Install google-auth and google-auth-oauthlib first."
        ) from exc

    for path in _credential_candidates(profile):
        if not path.exists():
            continue
        creds = Credentials.from_authorized_user_file(str(path), scopes=list(GEMINI_OAUTH_SCOPES))
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            path.write_text(creds.to_json(), encoding="utf-8")
            try:
                path.chmod(0o600)
            except OSError:
                pass
        if creds.valid:
            return creds

    raise RuntimeError(
        "Gemini is not connected yet. Sign in with Google in Settings to create local application default credentials."
    )


def gemini_connection_status(profile: GeminiTextProfile) -> dict[str, object]:
    client_secret_path = profile.client_secret_path.expanduser()
    token_path = profile.token_path.expanduser()
    adc_path = _gcloud_adc_path(profile)
    client_secret_saved = client_secret_path.exists()
    token_saved = token_path.exists()
    adc_saved = adc_path.exists()
    gcloud_available = shutil.which(profile.gcloud_binary) is not None or Path(profile.gcloud_binary).expanduser().exists()
    connected = False
    error: str | None = None
    source = "none"
    project_id = None
    try:
        if token_saved or adc_saved or gcloud_available:
            creds = load_gemini_credentials(profile)
            project_id = resolve_gcp_project(profile, creds_project=getattr(creds, "quota_project_id", None))
            connected = True
            source = "workspace_oauth" if token_saved else "gcloud_adc"
    except Exception as exc:  # pragma: no cover - depends on runtime oauth state
        error = str(exc)

    return {
        "connected": connected,
        "source": source if connected else "none",
        "model": profile.model,
        "idea_model": profile.idea_model or profile.model,
        "script_model": profile.script_model or profile.model,
        "publish_model": profile.publish_model or profile.model,
        "client_secret_saved": client_secret_saved,
        "token_saved": token_saved,
        "adc_saved": adc_saved,
        "gcloud_available": gcloud_available,
        "ready_for_login": client_secret_saved or gcloud_available,
        "project_id": project_id,
        "location": profile.location,
        "can_disconnect_locally": client_secret_saved or token_saved,
        "client_secret_path": str(client_secret_path),
        "token_path": str(token_path),
        "adc_path": str(adc_path),
        "error": error,
        "preferred": True,
    }


def save_gemini_client_secret(
    profile: GeminiTextProfile,
    *,
    raw_json: str | None = None,
    source_path: str | None = None,
) -> Path:
    if not raw_json and not source_path:
        raise ValueError("Either raw_json or source_path is required.")
    target = profile.client_secret_path.expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    if raw_json:
        target.write_text(raw_json.strip(), encoding="utf-8")
    else:
        source = Path(str(source_path)).expanduser()
        target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    try:
        json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("Gemini OAuth client secret must be valid JSON.") from exc
    try:
        target.chmod(0o600)
    except OSError:
        pass
    return target


def disconnect_gemini_local(profile: GeminiTextProfile) -> dict[str, object]:
    token_path = profile.token_path.expanduser()
    try:
        token_path.unlink()
    except FileNotFoundError:
        pass
    try:
        _gcloud_adc_path(profile).unlink()
    except FileNotFoundError:
        pass
    return gemini_connection_status(profile)


def start_gemini_login_session(profile: GeminiTextProfile) -> dict[str, object]:
    client_secret_path = profile.client_secret_path.expanduser()
    gcloud_path = _resolve_binary(profile.gcloud_binary)
    if gcloud_path:
        command = [
            gcloud_path,
            "auth",
            "application-default",
            "login",
            "--scopes",
            ",".join(GEMINI_OAUTH_SCOPES),
        ]
        launch = _launch_login_command(command, cwd=str(Path.home()), env=_command_env(profile))
        return {
            "status": "login_started",
            "auth_mode": "gcloud_adc",
            "launch_mode": launch.get("launch_mode"),
            "launcher_path": launch.get("launcher_path"),
            "pid": launch.get("pid"),
            "login_hint": " ".join(command),
        }

    if not client_secret_path.exists():
        return {
            "status": "client_secret_required",
            "error": "Install gcloud or save a Google OAuth desktop client JSON before starting Gemini login.",
        }
    command = [
        profile.python_binary,
        profile.login_entrypoint,
        "--client-secret",
        str(client_secret_path),
        "--token",
        str(profile.token_path.expanduser()),
    ]
    launch = _launch_login_command(command, cwd=str(Path(profile.login_entrypoint).resolve().parents[2]), env=_command_env(profile))
    return {
        "status": "login_started",
        "auth_mode": "workspace_oauth",
        "launch_mode": launch.get("launch_mode"),
        "launcher_path": launch.get("launcher_path"),
        "pid": launch.get("pid"),
        "login_hint": " ".join(command),
    }


def _launch_login_command(command: list[str], *, cwd: str, env: dict[str, str]) -> dict[str, Any]:
    if platform.system() == "Darwin":
        terminal_command = f"cd {shlex.quote(cwd)} && " + " ".join(shlex.quote(part) for part in command)
        launcher = _write_login_launcher(terminal_command, env)
        process = subprocess.Popen(
            ["open", str(launcher)],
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
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env=env,
    )
    return {
        "pid": process.pid,
        "launch_mode": "background_process",
        "launcher_path": None,
    }


def _write_login_launcher(terminal_command: str, env: dict[str, str]) -> Path:
    launcher_dir = Path(tempfile.gettempdir()) / "short_form_content_engine"
    launcher_dir.mkdir(parents=True, exist_ok=True)
    launcher_path = launcher_dir / "gemini_oauth_login.command"
    exports = "\n".join(
        f"export {key}={shlex.quote(value)}"
        for key, value in sorted(env.items())
        if key in {"PATH", "HOME", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CLOUDSDK_CONFIG"}
    )
    launcher_path.write_text(
        "\n".join(
            [
                "#!/bin/zsh",
                "set -e",
                exports,
                terminal_command,
                "exit_code=$?",
                'echo ""',
                'echo "Gemini OAuth login finished. You can close this window."',
                "read -k 1",
                "exit $exit_code",
            ]
        ),
        encoding="utf-8",
    )
    launcher_path.chmod(0o700)
    return launcher_path


def _command_env(profile: GeminiTextProfile | None = None) -> dict[str, str]:
    env = dict(os.environ)
    try:
        import certifi

        ca_bundle = certifi.where()
    except Exception:  # pragma: no cover - optional dependency
        ca_bundle = None
    if ca_bundle:
        env["SSL_CERT_FILE"] = ca_bundle
        env["REQUESTS_CA_BUNDLE"] = ca_bundle
    if profile is not None:
        config_dir = profile.gcloud_config_dir.expanduser()
        config_dir.mkdir(parents=True, exist_ok=True)
        env["CLOUDSDK_CONFIG"] = str(config_dir)
    return env


def default_project_python() -> str:
    local_python = Path(__file__).resolve().parents[2] / ".venv" / "bin" / "python"
    if local_python.exists():
        return str(local_python)
    return sys.executable or "python3"


def _resolve_binary(binary_name: str) -> str | None:
    expanded = Path(binary_name).expanduser()
    if expanded.exists():
        return str(expanded)
    resolved = shutil.which(binary_name)
    return resolved


def _gcloud_adc_path(profile: GeminiTextProfile) -> Path:
    return profile.gcloud_config_dir.expanduser() / "application_default_credentials.json"


def _credential_candidates(profile: GeminiTextProfile) -> list[Path]:
    return [profile.token_path.expanduser(), _gcloud_adc_path(profile)]


def ensure_access_token(creds) -> str:
    try:
        from google.auth.transport.requests import Request
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("google-auth is required for Gemini OAuth support.") from exc
    if not getattr(creds, "valid", False) or getattr(creds, "expired", False):
        creds.refresh(Request())
    token = getattr(creds, "token", None)
    if not token:
        raise RuntimeError("Gemini credentials did not yield an access token.")
    return token


def resolve_gcp_project(profile: GeminiTextProfile, *, creds_project: str | None = None) -> str:
    if profile.gcp_project:
        return profile.gcp_project
    for candidate in (
        os.getenv("GOOGLE_CLOUD_PROJECT"),
        os.getenv("GCLOUD_PROJECT"),
        creds_project,
        _project_from_gcloud_config(profile.gcloud_config_dir.expanduser()),
    ):
        if candidate and str(candidate).strip():
            return str(candidate).strip()
    raise RuntimeError(
        "Gemini OAuth is connected, but no Google Cloud project is configured. "
        "Set GEMINI_GCP_PROJECT or run `gcloud config set project YOUR_PROJECT_ID` for this workspace."
    )


def _project_from_gcloud_config(config_dir: Path) -> str | None:
    active_config_path = config_dir / "active_config"
    active_name = "default"
    try:
        value = active_config_path.read_text(encoding="utf-8").strip()
        if value:
            active_name = value
    except FileNotFoundError:
        pass
    config_path = config_dir / "configurations" / f"config_{active_name}"
    parser = configparser.ConfigParser()
    try:
        parser.read(config_path, encoding="utf-8")
    except OSError:
        return None
    return parser.get("core", "project", fallback=None)


def _extract_vertex_text(payload: dict[str, Any]) -> str:
    candidates = payload.get("candidates")
    if not isinstance(candidates, list):
        return ""
    texts: list[str] = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        content = candidate.get("content")
        if not isinstance(content, dict):
            continue
        parts = content.get("parts")
        if not isinstance(parts, list):
            continue
        for part in parts:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                texts.append(part["text"])
    return "\n".join(texts).strip()


def _extract_google_error(response) -> str:
    try:
        payload = response.json()
    except Exception:
        return response.text.strip()
    error = payload.get("error")
    if isinstance(error, dict):
        message = error.get("message")
        status = error.get("status")
        if message and status:
            return f"{status}: {message}"
        if message:
            return str(message)
    return response.text.strip()
