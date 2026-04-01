# Publishing Integration Design

## Abstraction

Publishing is modeled as a provider chain instead of a hardcoded TikTok upload path.

- provider interface lives in `app/providers/base.py`
- job orchestration lives in `app/publishing/service.py`
- TikTok-specific policy lives in `app/publishing/tiktok.py`

## Provider Priority

For TikTok, the intended priority order is:

1. official API path
2. requests-based external uploader sidecar
3. n8n-backed manual-first queue
4. browser automation fallback
5. stub/manual fallback

## Required Behaviors

- upload initiation
- caption building and override support
- hashtag handling
- status checks
- audit logging
- retry-safe attempts
- external ID persistence

## Job State Model

`PublishJob` now separates coarse execution status from explicit publish lifecycle state.

- status: `pending`, `running`, `succeeded`, `failed`, `needs_review`
- state: `queued`, `drafting`, `scheduled`, `posted`, `review_required`, `failed`

Provider responses are normalized into the state model so n8n can poll a stable contract even if provider-specific statuses differ.

## API Visibility

- `POST /api/episodes/{episode_id}/publish`
- `GET /api/publish-jobs/{publish_job_id}`
- `GET /api/episodes/{episode_id}/publish-jobs/latest`
- `POST /api/publish-jobs/{publish_job_id}/refresh`
- `POST /api/publish-jobs/{publish_job_id}/status`
- `GET /api/projects/{project_id}/publish-jobs`

## n8n Webhook Contract

The `tiktok_n8n_manual` provider now supports a real two-webhook contract:

- `N8N_PUBLISH_WEBHOOK_URL`
  - called when the backend initiates a publish job
- `N8N_PUBLISH_STATUS_WEBHOOK_URL`
  - called when the backend refreshes a publish job
- `POST /api/publish-jobs/{publish_job_id}/status`
  - called by n8n to push status updates back into the backend

Both outbound requests include `X-N8N-Secret` when `N8N_PUBLISH_SHARED_SECRET` is configured.
The inbound status callback requires that same header when a shared secret is set.

### Initiate Payload

The backend sends n8n a JSON payload shaped like:

```json
{
  "event": "publish_requested",
  "publish_job_id": "publish_x",
  "project_id": "project_x",
  "episode_id": "episode_x",
  "platform": "tiktok",
  "provider_name": "tiktok_n8n_manual",
  "asset_path": "/absolute/path/to/video.mp4",
  "caption": "caption text",
  "hashtags": ["#tag"],
  "scheduled_at": "optional ISO timestamp",
  "metadata": {}
}
```

### Status Check Payload

The backend sends the status webhook:

```json
{
  "event": "publish_status_check",
  "publish_job_id": "publish_x",
  "project_id": "project_x",
  "episode_id": "episode_x",
  "platform": "tiktok",
  "external_id": "optional n8n id",
  "metadata": {}
}
```

### Callback Payload

n8n can push a normalized update back with:

```json
{
  "status": "draft_created|pending_review|queued|uploading|initiated|scheduled|posted",
  "external_id": "optional provider id",
  "scheduled_at": "optional ISO timestamp",
  "published_at": "optional ISO timestamp",
  "error": "optional message",
  "metadata": {},
  "note": "optional audit note"
}
```

## Idempotency Strategy

- each `PublishJob` has a durable `publish_job_id`
- provider responses store `external_id`
- n8n should never call publish twice for the same episode unless the latest job is `failed`
- browser automation runs should tag the upload attempt with `publish_job_id` in logs and screenshots
- browser automation should stay behind an explicit feature flag and isolated credentials store, not inside normal project state

## Multi-Platform Extension

The same abstraction can later fan out to:

- Instagram Reels
- YouTube Shorts

The episode object already carries caption, hashtags, CTA, analytics tags, and render path references that can be reused across providers.

## External Requests Uploader

The `tiktok_requests_uploader` provider is designed as an optional bridge to an external checkout of `makiisthenes/TiktokAutoUploader`.

- it does not copy that project's internals into the app
- it stages the rendered video into the uploader's video directory
- it shells out to the uploader CLI using the configured TikTok username
- it requires a saved TikTok session/cookie for that username

Configuration fields:

- `TIKTOK_UPLOADER_REPO_PATH`
- `TIKTOK_UPLOADER_PYTHON`
- `TIKTOK_UPLOADER_CLI_PATH`
- `TIKTOK_UPLOADER_USERNAME`
- `TIKTOK_UPLOADER_VIDEOS_DIR`
- `TIKTOK_UPLOADER_COOKIES_DIR`
- `TIKTOK_UPLOADER_TIMEOUT_SECONDS`

If the uploader is not configured or no saved session exists, the provider returns a review-required error with a login hint instead of pretending the publish succeeded.
