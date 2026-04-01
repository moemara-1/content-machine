# Active Plan

## Summary

This repo is now a general-purpose TikTok content engine with `AI Wars` as the first preset project. The canonical API is `/api/projects/*`, while `/api/shows/*` remains as a fictional-series compatibility layer.

## Completed

- generalized the domain model from show-first to project-first
- added 6 content modes and 4 visual pipeline profiles
- introduced `/api/projects/*` routes and preserved `/api/shows/*` compatibility
- made ideas, variants, episodes, analytics, and experiments project-centric
- added a generic prompt pack and updated the docs to describe a reusable engine
- added explicit render and publish job state visibility with lookup and refresh endpoints
- integrated a real local voice pipeline on macOS using `say`
- added a real storyboard video render path using FFmpeg with vertical MP4 output, AAC audio, subtitles, manifests, and pipeline-aware metadata
- bundled a repo-local FFmpeg binary under `.tools/ffmpeg/ffmpeg` for local rendering without requiring a global install
- added reusable motion-graphics scene-spec generation for richer per-shot layouts, speaker chips, CTA badges, palettes, and motion treatments
- added reusable caption-timeline generation so renders can follow episode timing more closely and emit timed subtitle files
- upgraded the FFmpeg render path from plain text cards to a richer motion-graphics composition with segment-level captions, scene metadata, and stronger visual hierarchy
- added a low-cost asset registry layer with reusable character, scene, animation, and bundle models plus JSON repositories and tests
- added free-stack provider scaffolding for Blender headless rendering and CLI lip-sync binaries, with graceful fallback when the binaries are missing
- integrated automatic project asset bootstrapping plus project asset inspection routes under `/api/projects/{project_id}/assets`
- wired render manifests to include reusable asset bundles and Blender payload scaffolding for `character_fake_3d` episodes
- upgraded the asset assembly layer to emit premium collectible toy-grade palette, silhouette, expression, and material signals for Blender
- installed repo-local free binaries for Blender and Rhubarb under `.tools/` and updated the app to auto-detect them
- updated the Blender driver template so headless Blender targets real MP4 output instead of default frame output settings
- made the free lip-sync provider auto-convert non-WAV voice files before invoking Rhubarb, so the default macOS voice path now works with the real CLI binary
- verified the repo-local Rhubarb path end to end with the current macOS `say` voice flow
- stabilized the local Blender provider path for normal machine execution: argument parsing, engine selection, active camera assignment, and output validation now work
- added a structured asset-assembly layer that selects reusable cast, scene, motion, and shot bindings before Blender render
- upgraded the Blender driver to consume richer collectible toy-grade metadata, including improved camera tracking, stronger facial treatment, outfit shell shaping, and scene lighting
- verified a true end-to-end local Blender render path that now completes successfully into a Blender-backed MP4 instead of always falling back to FFmpeg
- added a bounded free-first Hunyuan-style character generation provider scaffold with local repo path and reference image configuration
- added reference-driven hero-cast planning models, service logic, and API route so mood boards can be imported and attached to reusable cast assets
- upgraded the free-first Hunyuan provider so it now has a repo-owned local wrapper entrypoint, venv-aware execution defaults, and reference-driven generation commands instead of only placeholder manifests
- added `/api/projects/{project_id}/assets/hero-cast/generate` so the same reference pack can move from planning into real mesh-generation attempts
- installed the heavy open-source Hunyuan runtime dependencies into the project venv and validated the provider/generation flow with passing tests
- separated hero reference handling into:
  - inspiration-only boards for style direction
  - direct face/body refs for actual mesh generation
- added automatic Blender preview artifact generation for successful hero meshes so free-path outputs can be judged faster
- added a lightweight mesh cleanup/postprocess stage for generated hero assets before preview and downstream Blender use
- added per-character hero reference packs so one cast member can be generated from its own direct refs instead of sharing a single pack across the whole show
- removed the downloaded local Hunyuan model cache after the quality direction changed, keeping the code path optional but no longer treating it as the main production route
- switched the production-quality lane to a Replicate-first pay-as-you-go stack
- added project-level visual identity packs with locked character, environment, and style references
- added project-level provider preferences for image, video, voice, budget, and manual-approval defaults
- added Replicate-backed image and video providers plus a Replicate-backed ElevenLabs voice lane with local mock fallback for development
- changed render jobs from sync-only local rendering to async multi-phase jobs with identity resolution, still generation, video generation, audio generation, assembly, and refresh polling
- added render job metadata for provider tasks, render phase, estimated/actual cost, and degraded-cost-guard behavior
- added project identity routes and updated tests for the new async render flow
- updated the operator `.pen` UI so Ideas, Episodes, Video, Schedule, and Insights now reflect the Replicate-first production lane, locked identity packs, async render phases, cost-aware learning, and manual-first publish controls
- rebuilt the cheap AI Wars testing lane around a shot-first preview pipeline instead of whole-scene blob generation
- added typed shot-timeline models so each scene can be decomposed into `speaker_line`, `reaction`, and `narrator_bridge` units
- added per-line voice generation with measured durations so spoken lines now become independent audio assets instead of one combined transcript
- added timed paper-cut assembly from selected stills plus stitched line audio, with subtitle timing derived from the same source timeline
- added approval-gated rendering with new preview/final phases and explicit `review_required` render state support
- added preview approval routes so motion generation only starts after the paper cut is reviewed
- hardened the mock media providers so offline preview assembly uses real placeholder images and exact-duration fallback clips instead of invalid metadata files
- updated the Replicate provider layer so premium rerenders can promote selected units to stronger video models without regenerating the entire scene
- tightened the test suite around the preview-first lifecycle: kickoff -> preview review -> approve -> final render -> publish
- rebuilt the AI Wars render lane again into a three-gate production flow: prompt packet approval -> paper-cut preview approval -> final motion generation
- added first-class project canon packs with recurring cast styling rules, environment anchors, negative rules, coverage rules, and locked voice casting
- added exact prompt-packet review artifacts so each shot now exposes still prompt, video prompt, model choice, voice profile, camera direction, and per-shot cost estimate before provider spend
- upgraded the scene planner to output actual conversation coverage primitives like speaker singles, reverse over-shoulders, and meaningful reactions instead of disconnected filler portraits
- changed preview voice generation to use locked per-character voice casting metadata so recurring characters do not drift into the wrong gender/pitch presentation
- promoted `bytedance/seedance-1.5-pro` to the default speaking-shot video model and kept reaction/narrator coverage cheap by default
- blocked paid runs from silently approving mock placeholder stills or videos when live Replicate credentials are configured
- updated the render API/UI contract to include `approve-plan`, canon pack snapshots, voice maps, prompt packets, blocked-shot review, and separate preview/final spend metadata
- added a reusable `recipe_family` layer with launch families for `series_3d`, `clip_remix`, and `meme_video`
- added project recipe profiles so one master brief plus attachments can initialize a reusable project without code edits
- added brief-oriented routes for `from-brief`, recipe lookup, and brief refinement
- added a first-class asset/source ingest layer for uploaded files and explicit YouTube URLs, with rights confirmation required in the remix flow
- added a first working `clip_remix` pipeline that can analyze source clips into candidate cuts and render approved vertical exports
- added project-level list routes for ideas, episodes, clip jobs, render jobs, and publish jobs so a connected UI can rehydrate state
- added the first connected operator web UI at `/`, built from the `.pen` control-room flow and backed by the live APIs
- upgraded publishing to a manual-first `tiktok_n8n_manual` lane with browser fallback behind a feature flag instead of making `tiktok_stub` the default

## Current State

- creative generation works across the supported content modes
- render jobs can now produce real 9:16 MP4 videos through the storyboard renderer when FFmpeg is available
- the current real video path is optimized for cheap testing:
  - motion-graphics panels and chips rather than plain cards
  - synthesized narration/dialogue audio
  - timed subtitle output
  - render manifests and provider traces
- the asset registry is now in place as a persistence layer for reusable show assets:
  - `CharacterAsset`
  - `SceneTemplate`
  - `AnimationPreset`
  - `AssetBundle`
- fictional-series projects now bootstrap starter assets automatically when they are created
- the repo now also has standalone free-stack provider scaffolds for a future high-upside visual pipeline:
  - Blender headless render adapter scaffold
  - CLI lip-sync adapter scaffold
- the `character_fake_3d` render path now has local Blender and Rhubarb binaries available and can complete real Blender-backed MP4 renders on this machine
- the current Blender result is no longer blocked by infrastructure; it is blocked by art quality
- the visual gap is now concentrated in:
  - stronger hero-character lookdev
  - better silhouette variety and wardrobe forms
  - more readable facial design and materials
  - richer set dressing and scene composition
  - more expressive motion and performance timing
- Blender manifests now carry explicit asset assembly data instead of only a generic bundle blob, which makes the render path more ready for reusable rig and scene upgrades
- the desired end-state visual target is now clearer: premium stylized 3D with glossy materials, high facial appeal, warm cinematic lighting, large readable eyes, rounded feature design, and mobile-legible ensemble compositions
- an additional visual quality benchmark is now locked in: collectible toy-grade stylized 3D with smooth bevels, saturated colors, studio-clean materials, full-body readability, and polished render finish
- another engine-level benchmark is now locked in: exaggerated sculpted stylized 3D with strong anatomy planes, creature-or-humanoid hybrid readability, premium material response, and animation-ready forms
- the asset assembly layer now pushes stronger toy-grade palette, silhouette, face, and motion signals into the Blender render metadata
- the higher-end visual pipelines are still not implemented yet:
  - `character_fake_3d`
  - `faceless_motion_graphics`
  - `meme_compositor`
  - `avatar_talking_head`
- the free-first hero path still exists as an optional R&D seam:
  - inspiration board import
  - direct hero reference import
  - optional per-character direct reference packs
  - per-character planning manifests
  - local Hunyuan wrapper execution for direct mesh-generation attempts
  - lightweight cleanup of successful meshes
  - Blender preview generation for cleaned meshes
  - local Hunyuan API-server fallback if we decide to run that mode later
  - mesh and preview paths written back into project character asset metadata on success
- the remaining unknown for the first path is runtime viability on this machine:
  - actual mesh quality from clean direct refs
  - whether we need multiview per-character references before hero quality becomes usable
- the local Hunyuan model weights are no longer cached in the workspace because the current priority has shifted to API-quality generation instead of large local downloads
- for the current target style, a 2D/2.5D API-first production lane is now considered a valid primary path:
  - character-consistent image generation
  - image-to-video or shot-to-video generation
  - premium voice
  - subtitles and assembly
  - with true reusable 3D assets treated as an optional second lane rather than a hard prerequisite
- the canonical production lane is now:
  - Replicate for image generation
  - Replicate for video generation
  - Replicate-backed ElevenLabs voice for pay-as-you-go audio
  - our backend for prompts, continuity, experiments, cost control, subtitles, and final assembly
- the first live cheap smoke runs now prove:
  - `google/nano-banana-2` can generate a strong AI Wars hero still in the desired glossy stylized direction
  - the cheapest whole-scene test lane can complete for well under `$1` per attempt
  - current Replicate video/voice schemas still need hardening because Runway may fail with processing errors and ElevenLabs-on-Replicate is still falling back locally
  - local still-to-video fallback is now in place so cheap testing can continue even when the paid video task flakes
- the render API is now intentionally async for this lane:
  - `POST /api/episodes/{episode_id}/render` or `POST /api/episodes/{episode_id}/render-preview` kicks off the job
  - `POST /api/render-jobs/{render_job_id}/refresh` advances/polls the job
  - `POST /api/render-jobs/{render_job_id}/approve-preview` moves the job from paper cut into final motion generation
  - `GET /api/render-jobs/{render_job_id}` exposes current phase, task state, and spend metadata
- the cheap serious-testing lane is no longer scene-first:
  - each spoken line maps to its own shot unit and voice asset
  - reaction beats are inserted as separate silent units after status-changing lines
  - sparse narrator bridges are only used for opener / pivot / closer moments
  - paper-cut preview is the primary quality gate before motion spend
- the current serious-testing lane is now explicitly three-gate:
  - plan gate: build timeline, canon snapshot, voice map, prompt packet, and per-shot costs, then stop at `await_plan_approval`
  - preview gate: generate scratch per-line audio plus approved stills, assemble a paper cut, then stop at `await_preview_approval`
  - final gate: generate speaking-shot motion, extract native clip audio where available, and assemble the final cut
- the current render-job phases are now:
  - `build_shot_timeline`
  - `build_prompt_packet`
  - `await_plan_approval`
  - `generate_preview_audio`
  - `generate_preview_stills`
  - `assemble_paper_cut`
  - `await_preview_approval`
  - `generate_motion_shots`
  - `assemble_final`
  - `complete`
- `GET /api/render-jobs/{render_job_id}` now carries the key review artifacts for this loop:
  - canon pack snapshot
  - voice casting map
  - shot timeline units
  - prompt packet
  - timed units
  - voice line assets
  - still candidates
  - selected stills
  - blocked unit ids and blocked reasons
  - paper-cut path
  - approved unit ids
  - premium unit ids
  - preview/final cost metadata
- the current visual testing philosophy is now explicitly aligned with safe ideas borrowed from external repos:
  - from `animegen`: shot-first parsing and multiple still/video candidates per unit
  - from `codeywood`: reference-driven canon, machine-readable shot/state artifacts, and human QA gates
  - not reused: shell-based agent orchestration, arbitrary subprocess prompting, or open-ended local automation patterns
- the main operator UI is now aligned to this lane too:
  - Video focuses on canon packs, voice maps, prompt-packet review, preview approval, blocked-shot handling, and refresh-based render phases
  - Schedule focuses on approval behavior, publish gates, and semi-auto rollout rules
  - Insights now frames winners and next tests in terms of both content performance and cost discipline
- publish jobs now expose explicit lifecycle states:
  - `queued`
  - `drafting`
  - `scheduled`
  - `posted`
  - `review_required`
  - `failed`
- publishing is now manual-first by default:
  - backend creates publish jobs
  - the default provider returns a review-required draft state suitable for n8n orchestration
  - browser/request fallback is feature-flagged and intentionally isolated
- the app now has a connected operator surface at `/` for the core workflow:
  - create project from brief
  - upload assets and references
  - ingest sources and analyze clip jobs
  - review ideas, create episodes, and inspect prompt packets
  - approve render steps
  - queue publish jobs

## Next Implementation Priorities

1. Finish the Replicate-first production path.
   Validate real Replicate requests with the new three-gate AI Wars flow, then harden model-specific input mappings for `google/nano-banana-2` and `bytedance/seedance-1.5-pro`.
   Immediate focus: make prompt packets consistently good before spend, keep preview still generation below the target cost, and improve native speaking-shot quality without wasting credits.
   Priority is line-level scene coherence, locked cast voices, and universe consistency before premium motion spectacle.
2. Improve consistency controls.
   Deepen the identity-pack system so projects can lock hero stills, environment anchors, seed frames, and selected preview stills, and so future generations reliably reuse them.
3. Tighten cost controls and semi-auto publishing.
   Track preview spend and final spend separately, enforce budget ceilings, and add the manual-first then auto-eligible publish behavior after the first 20 successful clips.
4. Deepen episode quality.
   Continue tuning the new OpenAI-backed script provider so line delivery notes, originality, and recipe-specific voice keep improving without falling back into repetitive template speech.
5. Add real publishing adapters.
   Implement actual TikTok-capable providers behind the existing abstraction instead of stopping at the manual-first `tiktok_n8n_manual` contract.
6. Productize recipe families.
   Move more recipe-specific planning and prompt logic into editable data so the UI can add future families without engine rewrites.
7. Keep true 3D as a secondary lane.
   Only return to a 3D asset pipeline if we later need reusable cast assets, precise camera blocking, or higher-control animation than the Replicate-first lane can provide.

## Working Assumptions

- `AI Wars` stays the first sample preset, not the only supported project
- `/api/projects/*` is the primary public interface going forward
- n8n remains orchestration-only and should never own story or continuity logic
- the repo plan must be updated whenever major implementation behavior or next steps change
