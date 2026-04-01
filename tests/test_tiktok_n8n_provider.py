from __future__ import annotations

import json

import httpx

from app.models.jobs import PublishJob
from app.providers.tiktok_n8n import TikTokN8nManualProfile, TikTokN8nManualPublishingProvider


def test_tiktok_n8n_provider_posts_publish_and_status_payloads():
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        payload = json.loads(request.content.decode("utf-8"))
        if payload["event"] == "publish_requested":
            return httpx.Response(
                200,
                json={"status": "draft_created", "external_id": "n8n_draft_123"},
                headers={"content-type": "application/json"},
            )
        return httpx.Response(
            200,
            json={"status": "scheduled", "external_id": "n8n_draft_123"},
            headers={"content-type": "application/json"},
        )

    provider = TikTokN8nManualPublishingProvider(
        TikTokN8nManualProfile(
            webhook_url="https://n8n.example.com/publish",
            status_webhook_url="https://n8n.example.com/status",
            shared_secret="shared-secret",
            timeout_seconds=20,
        ),
        transport=httpx.MockTransport(handler),
    )
    publish_job = PublishJob(
        project_id="project_publish",
        episode_id="episode_publish",
        provider_name="tiktok_n8n_manual",
        caption="Status spiral",
        hashtags=["#aiwars"],
    )

    initiated = provider.initiate_upload(publish_job, "/tmp/render.mp4")
    assert initiated["status"] == "draft_created"
    assert initiated["external_id"] == "n8n_draft_123"
    assert initiated["provider"] == "tiktok_n8n_manual"
    assert initiated["orchestrator"] == "n8n"

    publish_job.external_id = initiated["external_id"]
    scheduled = provider.check_status(publish_job)
    assert scheduled["status"] == "scheduled"
    assert scheduled["external_id"] == "n8n_draft_123"

    assert len(captured) == 2
    assert captured[0].headers["X-N8N-Secret"] == "shared-secret"
    assert captured[1].headers["X-N8N-Secret"] == "shared-secret"
    first_payload = json.loads(captured[0].content.decode("utf-8"))
    second_payload = json.loads(captured[1].content.decode("utf-8"))
    assert first_payload["event"] == "publish_requested"
    assert first_payload["asset_path"] == "/tmp/render.mp4"
    assert second_payload["event"] == "publish_status_check"
    assert second_payload["external_id"] == "n8n_draft_123"


def test_tiktok_n8n_provider_gracefully_handles_http_failure():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="busy")

    provider = TikTokN8nManualPublishingProvider(
        TikTokN8nManualProfile(
            webhook_url="https://n8n.example.com/publish",
            timeout_seconds=20,
        ),
        transport=httpx.MockTransport(handler),
    )
    publish_job = PublishJob(
        project_id="project_publish_fail",
        episode_id="episode_publish_fail",
        provider_name="tiktok_n8n_manual",
        caption="Failing status spiral",
        hashtags=["#aiwars"],
    )

    response = provider.initiate_upload(publish_job, "/tmp/render.mp4")

    assert response["status"] == "n8n_request_failed"
    assert response["provider"] == "tiktok_n8n_manual"
    assert response["manual_review_required"] is True
