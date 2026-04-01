# TikTok Content Engine Architecture Overview

## Hybrid Split

The system keeps creativity, scoring, continuity, originality, and asset decisions inside Python services. `n8n` owns scheduling, retries, notifications, operational visibility, and publishing workflow control.

### FastAPI Backend Owns

- project state, mode-specific configuration, and fictional-series show bibles when applicable
- story ideation, variant creation, scoring, and selection
- originality and imitation guardrails
- provider abstraction for LLM, TTS, image, animation, lip-sync, music, and publishing
- render planning and asset manifests
- experiment tagging and analytics reflection

### n8n Owns

- cron and trigger orchestration
- retry envelopes and dead-letter handling
- queue fan-out and fan-in
- notifications to the operator
- publishing job execution windows
- external metrics sync into the backend

## System Layers

1. `app/projects`
   Persistent project root: content mode, audience, brand rules, default visual pipeline, and mode-specific config.
2. `app/show_bible`
   Fictional-series creative truth: cast, world rules, wrapper formats, banned imitation patterns, and continuity state.
3. `app/story_engine`
   Mode-dispatched ideation, hook generation, dialogue drafting, and shot planning.
4. `app/scoring`
   Heuristic and provider-assisted scoring for clarity, conflict, meme potential, originality, and retention potential.
5. `app/experiments`
   Controlled variation engine across format, narrator mode, tone, visual mode, hook style, and duration band.
6. `app/rendering`
   Build reusable shot manifests and 9:16 assembly plans across multiple pipeline profiles.
7. `app/publishing`
   Provider abstraction for TikTok with official API, scheduler/draft, browser automation, and manual fallback tiers.
8. `app/analytics`
   Stores performance metrics, extracts insights, and feeds winning patterns back into prompts.

## Supported Content Modes

- `fictional_series`
- `faceless_commentary`
- `explainer_storytelling`
- `meme_sketch`
- `host_persona_ugc`
- `clip_remix_reaction`

## Supported Visual Pipeline Profiles

- `character_fake_3d`
- `faceless_motion_graphics`
- `meme_compositor`
- `avatar_talking_head`

## Storage Strategy

V1 uses simple JSON document storage in local directories to stay cheap, debuggable, and portable. The repository layer is intentionally narrow so the same interfaces can later be backed by Postgres, S3, Redis, or a message queue without changing story logic.

## Cost Philosophy

### Cheapest viable

- JSON storage on disk
- template plus heuristic providers for local development
- reusable scene packs and character rules
- FFmpeg-based assembly
- n8n for scheduling and operational control

### Better paid

- premium LLM for final script polish
- better TTS for emotional performance
- specialist animation/image providers for hero clips
- hosted database and queue for multi-channel scale

### Recommended v1

- low-cost LLM for ideation and first pass scripts
- heuristic scoring plus optional second-opinion LLM scoring
- reusable low-cost animation templates
- file-backed persistence
- n8n workflows for reliability and operator oversight

## File Structure

The package layout is organized around business responsibilities instead of framework layers so the engine stays portable and testable across multiple channels and project types.
