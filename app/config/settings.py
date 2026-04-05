import os
from functools import lru_cache
import json
from pathlib import Path

from pydantic import ConfigDict, Field

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    HAS_PYDANTIC_SETTINGS = True
except ImportError:  # pragma: no cover - fallback for minimal local environments
    from pydantic import BaseModel as BaseSettings

    SettingsConfigDict = dict
    HAS_PYDANTIC_SETTINGS = False


def _fallback_env_defaults() -> dict[str, object]:
    mapping = {
        "app_name": "APP_NAME",
        "environment": "ENVIRONMENT",
        "api_prefix": "API_PREFIX",
        "data_dir": "DATA_DIR",
        "output_dir": "OUTPUT_DIR",
        "log_level": "LOG_LEVEL",
        "default_script_provider": "DEFAULT_SCRIPT_PROVIDER",
        "default_scoring_provider": "DEFAULT_SCORING_PROVIDER",
        "default_image_provider": "DEFAULT_IMAGE_PROVIDER",
        "default_animation_provider": "DEFAULT_ANIMATION_PROVIDER",
        "default_tts_provider": "DEFAULT_TTS_PROVIDER",
        "default_lipsync_provider": "DEFAULT_LIPSYNC_PROVIDER",
        "default_subtitle_provider": "DEFAULT_SUBTITLE_PROVIDER",
        "default_music_provider": "DEFAULT_MUSIC_PROVIDER",
        "default_publishing_provider": "DEFAULT_PUBLISHING_PROVIDER",
        "enable_tiktok_browser_fallback": "ENABLE_TIKTOK_BROWSER_FALLBACK",
        "n8n_publish_webhook_url": "N8N_PUBLISH_WEBHOOK_URL",
        "n8n_publish_status_webhook_url": "N8N_PUBLISH_STATUS_WEBHOOK_URL",
        "n8n_publish_shared_secret": "N8N_PUBLISH_SHARED_SECRET",
        "n8n_publish_timeout_seconds": "N8N_PUBLISH_TIMEOUT_SECONDS",
        "tiktok_uploader_repo_path": "TIKTOK_UPLOADER_REPO_PATH",
        "tiktok_uploader_python": "TIKTOK_UPLOADER_PYTHON",
        "tiktok_uploader_cli_path": "TIKTOK_UPLOADER_CLI_PATH",
        "tiktok_uploader_username": "TIKTOK_UPLOADER_USERNAME",
        "tiktok_uploader_videos_dir": "TIKTOK_UPLOADER_VIDEOS_DIR",
        "tiktok_uploader_cookies_dir": "TIKTOK_UPLOADER_COOKIES_DIR",
        "tiktok_uploader_timeout_seconds": "TIKTOK_UPLOADER_TIMEOUT_SECONDS",
        "ffmpeg_path": "FFMPEG_PATH",
        "afconvert_path": "AFCONVERT_PATH",
        "blender_path": "BLENDER_PATH",
        "rhubarb_path": "RHUBARB_PATH",
        "replicate_api_token": "REPLICATE_API_TOKEN",
        "openai_api_key": "OPENAI_API_KEY",
        "openai_local_secret_path": "OPENAI_LOCAL_SECRET_PATH",
        "openai_api_base_url": "OPENAI_API_BASE_URL",
        "openai_script_model": "OPENAI_SCRIPT_MODEL",
        "openai_timeout_seconds": "OPENAI_TIMEOUT_SECONDS",
        "codex_binary": "CODEX_BINARY",
        "codex_model": "CODEX_MODEL",
        "codex_timeout_seconds": "CODEX_TIMEOUT_SECONDS",
        "gemini_oauth_client_secret_path": "GEMINI_OAUTH_CLIENT_SECRET_PATH",
        "gemini_oauth_token_path": "GEMINI_OAUTH_TOKEN_PATH",
        "gemini_python_binary": "GEMINI_PYTHON_BINARY",
        "gemini_login_entrypoint": "GEMINI_LOGIN_ENTRYPOINT",
        "gcloud_binary": "GCLOUD_BINARY",
        "gcloud_config_dir": "GCLOUD_CONFIG_DIR",
        "searxng_base_url": "SEARXNG_BASE_URL",
        "searxng_timeout_seconds": "SEARXNG_TIMEOUT_SECONDS",
        "gemini_gcp_project": "GEMINI_GCP_PROJECT",
        "gemini_gcp_location": "GEMINI_GCP_LOCATION",
        "gemini_text_model": "GEMINI_TEXT_MODEL",
        "gemini_idea_model": "GEMINI_IDEA_MODEL",
        "gemini_script_model": "GEMINI_SCRIPT_MODEL",
        "gemini_publish_model": "GEMINI_PUBLISH_MODEL",
        "gemini_timeout_seconds": "GEMINI_TIMEOUT_SECONDS",
        "replicate_api_base_url": "REPLICATE_API_BASE_URL",
        "replicate_image_model": "REPLICATE_IMAGE_MODEL",
        "replicate_video_model": "REPLICATE_VIDEO_MODEL",
        "replicate_video_resolution": "REPLICATE_VIDEO_RESOLUTION",
        "replicate_voice_model": "REPLICATE_VOICE_MODEL",
        "replicate_voice_name": "REPLICATE_VOICE_NAME",
        "replicate_timeout_seconds": "REPLICATE_TIMEOUT_SECONDS",
        "replicate_image_cost_usd": "REPLICATE_IMAGE_COST_USD",
        "replicate_video_cost_per_second_usd": "REPLICATE_VIDEO_COST_PER_SECOND_USD",
        "replicate_voice_cost_per_1k_chars_usd": "REPLICATE_VOICE_COST_PER_1K_CHARS_USD",
        "render_cost_budget_monthly_usd": "RENDER_COST_BUDGET_MONTHLY_USD",
        "hunyuan_binary_name": "HUNYUAN_BINARY_NAME",
        "hunyuan_repo_path": "HUNYUAN_REPO_PATH",
        "hunyuan_entrypoint": "HUNYUAN_ENTRYPOINT",
        "hunyuan_api_base_url": "HUNYUAN_API_BASE_URL",
        "hunyuan_api_host": "HUNYUAN_API_HOST",
        "hunyuan_api_port": "HUNYUAN_API_PORT",
        "hunyuan_model_path": "HUNYUAN_MODEL_PATH",
        "hunyuan_model_subfolder": "HUNYUAN_MODEL_SUBFOLDER",
        "hunyuan_multiview_model_path": "HUNYUAN_MULTIVIEW_MODEL_PATH",
        "hunyuan_multiview_model_subfolder": "HUNYUAN_MULTIVIEW_MODEL_SUBFOLDER",
        "hunyuan_tex_model_path": "HUNYUAN_TEX_MODEL_PATH",
        "hunyuan_device": "HUNYUAN_DEVICE",
        "hunyuan_octree_resolution": "HUNYUAN_OCTREE_RESOLUTION",
        "hunyuan_num_inference_steps": "HUNYUAN_NUM_INFERENCE_STEPS",
        "hunyuan_num_chunks": "HUNYUAN_NUM_CHUNKS",
        "hunyuan_guidance_scale": "HUNYUAN_GUIDANCE_SCALE",
        "hunyuan_seed": "HUNYUAN_SEED",
        "hunyuan_request_timeout_seconds": "HUNYUAN_REQUEST_TIMEOUT_SECONDS",
        "hunyuan_reference_images_dir": "HUNYUAN_REFERENCE_IMAGES_DIR",
        "hunyuan_max_reference_images": "HUNYUAN_MAX_REFERENCE_IMAGES",
        "render_fps": "RENDER_FPS",
        "render_width": "RENDER_WIDTH",
        "render_height": "RENDER_HEIGHT",
        "max_idea_candidates": "MAX_IDEA_CANDIDATES",
        "max_variants_per_experiment": "MAX_VARIANTS_PER_EXPERIMENT",
    }
    return {
        field_name: value
        for field_name, env_name in mapping.items()
        if (value := os.getenv(env_name)) is not None
    }


def _default_ffmpeg_path() -> str:
    local_binary = Path(__file__).resolve().parents[2] / ".tools" / "ffmpeg" / "ffmpeg"
    if local_binary.exists():
        return str(local_binary)
    return "ffmpeg"


def _default_project_python() -> str:
    local_python = Path(__file__).resolve().parents[2] / ".venv" / "bin" / "python"
    if local_python.exists():
        return str(local_python)
    return "python3"


def _default_blender_path() -> str:
    local_binary = (
        Path(__file__).resolve().parents[2]
        / ".tools"
        / "blender"
        / "Blender.app"
        / "Contents"
        / "MacOS"
        / "Blender"
    )
    if local_binary.exists():
        return str(local_binary)
    return "blender"


def _default_rhubarb_path() -> str:
    root = Path(__file__).resolve().parents[2] / ".tools" / "rhubarb"
    for candidate in sorted(root.glob("*/rhubarb")):
        if candidate.exists():
            return str(candidate)
    return "rhubarb"


def _default_hunyuan_repo_path() -> Path:
    workspace_root = Path(__file__).resolve().parents[2]
    vendor_repo = workspace_root / ".vendor" / "Hunyuan3D-2"
    if vendor_repo.exists():
        return vendor_repo
    return workspace_root / ".tools" / "hunyuan"


def _default_hunyuan_entrypoint() -> str:
    return str(Path(__file__).resolve().parents[2] / "app" / "providers" / "hunyuan_generate_character.py")


def _default_hunyuan_reference_images_dir() -> Path:
    return Path(__file__).resolve().parents[2] / ".tools" / "hunyuan" / "reference_images"


def _default_hunyuan_device() -> str:
    return "auto"


def _default_openai_local_secret_path() -> Path:
    return Path(__file__).resolve().parents[2] / ".secrets" / "openai_api_key"


def _default_codex_binary() -> str:
    return "codex"


def _default_gemini_oauth_client_secret_path() -> Path:
    return Path(__file__).resolve().parents[2] / ".secrets" / "gemini_client_secret.json"


def _default_gemini_oauth_token_path() -> Path:
    return Path(__file__).resolve().parents[2] / ".secrets" / "gemini_oauth_token.json"


def _default_gemini_login_entrypoint() -> str:
    return str(Path(__file__).resolve().parents[2] / "app" / "providers" / "gemini_oauth_login.py")


def _default_gcloud_binary() -> str:
    local_binary = Path(__file__).resolve().parents[2] / ".tools" / "google-cloud-sdk" / "bin" / "gcloud"
    if local_binary.exists():
        return str(local_binary)
    return "gcloud"


def _default_gcloud_config_dir() -> Path:
    return Path(__file__).resolve().parents[2] / ".secrets" / "gcloud"


def _default_tiktok_uploader_repo_path() -> Path:
    return Path(__file__).resolve().parents[2] / ".vendor" / "TiktokAutoUploader"


def _read_openai_local_secret(path: Path | None = None) -> str | None:
    target = path or _default_openai_local_secret_path()
    try:
        value = target.read_text(encoding="utf-8").strip()
    except (FileNotFoundError, OSError):
        return None
    return value or None


def _read_codex_auth_payload() -> dict[str, object] | None:
    auth_path = Path.home() / ".codex" / "auth.json"
    try:
        payload = json.loads(auth_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def codex_chatgpt_status() -> dict[str, object]:
    payload = _read_codex_auth_payload() or {}
    auth_mode = str(payload.get("auth_mode") or "").strip() or "none"
    api_key = payload.get("OPENAI_API_KEY")
    tokens = payload.get("tokens")
    chatgpt_logged_in = auth_mode == "chatgpt" and isinstance(tokens, dict) and bool(tokens)
    generated_api_key = isinstance(api_key, str) and bool(api_key.strip())
    return {
        "auth_mode": auth_mode,
        "chatgpt_logged_in": chatgpt_logged_in,
        "generated_api_key": generated_api_key,
    }


def _default_openai_api_key() -> str | None:
    if env_value := os.getenv("OPENAI_API_KEY"):
        return env_value

    payload = _read_codex_auth_payload()
    if payload is None:
        override_path = os.getenv("OPENAI_LOCAL_SECRET_PATH")
        return _read_openai_local_secret(Path(override_path)) if override_path else _read_openai_local_secret()
    api_key = payload.get("OPENAI_API_KEY") if isinstance(payload, dict) else None
    if isinstance(api_key, str) and api_key.strip():
        return api_key.strip()
    override_path = os.getenv("OPENAI_LOCAL_SECRET_PATH")
    return _read_openai_local_secret(Path(override_path)) if override_path else _read_openai_local_secret()


def _default_script_provider() -> str:
    gemini_token_path = os.getenv("GEMINI_OAUTH_TOKEN_PATH")
    candidate = Path(gemini_token_path).expanduser() if gemini_token_path else _default_gemini_oauth_token_path()
    gcloud_config_dir = os.getenv("GCLOUD_CONFIG_DIR")
    adc_candidate = (
        Path(gcloud_config_dir).expanduser() / "application_default_credentials.json"
        if gcloud_config_dir
        else _default_gcloud_config_dir() / "application_default_credentials.json"
    )
    if candidate.exists() or adc_candidate.exists():
        return "gemini_text"
    if codex_chatgpt_status()["chatgpt_logged_in"]:
        return "codex_chatgpt"
    return "openai_script" if _default_openai_api_key() else "template"


class Settings(BaseSettings):
    app_name: str = "Short-Form Content Engine"
    environment: str = "local"
    api_prefix: str = "/api"
    data_dir: Path = Path("./data")
    output_dir: Path = Path("./output")
    log_level: str = "INFO"

    default_script_provider: str = Field(default_factory=_default_script_provider)
    default_scoring_provider: str = "heuristic"
    default_image_provider: str = "replicate_image"
    default_animation_provider: str = "replicate_video"
    default_tts_provider: str = "replicate_voice"
    default_lipsync_provider: str = "cli_lipsync"
    default_subtitle_provider: str = "native_subtitles"
    default_music_provider: str = "stub_music"
    default_publishing_provider: str = "tiktok_n8n_manual"
    enable_tiktok_browser_fallback: bool = False
    n8n_publish_webhook_url: str | None = None
    n8n_publish_status_webhook_url: str | None = None
    n8n_publish_shared_secret: str | None = None
    n8n_publish_timeout_seconds: int = Field(default=20, ge=5, le=300)
    tiktok_uploader_repo_path: Path = Field(default_factory=_default_tiktok_uploader_repo_path)
    tiktok_uploader_python: str = Field(default_factory=_default_project_python)
    tiktok_uploader_cli_path: str | None = None
    tiktok_uploader_username: str | None = None
    tiktok_uploader_videos_dir: Path | None = None
    tiktok_uploader_cookies_dir: Path | None = None
    tiktok_uploader_timeout_seconds: int = Field(default=900, ge=30, le=7200)

    ffmpeg_path: str = Field(default_factory=_default_ffmpeg_path)
    afconvert_path: str = "afconvert"
    blender_path: str = Field(default_factory=_default_blender_path)
    rhubarb_path: str = Field(default_factory=_default_rhubarb_path)
    replicate_api_token: str | None = None
    openai_api_key: str | None = Field(default_factory=_default_openai_api_key)
    openai_local_secret_path: Path = Field(default_factory=_default_openai_local_secret_path)
    openai_api_base_url: str = "https://api.openai.com/v1"
    openai_script_model: str = "gpt-5-mini"
    openai_timeout_seconds: int = Field(default=60, ge=10, le=600)
    codex_binary: str = Field(default_factory=_default_codex_binary)
    codex_model: str | None = None
    codex_timeout_seconds: int = Field(default=180, ge=30, le=1800)
    gemini_oauth_client_secret_path: Path = Field(default_factory=_default_gemini_oauth_client_secret_path)
    gemini_oauth_token_path: Path = Field(default_factory=_default_gemini_oauth_token_path)
    gemini_python_binary: str = Field(default_factory=_default_project_python)
    gemini_login_entrypoint: str = Field(default_factory=_default_gemini_login_entrypoint)
    gcloud_binary: str = Field(default_factory=_default_gcloud_binary)
    gcloud_config_dir: Path = Field(default_factory=_default_gcloud_config_dir)
    searxng_base_url: str | None = "http://127.0.0.1:8888"
    searxng_timeout_seconds: int = Field(default=8, ge=2, le=60)
    gemini_gcp_project: str | None = None
    gemini_gcp_location: str = "global"
    gemini_text_model: str = "gemini-2.5-flash"
    gemini_idea_model: str = "gemini-2.5-flash-lite"
    gemini_script_model: str = "gemini-2.5-flash"
    gemini_publish_model: str = "gemini-2.5-flash-lite"
    gemini_timeout_seconds: int = Field(default=60, ge=10, le=600)
    replicate_api_base_url: str = "https://api.replicate.com/v1"
    replicate_image_model: str = "google/nano-banana-2"
    replicate_video_model: str = "bytedance/seedance-1.5-pro"
    replicate_video_resolution: str = "480p"
    replicate_voice_model: str = "elevenlabs/turbo-v2.5"
    replicate_voice_name: str = "Rachel"
    replicate_timeout_seconds: int = Field(default=600, ge=10, le=7200)
    replicate_image_cost_usd: float = Field(default=0.02, ge=0.0)
    replicate_video_cost_per_second_usd: float = Field(default=0.025, ge=0.0)
    replicate_voice_cost_per_1k_chars_usd: float = Field(default=0.10, ge=0.0)
    render_cost_budget_monthly_usd: float = Field(default=300.0, ge=0.0)
    hunyuan_binary_name: str = Field(default_factory=_default_project_python)
    hunyuan_repo_path: Path = Field(default_factory=_default_hunyuan_repo_path)
    hunyuan_entrypoint: str = Field(default_factory=_default_hunyuan_entrypoint)
    hunyuan_api_base_url: str = "http://127.0.0.1:8080"
    hunyuan_api_host: str = "127.0.0.1"
    hunyuan_api_port: int = Field(default=8080, ge=1, le=65535)
    hunyuan_model_path: str = "tencent/Hunyuan3D-2mini"
    hunyuan_model_subfolder: str = "hunyuan3d-dit-v2-mini"
    hunyuan_multiview_model_path: str = "tencent/Hunyuan3D-2mv"
    hunyuan_multiview_model_subfolder: str = "hunyuan3d-dit-v2-mv"
    hunyuan_tex_model_path: str = "tencent/Hunyuan3D-2"
    hunyuan_device: str = Field(default_factory=_default_hunyuan_device)
    hunyuan_octree_resolution: int = Field(default=256, ge=32, le=512)
    hunyuan_num_inference_steps: int = Field(default=20, ge=1, le=50)
    hunyuan_num_chunks: int = Field(default=12000, ge=1000, le=40000)
    hunyuan_guidance_scale: float = Field(default=5.0, ge=0.0, le=20.0)
    hunyuan_seed: int = 12345
    hunyuan_request_timeout_seconds: int = Field(default=900, ge=10, le=7200)
    hunyuan_reference_images_dir: Path = Field(default_factory=_default_hunyuan_reference_images_dir)
    hunyuan_max_reference_images: int = Field(default=8, ge=1, le=20)
    render_fps: int = Field(default=12, ge=1, le=60)
    render_width: int = Field(default=720, ge=320, le=2160)
    render_height: int = Field(default=1280, ge=320, le=3840)

    max_idea_candidates: int = Field(default=6, ge=1, le=20)
    max_variants_per_experiment: int = Field(default=6, ge=1, le=20)

    if HAS_PYDANTIC_SETTINGS:
        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            case_sensitive=False,
            extra="ignore",
        )
    else:
        model_config = ConfigDict(extra="ignore")

        def __init__(self, **data):
            super().__init__(**{**_fallback_env_defaults(), **data})


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    return settings
