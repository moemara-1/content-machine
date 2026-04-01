# TikTok Content Engine Implementation Walkthrough

## 1. Architecture Overview

The backend is intentionally split into a creative core and an operational shell.

- FastAPI owns project state, mode-specific generation, continuity, originality checks, scoring, variant creation, render planning, publishing abstractions, and analytics reflection.
- n8n owns schedules, retries, notifications, queue choreography, and operational visibility.
- Persistence is file-backed JSON in v1 so the whole machine stays cheap, inspectable, and easy for one operator to debug.

Why this implementation:
The expensive part of the system is not cron. It is creative quality control and feedback-driven iteration. Keeping those decisions in Python makes the system easier to test, version, and reuse across TikTok, Reels, Shorts, and future channels.

## 2. Data Models

The model layer defines typed contracts for every durable object in the pipeline.

- `ContentProject` stores the root contract for any channel or content line.
- `ShowBible` remains a fictional-series-specific asset under `ContentProject.config`.
- `Character` and `CharacterRelationship` encode human-archetype social tension rather than niche AI jokes.
- `EpisodeIdea`, `EpisodeVariant`, and `Episode` separate ideation from experiment mutation and final script assembly.
- `RenderJob` and `PublishJob` capture retry-safe operational state.
- `ExperimentConfig`, `ExperimentResult`, `PerformanceMetric`, and `PerformanceInsight` support controlled testing and adaptive prompt bias.

Why this implementation:
Separating idea, variant, episode, render, publish, and metrics objects prevents n8n from becoming a hidden database. Every important decision is durable and queryable from the backend.

## 3. Core Services

The main services are already scaffolded in code.

- `app/projects/service.py`: creates and persists general content projects.
- `app/show_bible/service.py`: provides fictional-series compatibility on top of project-backed storage.
- `app/continuity/service.py`: lightweight memory for recent characters, conflicts, and open loops.
- `app/story_engine/originality.py`: blocks brand leakage and imitation drift.
- `app/scoring/service.py`: scores hook strength, clarity, meme potential, conflict, retention, originality, and project or character fit.
- `app/story_engine/service.py`: dispatches to mode-specific generators and builds full episode objects with beats, dialogue, narrator track, shot plan, subtitles, CTA, and hashtags.

Why this implementation:
This keeps the core show logic deterministic enough for testing while still leaving clean seams for better LLM providers later.

## 4. Experiment Engine

The experiment layer supports controlled sweeps over:

- content wrapper or format
- narrator mode
- tone mode
- duration band
- visual mode
- visual style
- hook style

Variants are labeled with experiment tags and analytics tags so later performance can roll up cleanly by dimension.

Why this implementation:
The system is built to discover winners, not assume them. Variant labeling is first-class so every output is measurable.

## 5. Rendering And Publishing

- `app/rendering/assembler.py` creates pipeline-aware manifests plus a placeholder MP4 path using FFmpeg when available.
- `app/publishing/service.py` uses a provider chain so TikTok can later prefer official API, scheduler, browser automation, or manual fallback without changing the API route.
- Provider adapters live in `app/providers`, and runtime selection comes from environment settings.

Why this implementation:
Provider swapping should be operational configuration, not a rewrite. The publishing layer is treated as a capability ladder, not a single fragile path.

## 6. API Surface

The FastAPI routes map directly to the new project-first operating model.

- `POST /api/projects`
- `GET /api/projects/{project_id}`
- `POST /api/projects/{project_id}/ideas/generate`
- `POST /api/projects/{project_id}/episodes/create`
- `POST /api/projects/{project_id}/episodes/create-variants`
- `POST /api/episodes/{episode_id}/render`
- `POST /api/episodes/{episode_id}/publish`
- `POST /api/metrics/ingest`
- `GET /api/analytics/summary`
- `GET /api/experiments/summary`

Legacy `/api/shows/*` routes are preserved as fictional-series compatibility aliases.

Why this implementation:
These endpoints let n8n stay orchestration-only. It can trigger and observe work, but it never has to know how the story universe thinks.

## 7. AI Wars Sample Preset

The repo includes a seeded `AI Wars` universe with:

- six original AI-inspired characters
- five wrapper formats
- originality guardrails
- recurring locations
- conflict rules

See:

- `docs/sample_ai_wars_show_bible.md`
- `docs/sample_episode_variants.md`

Why this implementation:
The engine needs a real starting project to be useful immediately. `AI Wars` is that sample preset, not the only intended use case.

## 8. Prompt Library

The prompt library is split into:

- `prompts/generic_tiktok_engine_prompts.md`
- `prompts/ai_wars_prompt_templates.md`

The generic prompts cover project bootstrap, ideation, scripts, visual prompting, analytics reflection, and anti-repetition checks. The AI Wars prompt pack remains as the first sample preset.

Why this implementation:
Prompts are part of the product logic. Keeping them versioned as artifacts makes iteration easier and safer.

## 9. Operations Layer

The repo also includes:

- `docs/n8n_workflows.md`
- `docs/publishing_integration.md`
- `docs/cost_matrix.md`
- `docs/local_setup.md`
- `docs/roadmap.md`
- `compose.yaml`

Why this implementation:
For a one-person business, clarity beats theoretical elegance. The docs aim to reduce future operator friction as much as the code reduces engineering friction.
