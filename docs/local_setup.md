# Local Setup Guide

## Requirements

- Python 3.11
- FFmpeg recommended for real local video output
- Blender optional but now installable repo-locally for the next free `character_fake_3d` step
- Rhubarb optional but now installable repo-locally for free CLI lip-sync
- Hunyuan-style character generation optional via a local repo checkout plus reference images
- premium API-backed character/video generation is now the preferred path for production quality; the local Hunyuan route is optional R&D only
- Docker optional if you want to run API and n8n together

## Local Development

1. Create a virtual environment.
2. Install with `pip install -e .[dev]`.
3. Copy `.env.example` to `.env`.
4. Start the API with `uvicorn app.main:app --reload`.
5. Visit `http://localhost:8000/docs`.

The repo now auto-detects a bundled FFmpeg binary at `.tools/ffmpeg/ffmpeg` when present. On macOS, the local voice path also uses the system `say` command to synthesize audio for rendered videos. The app now also auto-detects repo-local Blender and Rhubarb installs under `.tools/blender/...` and `.tools/rhubarb/...`, while still allowing `BLENDER_PATH` and `RHUBARB_PATH` overrides. For free-first character asset generation, point `HUNYUAN_REPO_PATH` at a local open-source checkout and keep the project venv active, because the default Hunyuan binary now resolves to `.venv/bin/python` when available. The current preferred execution path is the repo-owned local wrapper script, with the API server kept as a fallback mode.
The free lip-sync path now auto-converts non-WAV audio to WAV before calling Rhubarb, so the default macOS voice output can feed the lip-sync provider directly.

## First Bootstrap Flow

1. `POST /api/projects` with the default payload to create the sample `AI Wars` project, or choose another `content_mode`.
2. `GET /api/projects/{project_id}/assets` to inspect the bootstrapped reusable character, scene, animation, and bundle records.
3. `POST /api/projects/{project_id}/assets/bootstrap` if you want to rebuild the project asset starter pack manually.
4. `POST /api/projects/{project_id}/assets/hero-cast/plan` with reference image paths to import mood boards and direct hero refs. Mood boards are stored as inspiration; only direct face/body refs are used for actual mesh generation. You can now also pass per-character ref packs so one hero can be generated independently.
5. `POST /api/projects/{project_id}/assets/hero-cast/generate` to attempt actual hero-mesh generation from the same reference pack through the local wrapper path. Successful runs now also pass through lightweight mesh cleanup and emit Blender preview PNGs next to the generated mesh artifacts.
6. If you later want the server-based execution mode, start the local Hunyuan API server and flip the provider to prefer API-server mode.
7. `POST /api/projects/{project_id}/ideas/generate` to create scored candidates.
8. `POST /api/projects/{project_id}/episodes/create` to produce a full episode.
9. `POST /api/episodes/{episode_id}/render` to create the render job, manifest, subtitles, and MP4 output.
10. `POST /api/episodes/{episode_id}/publish` when a successful render exists.

Legacy fictional-series compatibility still exists under `/api/shows/*`, but `/api/projects/*` is now the canonical surface.

## Current Render Behavior

- With FFmpeg available, the engine renders a real vertical storyboard MP4 with AAC audio.
- For `character_fake_3d`, the renderer now also prepares Blender payloads and a reusable asset bundle manifest. With the repo-local Blender install in place, that path is now verified for normal local execution as a basic scaffolded render.
- If Rhubarb is installed, the lip-sync provider can replace the stub path automatically through the existing provider abstraction.
- Without FFmpeg, the engine falls back to the placeholder render path for pipeline testing only.
- The current real video path is a cheap test renderer, not the final premium character-animation pipeline.
- Output files are written under `output/renders/{episode_id}/`.

## Recommended Free Stack

- Voice: macOS `say` now, stronger free local TTS later if you want to add model weights
- Lip-sync: `rhubarb`
- Renderer/runtime: `blender`
- Assembly: `ffmpeg`
- Reusable assets: bootstrapped under `data/assets/`
- Hunyuan-style character generation: optional R&D path only. Configure `HUNYUAN_REPO_PATH`, keep `.venv` installed, and either store reference images under `HUNYUAN_REFERENCE_IMAGES_DIR` or pass explicit reference image paths in the request/profile if you intentionally want to use the local path
- Hero-cast planning: use `POST /api/projects/{project_id}/assets/hero-cast/plan` to copy reference images into the project, attach them to the cast, and emit per-character generation payloads
- Hero-cast execution: use `POST /api/projects/{project_id}/assets/hero-cast/generate` for the direct wrapper path; use the API server only as a fallback mode if needed
- Reference discipline: pass mood boards for style direction, but name direct hero refs with cues like `front`, `body`, `pose`, `face`, or `portrait` so the generator can select them correctly

## Docker

- `docker compose up --build`
- API runs on `localhost:8000`
- n8n runs on `localhost:5678`
