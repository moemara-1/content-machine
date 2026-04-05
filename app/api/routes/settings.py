from __future__ import annotations

import json
import os
from pathlib import Path
import shutil

from fastapi import APIRouter, HTTPException

from app.api import deps
from app.api.schemas import StartTikTokUploaderLoginRequest, UpdateGeminiConnectionRequest, UpdateOpenAIConnectionRequest
from app.config.settings import codex_chatgpt_status
from app.providers.gemini_text import (
    GeminiTextProvider,
    disconnect_gemini_local,
    gemini_connection_status,
    save_gemini_client_secret,
)
from app.providers.tiktok_requests_uploader import TikTokRequestsUploaderProvider

router = APIRouter(tags=["settings"])


def _openai_connection_status() -> dict[str, object]:
    settings = deps.settings()
    codex_status = codex_chatgpt_status()
    codex_binary_available = bool(Path(settings.codex_binary).exists() or shutil.which(settings.codex_binary))

    if os.getenv("OPENAI_API_KEY"):
        source = "environment"
        connected = True
    else:
        auth_path = Path.home() / ".codex" / "auth.json"
        source = "none"
        connected = False
        try:
            payload = json.loads(auth_path.read_text(encoding="utf-8"))
            auth_key = payload.get("OPENAI_API_KEY") if isinstance(payload, dict) else None
            if isinstance(auth_key, str) and auth_key.strip():
                source = "codex_auth"
                connected = True
        except (FileNotFoundError, OSError, json.JSONDecodeError):
            pass

        if not connected:
            try:
                local_key = settings.openai_local_secret_path.read_text(encoding="utf-8").strip()
            except (FileNotFoundError, OSError):
                local_key = ""
            if local_key:
                source = "workspace_secret"
                connected = True

    return {
        "connected": connected,
        "source": source,
        "model": settings.openai_script_model,
        "can_disconnect_locally": source == "workspace_secret",
        "local_secret_path": str(settings.openai_local_secret_path),
        "codex_chatgpt_logged_in": bool(codex_status["chatgpt_logged_in"]),
        "codex_chatgpt_generated_api_key": bool(codex_status["generated_api_key"]),
        "codex_chatgpt_provider_available": bool(codex_status["chatgpt_logged_in"]) and codex_binary_available,
        "codex_auth_mode": codex_status["auth_mode"],
    }


@router.get("/settings/integrations/openai")
def get_openai_connection():
    return _openai_connection_status()


@router.post("/settings/integrations/openai")
def connect_openai(request: UpdateOpenAIConnectionRequest):
    settings = deps.settings()
    target = settings.openai_local_secret_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(request.api_key.strip(), encoding="utf-8")
    try:
        target.chmod(0o600)
    except OSError:
        pass
    deps.clear_runtime_caches()
    return _openai_connection_status()


@router.delete("/settings/integrations/openai")
def disconnect_openai():
    settings = deps.settings()
    target = settings.openai_local_secret_path
    try:
        target.unlink()
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="No local OpenAI connection is saved.") from None
    deps.clear_runtime_caches()
    return _openai_connection_status()


def _gemini_text_provider() -> GeminiTextProvider:
    try:
        provider = deps.provider_registry().get_script_provider("gemini_text")
    except KeyError as exc:  # pragma: no cover - registry always exposes the provider
        raise HTTPException(status_code=404, detail="Gemini text provider is not configured.") from exc
    if not isinstance(provider, GeminiTextProvider):
        raise HTTPException(status_code=400, detail="Gemini text provider is unavailable.")
    return provider


@router.get("/settings/integrations/gemini")
def get_gemini_connection():
    return gemini_connection_status(_gemini_text_provider().profile)


@router.post("/settings/integrations/gemini/client-secret")
def save_gemini_connection(request: UpdateGeminiConnectionRequest):
    if not request.client_secret_path and not request.client_secret_json:
        raise HTTPException(status_code=400, detail="Provide a client_secret_path or client_secret_json.")
    provider = _gemini_text_provider()
    try:
        save_gemini_client_secret(
            provider.profile,
            raw_json=request.client_secret_json,
            source_path=request.client_secret_path,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    deps.clear_runtime_caches()
    return gemini_connection_status(_gemini_text_provider().profile)


@router.post("/settings/integrations/gemini/login")
def start_gemini_login():
    provider = _gemini_text_provider()
    status = provider.start_login_session()
    if status.get("status") == "client_secret_required":
        raise HTTPException(status_code=400, detail=status.get("error") or "Gemini OAuth client secret is required.")
    return status


@router.delete("/settings/integrations/gemini")
def disconnect_gemini():
    status = disconnect_gemini_local(_gemini_text_provider().profile)
    deps.clear_runtime_caches()
    return status


def _tiktok_uploader_provider() -> TikTokRequestsUploaderProvider:
    try:
        provider = deps.provider_registry().get_publishing_provider("tiktok_requests_uploader")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="TikTok uploader provider is not configured.") from exc
    if not isinstance(provider, TikTokRequestsUploaderProvider):
        raise HTTPException(status_code=400, detail="TikTok uploader provider is unavailable.")
    return provider


@router.get("/settings/integrations/tiktok-uploader")
def get_tiktok_uploader_status():
    return _tiktok_uploader_provider().connection_status()


@router.post("/settings/integrations/tiktok-uploader/login")
def start_tiktok_uploader_login(payload: StartTikTokUploaderLoginRequest | None = None):
    status = _tiktok_uploader_provider().start_login_session(payload.username if payload else None)
    if status.get("status") == "not_configured":
        raise HTTPException(status_code=400, detail=status.get("error") or "TikTok uploader is not configured.")
    return status
