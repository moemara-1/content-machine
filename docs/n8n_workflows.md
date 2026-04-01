# n8n Workflow Designs

## 1. Daily Scheduler Workflow

- Trigger: cron at configured posting windows
- Nodes: `Cron` -> `HTTP Request: GET /api/analytics/summary` -> `Function: choose daily experiment lane` -> `HTTP Request: POST /api/projects/{project_id}/ideas/generate` -> `HTTP Request: POST /api/projects/{project_id}/episodes/create` -> `HTTP Request: POST /api/episodes/{episode_id}/render`
- Payload schema:
  `{"project_id":"string","daily_mode":"exploit|explore","target_count":number,"duration_band":"optional","visual_mode":"optional"}`
- Retry policy: 3 retries with exponential backoff on all HTTP nodes except analytics summary
- Failure handling: branch failed item to failure recovery workflow and send operator notification
- Idempotency plan: include a `run_key` composed of `project_id + date + posting_slot`; skip if a render job already exists for that run key in metadata

## 2. Idea Generation Workflow

- Trigger: webhook or manual n8n execute
- Nodes: `Webhook` -> `Validate Payload` -> `HTTP Request: POST /api/projects/{project_id}/ideas/generate` -> `If: top score below threshold?` -> `Ops Notification`
- Payload schema:
  `{"project_id":"string","count":6,"format_types":["mockumentary"],"tone_modes":["mildly_spicy"]}`
- Retry policy: 2 retries on backend 5xx
- Failure handling: log response body, notify operator, do not continue into episode creation
- Idempotency plan: caller provides `request_id`; backend metadata can store it on saved ideas

## 3. Variant Generation Workflow

- Trigger: downstream of idea selection or manual run
- Nodes: `Set Experiment Dimensions` -> `HTTP Request: POST /api/projects/{project_id}/episodes/create-variants` -> `Split In Batches`
- Payload schema:
  `{"project_id":"string","idea_id":"string","experiment_name":"string","dimensions":[{"name":"visual_mode","values":["cheap","balanced"]}],"max_variants":4}`
- Retry policy: 2 retries on network and 5xx errors
- Failure handling: stop fan-out and open ops task
- Idempotency plan: `experiment_name + idea_id` should be unique per testing batch

## 4. Render Queue Workflow

- Trigger: webhook from episode creation or polling pending episodes
- Nodes: `Webhook/Cron` -> `HTTP Request: POST /api/episodes/{episode_id}/render` -> `Wait` -> `HTTP Request: GET /api/render-jobs/{render_job_id}` or `GET /api/episodes/{episode_id}/render-jobs/latest` -> `If success/failure`
- Payload schema:
  `{"episode_id":"string","visual_mode":"cheap","provider_name":"optional"}`
- Retry policy: 3 retries with increasing wait
- Failure handling: failed renders enter failure recovery with captured job payload
- Idempotency plan: do not render if the latest successful `RenderJob` already exists for the same episode and visual mode

## 5. Publish Queue Workflow

- Trigger: scheduler slot or successful render webhook
- Nodes: `HTTP Request: POST /api/episodes/{episode_id}/publish` -> `If review required?` -> `Manual Review / TikTok Draft Step` -> `HTTP Request: POST /api/publish-jobs/{publish_job_id}/status` -> `Wait` -> `HTTP Request: POST /api/publish-jobs/{publish_job_id}/refresh` -> `If state=posted|scheduled|review_required|failed` -> `Ops Notification`
- Payload schema:
  `{"episode_id":"string","provider_name":"optional","schedule_at":"optional ISO timestamp","caption_override":"optional"}`
- Retry policy: 2 retries for transient provider failures; no blind retries for browser automation without screenshot capture
- Failure handling: downgrade to next provider in chain or create manual review inbox item
- Idempotency plan: do not publish if a successful `PublishJob` already exists for the same episode
- Notes:
  - `N8N_PUBLISH_WEBHOOK_URL` receives the initial publish request from the backend
  - `N8N_PUBLISH_STATUS_WEBHOOK_URL` is used by backend refresh polling when configured
  - `POST /api/publish-jobs/{publish_job_id}/status` lets n8n push authoritative status changes back into the backend
  - send `X-N8N-Secret` on callback requests when `N8N_PUBLISH_SHARED_SECRET` is configured

## 6. Failure Recovery Workflow

- Trigger: error branch from any workflow
- Nodes: `Error Trigger` -> `Normalize Error Payload` -> `Lookup related job` -> `Decide retry or human review` -> `Slack/Email/Telegram notification`
- Payload schema:
  `{"workflow":"string","job_type":"render|publish|metrics","entity_id":"string","error":"string","attempt":number}`
- Retry policy: controlled by error type; max 1 automated replay after classification
- Failure handling: repeated failures become human review tasks
- Idempotency plan: recovery items keyed by `workflow + entity_id + attempt`

## 7. Ops Notification Workflow

- Trigger: success summaries, repeated failures, or publish milestones
- Nodes: `Webhook` -> `Format Message` -> `Slack/Email/Telegram`
- Payload schema:
  `{"severity":"info|warning|critical","title":"string","body":"string","project_id":"optional","episode_id":"optional"}`
- Retry policy: 2 retries on notification transport failure
- Failure handling: store message in n8n execution log
- Idempotency plan: dedupe by `title + episode_id + severity + date`

## 8. Metrics Sync Workflow

- Trigger: cron after publish windows or manual import
- Nodes: `Cron` -> `Platform Fetch` -> `Transform Metrics` -> `HTTP Request: POST /api/metrics/ingest`
- Payload schema:
  `{"project_id":"string","episode_id":"string","publish_time":"ISO timestamp","video_length_seconds":number,"content_mode":"string","format_type":"string","narrator_mode":"string","visual_mode":"string","visual_style":"string","visual_pipeline":"string","tone_mode":"string","duration_band":"string","characters_used":["string"],"conflict_type":"string","hook_style":"string","views":number,"likes":number,"shares":number,"comments":number,"completion_rate":0.0,"average_watch_time_seconds":0.0,"source":"string"}`
- Retry policy: 3 retries on backend 5xx; no duplicate platform fetch if provider already returned a cursor
- Failure handling: write raw metrics payload to dead-letter storage and notify operator
- Idempotency plan: use `episode_id + source + publish_time` as the dedupe key

## Compatibility Note

`/api/shows/*` still works for fictional-series projects, but all new n8n workflows should target `/api/projects/*`.
