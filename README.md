# Short-Form Content Engine

Production-minded hybrid backend for a one-person short-form content operation.

## What this repo ships

- FastAPI backend for project state, generation, scoring, experiments, rendering plans, publishing jobs, and analytics
- connected operator web UI at `/` built from the control-room `.pen` flow and backed by the same APIs
- primary multi-project API under `/api/projects`
- legacy `/api/shows` compatibility routes for fictional-series projects
- seeded `AI Wars` preset as the first sample project, not the platform identity
- broad launch families for `3D series content`, `existing-clip remix`, and `meme video`
- master-brief project creation so one large brief can become a reusable project recipe without touching code
- project asset uploads plus explicit YouTube-source ingest for the non-generation remix lane
- a Replicate-first pay-as-you-go production lane for image, video, and voice orchestration
- an AI text lane that can use Gemini OAuth as the preferred source and OpenAI as the fallback so ideas, hooks, captions, scripts, CTAs, hashtags, and publish copy can come from a real LLM instead of templates, with free-tier-friendly Gemini defaults that use Flash-Lite for lightweight copy and Flash for heavier scripts
- async render jobs with refresh polling, provider task metadata, and estimated/actual spend tracking
- a real local storyboard video render path that can output 9:16 MP4 files when FFmpeg is available as the local fallback/dev assembly path
- a reusable asset registry for character, scene, animation, and bundle records under `data/assets/*`
- free-stack Blender and CLI lip-sync scaffolding that activates when the local binaries are available
- n8n-ready orchestration boundaries with retries, scheduling, and notifications kept outside the creative core
- prompt libraries, workflow docs, cost guidance, and a cheap-to-premium roadmap

## Quick start

1. Create a Python 3.11 environment.
2. Install dependencies with `pip install -e .[dev]`.
3. Copy `.env.example` to `.env`.
4. Run the API with `uvicorn app.main:app --reload`.
5. Open `/` for the operator UI or `/docs` for the OpenAPI UI.

For the current production lane, set `REPLICATE_API_TOKEN` and keep the Replicate model IDs in `.env` aligned with the models you actually want to run. The AI text lane now prefers `gemini_text` when a local Gemini OAuth token is saved, then uses `codex_chatgpt` when Codex is signed in with ChatGPT on that machine, then falls back to `openai_script` through the OpenAI Responses API when `OPENAI_API_KEY` is available. The default Gemini split is tuned for the free tier: `gemini-2.5-flash-lite` handles idea rewrites and publish captions, while `gemini-2.5-flash` handles longer script packets. On a Codex-authenticated local machine, the app can still pick up an OpenAI key from `~/.codex/auth.json`, but it no longer needs one if the local Codex CLI bridge is available. Without a Replicate key, the repo stays runnable in local/mock mode and will use a local voice fallback for development.
On macOS, the local dev render stack can still use the system `say` command for fallback voice synthesis. If `.tools/ffmpeg/ffmpeg` exists, the app will use it automatically for real local video rendering.

## Main API routes

- `POST /api/projects`
- `POST /api/projects/from-brief`
- `GET /api/projects`
- `GET /api/projects/{project_id}`
- `GET /api/projects/{project_id}/recipe`
- `POST /api/projects/{project_id}/briefs/refine`
- `GET /api/projects/{project_id}/identity`
- `POST /api/projects/{project_id}/identity`
- `GET /api/projects/{project_id}/assets`
- `POST /api/projects/{project_id}/assets/upload`
- `POST /api/projects/{project_id}/assets/bootstrap`
- `POST /api/projects/{project_id}/assets/hero-cast/plan`
- `POST /api/projects/{project_id}/assets/hero-cast/generate`
- `GET /api/projects/{project_id}/sources`
- `POST /api/projects/{project_id}/sources`
- `POST /api/projects/{project_id}/clip-jobs/analyze`
- `GET /api/projects/{project_id}/clip-jobs`
- `GET /api/clip-jobs/{clip_job_id}`
- `POST /api/clip-jobs/{clip_job_id}/approve`
- `POST /api/clip-jobs/{clip_job_id}/render`
- `POST /api/projects/{project_id}/ideas/generate`
- `GET /api/projects/{project_id}/ideas`
- `POST /api/projects/{project_id}/episodes/create`
- `GET /api/projects/{project_id}/episodes`
- `POST /api/projects/{project_id}/episodes/create-variants`
- `GET /api/projects/{project_id}/render-jobs`
- `POST /api/episodes/{episode_id}/render`
- `POST /api/episodes/{episode_id}/render-preview`
- `POST /api/render-jobs/{render_job_id}/approve-plan`
- `POST /api/render-jobs/{render_job_id}/refresh`
- `POST /api/render-jobs/{render_job_id}/approve-preview`
- `GET /api/render-jobs/{render_job_id}`
- `GET /api/episodes/{episode_id}/render-jobs/latest`
- `GET /api/projects/{project_id}/publish-jobs`
- `POST /api/episodes/{episode_id}/publish`
- `GET /api/publish-jobs/{publish_job_id}`
- `GET /api/episodes/{episode_id}/publish-jobs/latest`
- `POST /api/publish-jobs/{publish_job_id}/refresh`
- `POST /api/metrics/ingest`
- `GET /api/analytics/summary`
- `GET /api/experiments/summary`

Legacy compatibility for fictional-series consumers:

- `POST /api/shows`
- `GET /api/shows/{show_id}`
- `POST /api/shows/{show_id}/ideas/generate`
- `POST /api/shows/{show_id}/episodes/create`
- `POST /api/shows/{show_id}/episodes/create-variants`

## Persistence

V1 persistence is file-backed JSON under `data/` for low cost and easy debugging. The repositories are isolated so Postgres, S3, Redis, or queues can be introduced later without rewriting the core engine.

## Current Product Shape

- `3D series content` projects use a master brief -> idea -> episode -> prompt-packet -> render review flow
- `meme video` projects use the same recipe-first intake pattern but bias toward meme formats and fast concept batches
- `existing-clip remix` projects ingest uploaded media or explicit YouTube URLs, analyze candidate hook windows, and render approved vertical cuts without new scene generation
- publishing is now manual-first by default through the `tiktok_n8n_manual` provider lane, with browser fallback kept as an opt-in feature flag
- the n8n publish lane supports outbound initiate/status webhooks plus an inbound `POST /api/publish-jobs/{publish_job_id}/status` callback for authoritative queue updates
- an optional `tiktok_requests_uploader` provider can call an external checkout of `makiisthenes/TiktokAutoUploader` as a requests-based uploader sidecar when you configure its repo path, username, and saved TikTok cookies

## Current Video Output

- The primary v1 production lane is now `Replicate for images + Replicate for videos + Replicate-backed ElevenLabs voice + backend assembly`.
- Projects now carry locked visual identity packs plus canon packs so recurring characters, environments, voice casting, and coverage rules can be reused across generations.
- The render pipeline is now a three-gate AI Wars microdrama flow:
  - build a line-level shot timeline with speaker singles, over-shoulders, and meaningful reactions
  - build a prompt packet with exact still/video prompts, voice map, model choices, and cost estimates
  - stop in `await_plan_approval` before any paid generation
  - generate scratch per-line audio and preview stills for approved units
  - assemble a paper-cut preview
  - wait in `await_preview_approval`
  - generate final motion only for approved units, with speaking/interacting shots biased to `bytedance/seedance-1.5-pro`
  - assemble the final 9:16 cut using native clip audio for speaking shots when available
- `POST /api/episodes/{episode_id}/render` and `POST /api/episodes/{episode_id}/render-preview` now kick off the plan-stage render flow.
- `POST /api/render-jobs/{render_job_id}/refresh` advances or polls the job through:
  - shot timeline planning
  - prompt packet creation
  - plan approval wait state
  - preview audio generation
  - preview still generation
  - paper-cut assembly
  - preview approval wait state
  - motion-shot generation
  - final assembly
- `POST /api/render-jobs/{render_job_id}/approve-plan` is the testing gate between free planning and preview spend.
- `POST /api/render-jobs/{render_job_id}/approve-preview` is the testing gate between cheap preview spend and final motion spend.
- Render jobs expose per-shot timing and review metadata, including:
  - canon pack snapshot
  - locked voice casting map
  - shot timeline units
  - prompt packet
  - per-line audio assets
  - still candidates and selected stills
  - blocked shot ids and blocked reasons
  - approved shot ids
  - premium rerender candidates
  - preview/final cost metadata
- The local storyboard renderer remains the fallback assembly/dev path when provider-generated clips are unavailable or when the repo is running without live API credentials.
- True reusable 3D models are no longer treated as a v1 requirement for the main production lane.
- The current rebuild draws safely on the same ideas proven by external reference repos like `animegen` and `codeywood`: shot decomposition, still-candidate generation, reference-driven consistency, and human review gates. Their shell-agent orchestration is not reused in this repo.
- The clip-remix lane safely borrows architecture patterns from repos like `ViralCutter` and `jiang-clips` without copying GPL or unclear-license code into this codebase.

## Docs

- `docs/architecture_overview.md`
- `docs/PLAN.md`
- `docs/n8n_workflows.md`
- `docs/implementation_walkthrough.md`
- `docs/cost_matrix.md`
- `docs/roadmap.md`
