from __future__ import annotations

from app.models.episode import Episode
from app.providers.ai_text_common import deterministic_publish_caption

TIKTOK_PROVIDER_PRIORITY = [
    "tiktok_api",
    "tiktok_requests_uploader",
    "tiktok_n8n_manual",
    "tiktok_browser",
    "tiktok_stub",
]


def build_tiktok_caption(episode: Episode, caption_override: str | None = None) -> str:
    return deterministic_publish_caption(episode, caption_override)
