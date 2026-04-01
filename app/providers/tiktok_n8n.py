from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx
from pydantic import Field

from app.models.jobs import PublishJob
from app.providers.base import PublishingProvider
from app.models.common import ModelBase


class TikTokN8nManualProfile(ModelBase):
    webhook_url: str | None = None
    status_webhook_url: str | None = None
    shared_secret: str | None = None
    timeout_seconds: int = Field(default=20, ge=5, le=300)


class TikTokN8nManualPublishingProvider(PublishingProvider):
    name = "tiktok_n8n_manual"

    def __init__(
        self,
        profile: TikTokN8nManualProfile,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.profile = profile
        self.transport = transport

    def initiate_upload(self, publish_job: PublishJob, asset_path: str) -> dict[str, Any]:
        if not self.profile.webhook_url:
            return {
                "status": "draft_created",
                "external_id": f"n8n_{publish_job.publish_job_id}",
                "provider": self.name,
                "manual_review_required": True,
                "orchestrator": "n8n",
                "asset_path": asset_path,
                "configuration_warning": "n8n publish webhook not configured; job remains in manual review",
            }

        payload = {
            "event": "publish_requested",
            "publish_job_id": publish_job.publish_job_id,
            "project_id": publish_job.project_id,
            "episode_id": publish_job.episode_id,
            "platform": publish_job.platform,
            "provider_name": self.name,
            "asset_path": asset_path,
            "caption": publish_job.caption,
            "hashtags": publish_job.hashtags,
            "scheduled_at": self._iso(publish_job.scheduled_at),
            "metadata": publish_job.metadata,
        }
        return self._post(self.profile.webhook_url, payload, default_status="draft_created", default_external_id=f"n8n_{publish_job.publish_job_id}")

    def check_status(self, publish_job: PublishJob) -> dict[str, Any]:
        if not self.profile.status_webhook_url:
            return {
                "status": "scheduled" if publish_job.metadata.get("approved_for_publish") else "pending_review",
                "provider": self.name,
                "manual_review_required": True,
                "orchestrator": "n8n",
            }

        payload = {
            "event": "publish_status_check",
            "publish_job_id": publish_job.publish_job_id,
            "project_id": publish_job.project_id,
            "episode_id": publish_job.episode_id,
            "platform": publish_job.platform,
            "external_id": publish_job.external_id,
            "metadata": publish_job.metadata,
        }
        return self._post(
            self.profile.status_webhook_url,
            payload,
            default_status="pending_review",
            default_external_id=publish_job.external_id or f"n8n_{publish_job.publish_job_id}",
        )

    def _post(self, url: str, payload: dict[str, Any], *, default_status: str, default_external_id: str) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        if self.profile.shared_secret:
            headers["X-N8N-Secret"] = self.profile.shared_secret

        try:
            with httpx.Client(timeout=self.profile.timeout_seconds, transport=self.transport) as client:
                response = client.post(url, json=payload, headers=headers)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            return {
                "status": "n8n_request_failed",
                "provider": self.name,
                "error": str(exc),
                "manual_review_required": True,
            }

        data = self._response_json(response)
        normalized = self._normalize_response(data, default_status=default_status, default_external_id=default_external_id)
        normalized.setdefault("provider", self.name)
        normalized.setdefault("manual_review_required", True)
        normalized.setdefault("orchestrator", "n8n")
        return normalized

    def _normalize_response(self, payload: dict[str, Any], *, default_status: str, default_external_id: str) -> dict[str, Any]:
        status = str(payload.get("status") or default_status).strip().lower()
        allowed_statuses = {
            "draft_created",
            "pending_review",
            "queued",
            "uploading",
            "initiated",
            "scheduled",
            "posted",
        }
        if status not in allowed_statuses:
            status = "unknown_publish_failure"
        normalized = dict(payload)
        normalized["status"] = status
        normalized.setdefault("external_id", default_external_id)
        return normalized

    def _response_json(self, response: httpx.Response) -> dict[str, Any]:
        content_type = response.headers.get("content-type", "")
        if "application/json" not in content_type:
            return {}
        try:
            payload = response.json()
        except ValueError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def _iso(self, value: datetime | None) -> str | None:
        return value.isoformat() if value else None
