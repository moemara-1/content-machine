from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.assets.assembly import AssetAssemblyService
from app.assets.service import AssetService
from app.config.settings import Settings
from app.models.assets import EpisodeAssetAssembly
from app.models.common import (
    JobStatus,
    ProviderTaskState,
    RenderPhase,
    RenderState,
    VisualMode,
)
from app.models.episode import Episode
from app.models.jobs import ProviderTask, RenderJob
from app.models.project import ContentProject, ProjectCanonPack, VoiceCastingProfile
from app.models.rendering import ShotUnit, ShotUnitType, TimedShotUnit
from app.providers.local_media import build_transcript, probe_media_duration
from app.providers.registry import ProviderRegistry
from app.rendering.editorial import (
    OpenAIEditorialPlanner,
    build_heuristic_editorial_plan,
    clamp_editorial_plan,
    collect_editorial_segment_inputs,
)
from app.rendering.paper_cut import assemble_final_cut, assemble_paper_cut, build_timed_units
from app.rendering.paper_cut import build_edited_timed_units, trim_audio_segment
from app.rendering.scene_timeline import build_scene_timeline
from app.rendering.ffmpeg_storyboard import ffmpeg_available, normalize_audio_asset, render_storyboard_video
from app.storage.repositories import EpisodeRepository, ProjectRepository, RenderJobRepository


class VideoAssembler:
    def __init__(
        self,
        repository: RenderJobRepository,
        provider_registry: ProviderRegistry,
        output_dir: Path,
        settings: Settings,
        asset_service: AssetService | None = None,
        asset_assembly_service: AssetAssemblyService | None = None,
        project_repository: ProjectRepository | None = None,
        episode_repository: EpisodeRepository | None = None,
    ) -> None:
        self.repository = repository
        self.provider_registry = provider_registry
        self.output_dir = output_dir
        self.settings = settings
        self.asset_service = asset_service
        self.asset_assembly_service = asset_assembly_service
        self.project_repository = project_repository
        self.episode_repository = episode_repository

    def render_episode(self, episode: Episode, provider_name: str | None = None) -> RenderJob:
        project = self._get_project(episode.project_id)
        if self._should_use_replicate_pipeline(project, provider_name):
            job = self._kickoff_provider_render(episode, project)
            self._advance_shot_timeline(job, episode, project)
            self._advance_prompt_packet(job, episode, project)
            return self.repository.save(job)
        return self._render_legacy_episode(episode, provider_name=provider_name)

    def refresh_job(self, render_job_id: str) -> RenderJob:
        job = self.repository.get(render_job_id)
        if not job:
            raise ValueError("Render job not found.")

        if job.status in {JobStatus.SUCCEEDED, JobStatus.FAILED}:
            return job

        episode = self._get_episode(job.episode_id)
        if not episode:
            raise ValueError("Episode not found for render job.")
        project = self._get_project(episode.project_id)
        if not project:
            raise ValueError("Project not found for render job.")

        if job.phase == RenderPhase.RESOLVE_IDENTITY:
            self._prepare_job_manifest(job, episode, project)

        if job.phase == RenderPhase.BUILD_SHOT_TIMELINE:
            self._advance_shot_timeline(job, episode, project)

        if job.phase == RenderPhase.BUILD_PROMPT_PACKET:
            self._advance_prompt_packet(job, episode, project)

        if job.phase == RenderPhase.AWAIT_PLAN_APPROVAL:
            return self.repository.save(job)

        if job.phase == RenderPhase.GENERATE_PREVIEW_AUDIO:
            self._advance_voice_lines(job, episode, project)

        if job.phase == RenderPhase.GENERATE_PREVIEW_STILLS:
            if not self._advance_still_candidates(job, episode, project):
                return self.repository.save(job)

        if job.phase == RenderPhase.ASSEMBLE_PAPER_CUT:
            self._advance_paper_cut(job, episode, project)

        if job.phase == RenderPhase.AWAIT_PREVIEW_APPROVAL:
            return self.repository.save(job)

        if job.phase == RenderPhase.GENERATE_MOTION_SHOTS:
            if not self._advance_motion_shots(job, episode, project):
                return self.repository.save(job)

        if job.phase == RenderPhase.ASSEMBLE_FINAL:
            self._advance_final_assembly(job, episode, project)

        return self.repository.save(job)

    def approve_plan(
        self,
        render_job_id: str,
        *,
        approved_unit_ids: list[str] | None = None,
    ) -> RenderJob:
        job = self.repository.get(render_job_id)
        if not job:
            raise ValueError("Render job not found.")
        if job.phase != RenderPhase.AWAIT_PLAN_APPROVAL:
            raise ValueError("Render plan is not awaiting approval.")

        timeline = self._shot_timeline_for_job(job)
        default_approved = [unit.unit_id for unit in timeline]
        approved = approved_unit_ids or default_approved
        approved_set = [unit_id for unit_id in approved if any(unit.unit_id == unit_id for unit in timeline)]
        if not approved_set:
            raise ValueError("At least one shot unit must be approved.")

        job.provider_tasks = [
            task
            for task in job.provider_tasks
            if task.task_kind not in {"preview_still", "motion_clip"}
        ]
        selected_stills = dict(job.asset_manifest.get("selected_stills", {}) or {})
        for unit_id in approved_set:
            selected_stills.pop(unit_id, None)
        job.asset_manifest["approved_unit_ids"] = approved_set
        job.asset_manifest["selected_stills"] = selected_stills
        job.asset_manifest["still_candidates"] = {}
        job.asset_manifest["generated_motion_clips"] = {}
        job.asset_manifest["blocked_unit_ids"] = []
        job.asset_manifest["blocked_units"] = {}
        job.asset_manifest["plan_approved_at"] = datetime.now(timezone.utc).isoformat()
        job.status = JobStatus.RUNNING
        job.state = RenderState.RENDERING
        job.phase = RenderPhase.GENERATE_PREVIEW_AUDIO
        job.decision_log.append(f"Prompt packet approved for {len(approved_set)} shot units.")
        return self.repository.save(job)

    def approve_preview(
        self,
        render_job_id: str,
        *,
        approved_unit_ids: list[str] | None = None,
        selected_stills: dict[str, str] | None = None,
        premium_unit_ids: list[str] | None = None,
    ) -> RenderJob:
        job = self.repository.get(render_job_id)
        if not job:
            raise ValueError("Render job not found.")
        if job.phase != RenderPhase.AWAIT_PREVIEW_APPROVAL:
            raise ValueError("Render preview is not awaiting approval.")
        blocked_unit_ids = set(job.asset_manifest.get("blocked_unit_ids") or [])
        if blocked_unit_ids:
            raise ValueError("Preview cannot be approved while blocked shot units still require review.")

        timeline = self._shot_timeline_for_job(job)
        candidate_map = self._still_candidates_by_unit(job)
        chosen_paths = dict(job.asset_manifest.get("selected_stills", {}) or {})
        for unit_id, chosen in (selected_stills or {}).items():
            candidate_paths = {candidate.get("path") for candidate in candidate_map.get(unit_id, []) if candidate.get("path")}
            if chosen not in candidate_paths:
                raise ValueError(f"Selected still for {unit_id} is not one of the generated candidates.")
            chosen_paths[unit_id] = chosen

        default_approved = [unit.unit_id for unit in timeline]
        approved = approved_unit_ids or default_approved
        approved_set = {unit_id for unit_id in approved if any(unit.unit_id == unit_id for unit in timeline)}
        if not approved_set:
            raise ValueError("At least one shot unit must be approved.")
        premium_set = {unit_id for unit_id in (premium_unit_ids or []) if unit_id in approved_set}

        job.provider_tasks = [
            task
            for task in job.provider_tasks
            if task.task_kind != "motion_clip" or str(task.metadata.get("unit_id")) not in approved_set
        ]
        job.asset_manifest["selected_stills"] = chosen_paths
        job.asset_manifest["approved_unit_ids"] = list(approved_set)
        job.asset_manifest["premium_unit_ids"] = list(premium_set)
        job.asset_manifest["generated_motion_clips"] = {
            unit_id: path
            for unit_id, path in dict(job.asset_manifest.get("generated_motion_clips", {}) or {}).items()
            if unit_id not in approved_set
        }
        job.asset_manifest["blocked_unit_ids"] = []
        job.asset_manifest["blocked_units"] = {}
        job.asset_manifest["preview_approved_at"] = datetime.now(timezone.utc).isoformat()
        job.status = JobStatus.RUNNING
        job.state = RenderState.RENDERING
        job.phase = RenderPhase.GENERATE_MOTION_SHOTS
        job.decision_log.append(f"Preview approved for {len(approved_set)} shot units.")
        if premium_set:
            job.decision_log.append(f"Premium rerender requested for {len(premium_set)} shot units.")
        return self.repository.save(job)

    def retry_blocked_units(self, render_job_id: str) -> RenderJob:
        job = self.repository.get(render_job_id)
        if not job:
            raise ValueError("Render job not found.")

        blocked_unit_ids = set(job.asset_manifest.get("blocked_unit_ids") or [])
        if not blocked_unit_ids:
            raise ValueError("Render job has no blocked shot units to retry.")

        if job.phase == RenderPhase.AWAIT_PLAN_APPROVAL:
            self._retry_blocked_preview_stills(job, blocked_unit_ids)
            return self.repository.save(job)

        if job.phase == RenderPhase.AWAIT_PREVIEW_APPROVAL:
            self._retry_blocked_motion_units(job, blocked_unit_ids)
            return self.repository.save(job)

        raise ValueError("Blocked shot units can only be retried from plan review or preview review.")

    def get_job(self, render_job_id: str) -> RenderJob | None:
        return self.repository.get(render_job_id)

    def latest_job_for_episode(self, episode_id: str) -> RenderJob | None:
        jobs = [job for job in self.repository.list() if job.episode_id == episode_id]
        if not jobs:
            return None
        return sorted(jobs, key=lambda job: job.updated_at, reverse=True)[0]

    def latest_successful_job_for_episode(self, episode_id: str) -> RenderJob | None:
        jobs = [job for job in self.repository.list() if job.episode_id == episode_id and job.status == JobStatus.SUCCEEDED]
        if not jobs:
            return None
        return sorted(jobs, key=lambda job: job.updated_at, reverse=True)[0]

    def _kickoff_provider_render(self, episode: Episode, project: ContentProject | None) -> RenderJob:
        provider_name = (
            project.provider_preferences.video_provider_name
            if project
            else self.settings.default_animation_provider
        )
        job = RenderJob(
            project_id=episode.project_id,
            episode_id=episode.episode_id,
            provider_name=provider_name,
            pipeline_type=episode.visual_pipeline,
            visual_mode=episode.visual_mode,
            status=JobStatus.RUNNING,
            state=RenderState.RENDERING,
            phase=RenderPhase.RESOLVE_IDENTITY,
            decision_log=[
                "Three-gate provider render job started.",
                f"Visual mode: {episode.visual_mode.value}",
                f"Visual style: {episode.visual_style.value}",
                f"Visual pipeline: {episode.visual_pipeline.value}",
            ],
        )
        self._prepare_job_manifest(job, episode, project)
        return job

    def _prepare_job_manifest(self, job: RenderJob, episode: Episode, project: ContentProject | None) -> None:
        render_dir = self._render_dir(episode)
        render_dir.mkdir(parents=True, exist_ok=True)
        project_assets = self.asset_service.list_project_assets(episode.project_id) if self.asset_service else {}
        asset_summary = self.asset_service.summarize_project_assets(episode.project_id) if self.asset_service else None
        asset_assembly = (
            self.asset_assembly_service.assemble_episode_assets(episode)
            if self.asset_assembly_service and project_assets
            else None
        )

        render_strategy = "three_gate_conversation"
        monthly_budget = project.provider_preferences.monthly_budget_usd if project else self.settings.render_cost_budget_monthly_usd
        month_spend = self._current_month_spend(episode.project_id)
        remaining_budget = max(monthly_budget - month_spend, 0.0)
        per_run_target = min(1.0, remaining_budget) if remaining_budget else 0.0

        job.render_strategy = render_strategy
        job.phase = RenderPhase.BUILD_SHOT_TIMELINE
        job.estimated_cost_usd = 0.0
        job.degraded = False
        job.asset_manifest = {
            "project_id": episode.project_id,
            "episode_id": episode.episode_id,
            "content_mode": episode.content_mode.value,
            "visual_pipeline": episode.visual_pipeline.value,
            "visual_mode": episode.visual_mode.value,
            "visual_style": episode.visual_style.value,
            "render_strategy": render_strategy,
            "preview_target_budget_usd": per_run_target or 1.0,
            "project_identity_pack": project.visual_identity_pack.model_dump(mode="json") if project else {},
            "canon_pack_snapshot": project.canon_pack.model_dump(mode="json") if project else {},
            "voice_casting_map": self._voice_casting_map(project) if project else {},
            "provider_preferences": project.provider_preferences.model_dump(mode="json") if project else {},
            "project_assets": {
                key: [asset.model_dump(mode="json") for asset in values]
                for key, values in project_assets.items()
            }
            if project_assets
            else {},
            "asset_summary": asset_summary.model_dump(mode="json") if asset_summary else None,
            "asset_assembly": asset_assembly.model_dump(mode="json") if asset_assembly else None,
            "shot_timeline": [],
            "prompt_packet": [],
            "timed_units": [],
            "voice_line_assets": {},
            "still_candidates": {},
            "selected_stills": {},
            "generated_motion_clips": {},
            "blocked_unit_ids": [],
            "blocked_units": {},
            "paper_cut_path": None,
            "paper_cut_subtitle_path": None,
            "paper_cut_audio_path": None,
            "approved_unit_ids": [],
            "premium_unit_ids": [],
            "render_dir": str(render_dir),
            "monthly_spend_before_job_usd": month_spend,
            "estimated_preview_cost_usd": 0.0,
            "estimated_final_cost_usd": 0.0,
            "actual_preview_cost_usd": 0.0,
            "actual_final_cost_usd": 0.0,
        }
        job.scene_plan = [shot.model_dump(mode="json") for shot in episode.shot_plan]
        job.provider_trace = self._provider_trace(project)
        job.metadata = {
            "render_dir": str(render_dir),
            "project_name": project.name if project else None,
            "render_strategy": render_strategy,
            "monthly_budget_usd": monthly_budget,
            "preview_target_budget_usd": per_run_target or 1.0,
        }
        job.decision_log.append(f"Resolved render strategy: {render_strategy}.")

    def _advance_shot_timeline(self, job: RenderJob, episode: Episode, project: ContentProject) -> None:
        timeline = build_scene_timeline(episode, project)
        candidate_count = 1 if episode.visual_mode == VisualMode.CHEAP else 2
        preview_target = float(job.asset_manifest.get("preview_target_budget_usd") or 1.0)
        preview_estimate = self._estimate_preview_cost_for_timeline(timeline, candidate_count)
        if preview_estimate > preview_target and candidate_count > 1:
            candidate_count = 1
            preview_estimate = self._estimate_preview_cost_for_timeline(timeline, candidate_count)
            job.degraded = True
            job.decision_log.append("Applied preview cost guardrail: reduced still candidates per shot to 1.")

        final_estimate = self._estimate_final_cost_for_timeline(timeline)
        job.asset_manifest["shot_timeline"] = [unit.model_dump(mode="json") for unit in timeline]
        job.asset_manifest["still_candidates_per_unit"] = candidate_count
        job.asset_manifest["estimated_preview_cost_usd"] = preview_estimate
        job.asset_manifest["estimated_final_cost_usd"] = final_estimate
        job.estimated_cost_usd = round(preview_estimate + final_estimate, 4)
        job.phase = RenderPhase.BUILD_PROMPT_PACKET
        job.decision_log.append(f"Built shot timeline with {len(timeline)} units.")

    def _advance_prompt_packet(self, job: RenderJob, episode: Episode, project: ContentProject) -> None:
        timeline = self._shot_timeline_for_job(job)
        prompt_packet = [self._build_prompt_packet_entry(unit, episode, project) for unit in timeline]
        job.asset_manifest["prompt_packet"] = prompt_packet
        job.asset_manifest["blocked_unit_ids"] = []
        job.asset_manifest["blocked_units"] = {}
        job.status = JobStatus.NEEDS_REVIEW
        job.state = RenderState.REVIEW_REQUIRED
        job.phase = RenderPhase.AWAIT_PLAN_APPROVAL
        job.decision_log.append(f"Built prompt packet with {len(prompt_packet)} reviewable shot prompts.")

    def _advance_voice_lines(self, job: RenderJob, episode: Episode, project: ContentProject) -> None:
        timeline = self._shot_timeline_for_job(job)
        approved_unit_ids = set(job.asset_manifest.get("approved_unit_ids") or [])
        timed_units = build_timed_units(
            [
                unit
                for unit in timeline
                if not approved_unit_ids or unit.unit_id in approved_unit_ids
            ],
            {},
            line_gap_seconds=0.25,
        )
        job.asset_manifest["voice_line_assets"] = {}
        job.asset_manifest["timed_units"] = [unit.model_dump(mode="json") for unit in timed_units]
        job.phase = RenderPhase.GENERATE_PREVIEW_STILLS
        job.decision_log.append("Skipped preview voice generation; using estimated line timing only.")

    def _advance_still_candidates(self, job: RenderJob, episode: Episode, project: ContentProject) -> bool:
        image_provider_name = project.provider_preferences.image_provider_name or self.settings.default_image_provider
        image_provider = self.provider_registry.get_image_provider(image_provider_name)
        render_dir = Path(str(job.metadata.get("render_dir")))
        timeline = self._shot_timeline_for_job(job)
        approved_unit_ids = set(job.asset_manifest.get("approved_unit_ids") or [])
        candidate_count = int(job.asset_manifest.get("still_candidates_per_unit") or 1)
        still_tasks = [task for task in job.provider_tasks if task.task_kind == "preview_still"]
        strict_replicate_preview = image_provider.name == "replicate_image" and bool(self.settings.replicate_api_token)
        submission_limit = 1 if strict_replicate_preview else None
        existing_specs = {
            (str(task.metadata.get("unit_id")), int(task.metadata.get("candidate_index") or 1))
            for task in still_tasks
        }
        missing_specs: list[dict[str, Any]] = []
        for unit in timeline:
            if approved_unit_ids and unit.unit_id not in approved_unit_ids:
                continue
            for candidate_index in range(1, candidate_count + 1):
                key = (unit.unit_id, candidate_index)
                if key in existing_specs:
                    continue
                missing_specs.append(
                    self._build_still_candidate_spec(unit, episode, project, candidate_index=candidate_index)
                )

        specs_to_submit = missing_specs if submission_limit is None else missing_specs[:submission_limit]
        submitted_count = 0
        for spec in specs_to_submit:
            submit_kwargs = {
                "prompt": spec["prompt"],
                "output_dir": str(render_dir / "stills"),
                "label": spec["label"],
                "reference_images": spec.get("reference_images"),
                "reference_tags": spec.get("reference_tags"),
                "aspect_ratio": "9:16",
                "seed": spec.get("seed"),
            }
            if image_provider.name == "replicate_image":
                submit_kwargs["allow_mock_fallback"] = not strict_replicate_preview
            submitted = image_provider.submit_image_prediction(**submit_kwargs)
            job.provider_tasks.append(
                ProviderTask(
                    provider_name=image_provider.name,
                    task_kind="preview_still",
                    model_name=str(submitted.get("model") or project.provider_preferences.image_model_name or self.settings.replicate_image_model),
                    external_id=submitted.get("external_id"),
                    state=self._provider_state_from_status(str(submitted.get("status", "queued"))),
                    input_reference=spec["prompt"],
                    output_references=[submitted["path"]] if submitted.get("path") else [],
                    metadata={**spec, **submitted},
                    error=submitted.get("error"),
                )
            )
            submitted_count += 1

        pending = False
        candidates_by_unit: dict[str, list[dict[str, Any]]] = {}
        blocked_units: dict[str, str] = {}
        for task in [task for task in job.provider_tasks if task.task_kind == "preview_still"]:
            unit_id = str(task.metadata.get("unit_id"))
            if approved_unit_ids and unit_id not in approved_unit_ids:
                continue
            if task.state != ProviderTaskState.SUCCEEDED:
                refreshed = image_provider.refresh_prediction(
                    task.metadata,
                    output_dir=str(render_dir / "stills"),
                    label=str(task.metadata.get("label", "still")),
                )
                task.metadata = refreshed
                task.state = self._provider_state_from_status(str(refreshed.get("status", "queued")))
                task.external_id = str(refreshed.get("external_id")) if refreshed.get("external_id") else task.external_id
                if refreshed.get("path"):
                    task.output_references = [str(refreshed["path"])]
                task.error = refreshed.get("error")
                if task.state == ProviderTaskState.FAILED:
                    blocked_units[unit_id] = task.error or str(task.metadata.get("status") or "still generation failed")
                    continue
            if task.state != ProviderTaskState.SUCCEEDED:
                pending = True
            if task.metadata.get("mock") and image_provider_name.startswith("replicate") and bool(self.settings.replicate_api_token):
                blocked_units[unit_id] = str(task.metadata.get("fallback_error") or "provider returned mock placeholder")
                continue
            candidates_by_unit.setdefault(unit_id, []).append(task.metadata)

        if len(missing_specs) > submitted_count:
            pending = True
            job.decision_log.append(
                f"Queued {submitted_count} preview still request{'s' if submitted_count != 1 else ''}; {len(missing_specs) - submitted_count} still waiting to avoid provider rate limits."
            )

        selected_stills = dict(job.asset_manifest.get("selected_stills", {}) or {})
        for unit_id, candidates in candidates_by_unit.items():
            sorted_candidates = sorted(candidates, key=lambda entry: int(entry.get("candidate_index") or 999))
            candidates_by_unit[unit_id] = sorted_candidates
            if unit_id not in selected_stills:
                first_path = next((str(candidate.get("path")) for candidate in sorted_candidates if candidate.get("path")), None)
                if first_path:
                    selected_stills[unit_id] = first_path

        job.asset_manifest["still_candidates"] = candidates_by_unit
        job.asset_manifest["selected_stills"] = selected_stills
        job.asset_manifest["blocked_unit_ids"] = sorted(blocked_units)
        job.asset_manifest["blocked_units"] = blocked_units
        job.asset_manifest["generated_stills"] = [candidate for values in candidates_by_unit.values() for candidate in values]
        if blocked_units:
            job.status = JobStatus.NEEDS_REVIEW
            job.state = RenderState.REVIEW_REQUIRED
            job.phase = RenderPhase.AWAIT_PLAN_APPROVAL
            job.decision_log.append(
                f"Preview still generation blocked for {len(blocked_units)} shot units; prompt packet needs revision before more spend."
            )
            return False
        if pending:
            job.decision_log.append("Still candidate generation tasks are still in progress.")
            return False

        job.phase = RenderPhase.ASSEMBLE_PAPER_CUT
        job.decision_log.append("Still candidates completed.")
        return True

    def _advance_paper_cut(self, job: RenderJob, episode: Episode, project: ContentProject) -> None:
        render_dir = Path(str(job.metadata.get("render_dir")))
        approved_unit_ids = set(job.asset_manifest.get("approved_unit_ids") or [])
        timeline = [unit for unit in self._shot_timeline_for_job(job) if not approved_unit_ids or unit.unit_id in approved_unit_ids]
        timed_units = [unit for unit in self._timed_units_for_job(job) if not approved_unit_ids or unit.unit_id in approved_unit_ids]
        voice_assets = dict(job.asset_manifest.get("voice_line_assets", {}) or {})
        selected_stills = dict(job.asset_manifest.get("selected_stills", {}) or {})

        try:
            preview = assemble_paper_cut(
                units=timeline,
                timed_units=timed_units,
                selected_stills_by_unit=selected_stills,
                voice_assets_by_unit=voice_assets,
                render_dir=render_dir,
                settings=self.settings,
                output_stem=episode.episode_id,
            )
        except Exception as exc:
            self._fail_job(job, f"Paper-cut assembly failed: {exc}")
            return

        job.asset_manifest.update(preview)
        job.asset_manifest["actual_preview_cost_usd"] = round(
            sum(
                float(task.metadata.get("actual_cost_usd") or task.metadata.get("estimated_cost_usd") or 0.0)
                for task in job.provider_tasks
                if task.task_kind in {"voice_line", "preview_still"}
            ),
            4,
        )
        job.status = JobStatus.NEEDS_REVIEW
        job.state = RenderState.REVIEW_REQUIRED
        job.phase = RenderPhase.AWAIT_PREVIEW_APPROVAL
        job.decision_log.append("Paper cut assembled and ready for approval.")

    def _retry_blocked_preview_stills(self, job: RenderJob, blocked_unit_ids: set[str]) -> None:
        job.provider_tasks = [
            task
            for task in job.provider_tasks
            if not (
                task.task_kind == "preview_still"
                and str(task.metadata.get("unit_id")) in blocked_unit_ids
            )
        ]
        still_candidates = dict(job.asset_manifest.get("still_candidates", {}) or {})
        selected_stills = dict(job.asset_manifest.get("selected_stills", {}) or {})
        generated_stills = [
            candidate
            for candidate in list(job.asset_manifest.get("generated_stills", []) or [])
            if str(candidate.get("unit_id")) not in blocked_unit_ids
        ]
        for unit_id in blocked_unit_ids:
            still_candidates.pop(unit_id, None)
            selected_stills.pop(unit_id, None)

        job.asset_manifest["still_candidates"] = still_candidates
        job.asset_manifest["selected_stills"] = selected_stills
        job.asset_manifest["generated_stills"] = generated_stills
        job.asset_manifest["blocked_unit_ids"] = []
        job.asset_manifest["blocked_units"] = {}
        job.status = JobStatus.RUNNING
        job.state = RenderState.RENDERING
        job.phase = RenderPhase.GENERATE_PREVIEW_STILLS
        job.error = None
        job.decision_log.append(
            f"Retrying preview still generation for {len(blocked_unit_ids)} blocked shot unit{'s' if len(blocked_unit_ids) != 1 else ''}."
        )

    def _retry_blocked_motion_units(self, job: RenderJob, blocked_unit_ids: set[str]) -> None:
        job.provider_tasks = [
            task
            for task in job.provider_tasks
            if not (
                task.task_kind == "motion_clip"
                and str(task.metadata.get("unit_id")) in blocked_unit_ids
            )
        ]
        motion_paths = dict(job.asset_manifest.get("generated_motion_clips", {}) or {})
        generated_clips = [
            clip
            for clip in list(job.asset_manifest.get("generated_clips", []) or [])
            if str(clip.get("unit_id")) not in blocked_unit_ids
        ]
        for unit_id in blocked_unit_ids:
            motion_paths.pop(unit_id, None)

        job.asset_manifest["generated_motion_clips"] = motion_paths
        job.asset_manifest["generated_clips"] = generated_clips
        job.asset_manifest["blocked_unit_ids"] = []
        job.asset_manifest["blocked_units"] = {}
        job.status = JobStatus.RUNNING
        job.state = RenderState.RENDERING
        job.phase = RenderPhase.GENERATE_MOTION_SHOTS
        job.error = None
        job.decision_log.append(
            f"Retrying motion generation for {len(blocked_unit_ids)} blocked shot unit{'s' if len(blocked_unit_ids) != 1 else ''}."
        )

    def _advance_motion_shots(self, job: RenderJob, episode: Episode, project: ContentProject) -> bool:
        render_dir = Path(str(job.metadata.get("render_dir")))
        timeline_map = {unit.unit_id: unit for unit in self._shot_timeline_for_job(job)}
        timed_map = {unit.unit_id: unit for unit in self._timed_units_for_job(job)}
        selected_stills = dict(job.asset_manifest.get("selected_stills", {}) or {})
        approved_unit_ids = list(job.asset_manifest.get("approved_unit_ids") or [])
        premium_unit_ids = set(job.asset_manifest.get("premium_unit_ids") or [])
        video_provider_name = project.provider_preferences.video_provider_name or self.settings.default_animation_provider
        video_provider = self.provider_registry.get_animation_provider(video_provider_name)

        if not approved_unit_ids:
            self._fail_job(job, "No approved shot units found for motion generation.")
            return False

        existing_tasks = {
            str(task.metadata.get("unit_id")): task
            for task in job.provider_tasks
            if task.task_kind == "motion_clip"
        }
        motion_paths_by_unit = dict(job.asset_manifest.get("generated_motion_clips", {}) or {})
        blocked_units: dict[str, str] = {}

        for unit_id in approved_unit_ids:
            unit = timeline_map[unit_id]
            timed_unit = timed_map[unit_id]
            if unit_id in existing_tasks:
                continue
            image_path = selected_stills.get(unit_id)
            if not image_path:
                self._fail_job(job, f"No approved still selected for {unit_id}.")
                return False
            if not unit.allow_motion_generation:
                blocked_units[unit_id] = "Approved unit is not eligible for motion generation."
                continue
            prepared_image_path = self._prepare_motion_reference_image(
                image_path=image_path,
                output_dir=render_dir / "motion_refs",
                label=unit_id,
            )
            if not prepared_image_path:
                self._fail_job(job, f"Could not prepare motion reference image for {unit_id}.")
                return False

            spec = self._build_motion_spec(
                unit,
                timed_unit,
                episode,
                project,
                image_path=str(prepared_image_path),
                premium=unit_id in premium_unit_ids,
            )
            submitted = video_provider.submit_video_prediction(
                prompt=spec["prompt"],
                output_dir=str(render_dir / "clips"),
                label=spec["label"],
                model_name=spec.get("model_name"),
                image=spec.get("image"),
                aspect_ratio="9:16",
                duration_seconds=spec["duration_seconds"],
            )
            job.provider_tasks.append(
                ProviderTask(
                    provider_name=video_provider.name,
                    task_kind="motion_clip",
                    model_name=str(submitted.get("model") or project.provider_preferences.video_model_name or self.settings.replicate_video_model),
                    external_id=submitted.get("external_id"),
                    state=self._provider_state_from_status(str(submitted.get("status", "queued"))),
                    input_reference=spec["prompt"],
                    output_references=[submitted["path"]] if submitted.get("path") else [],
                    metadata={**spec, **submitted, "native_audio_expected": True},
                )
            )

        pending = False
        for task in [task for task in job.provider_tasks if task.task_kind == "motion_clip"]:
            unit_id = str(task.metadata.get("unit_id"))
            if unit_id not in approved_unit_ids:
                continue
            if task.metadata.get("mock") and bool(self.settings.replicate_api_token):
                blocked_units[unit_id] = str(task.metadata.get("fallback_error") or "provider returned mock motion clip")
                continue
            if task.state == ProviderTaskState.SUCCEEDED and task.metadata.get("path"):
                motion_paths_by_unit[unit_id] = str(task.metadata["path"])
                continue
            if task.state != ProviderTaskState.SUCCEEDED and task.provider_name != "static_preview":
                refreshed = video_provider.refresh_prediction(
                    task.metadata,
                    output_dir=str(render_dir / "clips"),
                    label=str(task.metadata.get("label", "clip")),
                )
                task.metadata = refreshed
                task.state = self._provider_state_from_status(str(refreshed.get("status", "queued")))
                if refreshed.get("path"):
                    task.output_references = [str(refreshed["path"])]
                task.error = refreshed.get("error")
                if task.state == ProviderTaskState.FAILED:
                    blocked_units[unit_id] = task.error or str(task.metadata.get("status") or "motion generation failed")
                    continue
            if task.state != ProviderTaskState.SUCCEEDED:
                pending = True
            if task.metadata.get("path"):
                motion_paths_by_unit[unit_id] = str(task.metadata["path"])

        job.asset_manifest["generated_motion_clips"] = motion_paths_by_unit
        job.asset_manifest["blocked_unit_ids"] = sorted(blocked_units)
        job.asset_manifest["blocked_units"] = blocked_units
        job.asset_manifest["generated_clips"] = [
            {"unit_id": unit_id, "path": path}
            for unit_id, path in motion_paths_by_unit.items()
        ]
        if blocked_units:
            job.status = JobStatus.NEEDS_REVIEW
            job.state = RenderState.REVIEW_REQUIRED
            job.phase = RenderPhase.AWAIT_PREVIEW_APPROVAL
            job.decision_log.append(
                f"Motion generation blocked for {len(blocked_units)} approved shot units; review required before final assembly."
            )
            return False
        if pending:
            job.decision_log.append("Motion generation tasks are still in progress.")
            return False
        missing_motion_units = sorted(unit_id for unit_id in approved_unit_ids if unit_id not in motion_paths_by_unit)
        if missing_motion_units:
            for unit_id in missing_motion_units:
                blocked_units[unit_id] = "Approved unit is missing a generated motion clip."
            job.asset_manifest["blocked_unit_ids"] = sorted(blocked_units)
            job.asset_manifest["blocked_units"] = blocked_units
            job.status = JobStatus.NEEDS_REVIEW
            job.state = RenderState.REVIEW_REQUIRED
            job.phase = RenderPhase.AWAIT_PREVIEW_APPROVAL
            job.decision_log.append(
                f"Motion generation blocked for {len(blocked_units)} approved shot units; review required before final assembly."
            )
            return False

        job.phase = RenderPhase.ASSEMBLE_FINAL
        job.decision_log.append("Motion clips completed.")
        return True

    def _advance_final_assembly(self, job: RenderJob, episode: Episode, project: ContentProject) -> None:
        render_dir = Path(str(job.metadata.get("render_dir")))
        approved_unit_ids = set(job.asset_manifest.get("approved_unit_ids") or [])
        timed_units = [unit for unit in self._timed_units_for_job(job) if unit.unit_id in approved_unit_ids]
        timeline_map = {unit.unit_id: unit for unit in self._shot_timeline_for_job(job)}
        motion_paths = {str(key): str(value) for key, value in (job.asset_manifest.get("generated_motion_clips", {}) or {}).items()}
        missing_motion_units = sorted(unit_id for unit_id in approved_unit_ids if unit_id not in motion_paths)
        if missing_motion_units:
            self._fail_job(job, f"Final assembly blocked: missing motion clips for {', '.join(missing_motion_units)}.")
            return
        preview_voice_assets = dict(job.asset_manifest.get("voice_line_assets", {}) or {})
        try:
            final_voice_assets = self._build_final_voice_assets(
                timed_units=timed_units,
                timeline_map=timeline_map,
                motion_paths=motion_paths,
                preview_voice_assets=preview_voice_assets,
                render_dir=render_dir,
            )
        except RuntimeError as exc:
            self._fail_job(job, f"Final assembly blocked: {exc}")
            return
        editorial_plan = self._build_editorial_plan(
            episode=episode,
            project=project,
            timed_units=timed_units,
            timeline_map=timeline_map,
            motion_paths=motion_paths,
            voice_assets_by_unit=final_voice_assets,
        )
        edited_timed_units, edited_voice_assets, segment_edits_by_unit = self._apply_editorial_plan(
            timed_units=timed_units,
            editorial_plan=editorial_plan,
            voice_assets_by_unit=final_voice_assets,
            render_dir=render_dir,
        )
        subtitle_path = job.asset_manifest.get("paper_cut_subtitle_path")

        try:
            render_result = assemble_final_cut(
                timed_units=edited_timed_units,
                motion_paths_by_unit=motion_paths,
                voice_assets_by_unit=edited_voice_assets,
                subtitle_path=str(subtitle_path) if subtitle_path else None,
                segment_edits_by_unit=segment_edits_by_unit,
                render_dir=render_dir,
                settings=self.settings,
                output_stem=episode.episode_id,
            )
        except Exception as exc:
            self._fail_job(job, f"Final assembly failed: {exc}")
            return

        job.status = JobStatus.SUCCEEDED
        job.state = RenderState.SUCCEEDED
        job.phase = RenderPhase.COMPLETE
        job.output_video_path = str(render_result["output_video_path"])
        job.input_assets = list(motion_paths.values()) + [
            str(asset.get("path"))
            for asset in edited_voice_assets.values()
            if asset.get("path")
        ]
        job.asset_manifest["editorial_plan"] = editorial_plan
        job.asset_manifest["edited_timed_units"] = [unit.model_dump(mode="json") for unit in edited_timed_units]
        job.asset_manifest["final_voice_assets"] = edited_voice_assets
        job.asset_manifest["actual_final_cost_usd"] = round(
            sum(
                float(task.metadata.get("actual_cost_usd") or task.metadata.get("estimated_cost_usd") or 0.0)
                for task in job.provider_tasks
                if task.task_kind == "motion_clip"
            ),
            4,
        )
        job.actual_cost_usd = round(
            sum(float(task.metadata.get("actual_cost_usd") or task.metadata.get("estimated_cost_usd") or 0.0) for task in job.provider_tasks),
            4,
        )
        job.metadata = {
            **job.metadata,
            "render_result": render_result,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        planner_name = str(editorial_plan.get("planner_name") or "editorial_planner")
        job.decision_log.append(f"Built editorial plan with {planner_name}.")
        job.decision_log.append("Assembled final clip from approved motion units.")

    def _advance_stills(self, job: RenderJob, episode: Episode, project: ContentProject) -> bool:
        image_provider_name = project.provider_preferences.image_provider_name or self.settings.default_image_provider
        image_provider = self.provider_registry.get_image_provider(image_provider_name)
        render_dir = Path(str(job.metadata.get("render_dir")))
        still_tasks = [task for task in job.provider_tasks if task.task_kind == "image_still"]

        if not still_tasks:
            for spec in self._build_still_specs(episode, project, render_strategy=job.render_strategy):
                submitted = image_provider.submit_image_prediction(
                    prompt=spec["prompt"],
                    output_dir=str(render_dir / "stills"),
                    label=spec["label"],
                    reference_images=spec.get("reference_images"),
                    reference_tags=spec.get("reference_tags"),
                    aspect_ratio="9:16",
                )
                task = ProviderTask(
                    provider_name=image_provider.name,
                    task_kind="image_still",
                    model_name=str(submitted.get("model") or project.provider_preferences.image_model_name or self.settings.replicate_image_model),
                    external_id=submitted.get("external_id"),
                    state=self._provider_state_from_status(str(submitted.get("status", "queued"))),
                    input_reference=spec["prompt"],
                    output_references=[submitted["path"]] if submitted.get("path") else [],
                    metadata={
                        **spec,
                        **submitted,
                    },
                )
                job.provider_tasks.append(task)

        pending = False
        generated_stills: list[dict[str, Any]] = []
        for task in [task for task in job.provider_tasks if task.task_kind == "image_still"]:
            if task.state == ProviderTaskState.SUCCEEDED:
                generated_stills.append(task.metadata)
                continue
            refreshed = image_provider.refresh_prediction(
                task.metadata,
                output_dir=str(render_dir / "stills"),
                label=str(task.metadata.get("label", "still")),
            )
            task.metadata = refreshed
            task.state = self._provider_state_from_status(str(refreshed.get("status", "queued")))
            task.external_id = str(refreshed.get("external_id")) if refreshed.get("external_id") else task.external_id
            if refreshed.get("path"):
                task.output_references = [str(refreshed["path"])]
            task.error = refreshed.get("error")
            if task.state == ProviderTaskState.FAILED:
                self._fail_job(job, f"Still generation failed: {task.error or task.metadata.get('status')}")
                return False
            if task.state != ProviderTaskState.SUCCEEDED:
                pending = True
            generated_stills.append(task.metadata)

        job.asset_manifest["generated_stills"] = generated_stills
        if pending:
            job.decision_log.append("Still generation tasks are still in progress.")
            return False

        job.phase = RenderPhase.GENERATE_MOTION_SHOTS
        job.decision_log.append("Still generation completed.")
        return True

    def _advance_video(self, job: RenderJob, episode: Episode, project: ContentProject) -> bool:
        video_provider_name = project.provider_preferences.video_provider_name or self.settings.default_animation_provider
        video_provider = self.provider_registry.get_animation_provider(video_provider_name)
        render_dir = Path(str(job.metadata.get("render_dir")))
        clip_tasks = [task for task in job.provider_tasks if task.task_kind == "video_clip"]
        still_outputs = [entry for entry in job.asset_manifest.get("generated_stills", []) if isinstance(entry, dict)]
        still_by_label = {str(entry.get("label")): entry for entry in still_outputs if entry.get("label")}

        if not clip_tasks:
            for spec in self._build_video_specs(
                episode,
                project,
                render_strategy=job.render_strategy,
                still_by_label=still_by_label,
            ):
                submitted = video_provider.submit_video_prediction(
                    prompt=spec["prompt"],
                    output_dir=str(render_dir / "clips"),
                    label=spec["label"],
                    image=spec.get("image"),
                    aspect_ratio="9:16",
                    duration_seconds=spec["duration_seconds"],
                )
                task = ProviderTask(
                    provider_name=video_provider.name,
                    task_kind="video_clip",
                    model_name=str(submitted.get("model") or project.provider_preferences.video_model_name or self.settings.replicate_video_model),
                    external_id=submitted.get("external_id"),
                    state=self._provider_state_from_status(str(submitted.get("status", "queued"))),
                    input_reference=spec["prompt"],
                    output_references=[submitted["path"]] if submitted.get("path") else [],
                    metadata={**spec, **submitted},
                )
                job.provider_tasks.append(task)

        pending = False
        generated_clips: list[dict[str, Any]] = []
        for task in [task for task in job.provider_tasks if task.task_kind == "video_clip"]:
            if task.state == ProviderTaskState.SUCCEEDED:
                generated_clips.append(task.metadata)
                continue
            refreshed = video_provider.refresh_prediction(
                task.metadata,
                output_dir=str(render_dir / "clips"),
                label=str(task.metadata.get("label", "clip")),
            )
            task.metadata = refreshed
            task.state = self._provider_state_from_status(str(refreshed.get("status", "queued")))
            if refreshed.get("path"):
                task.output_references = [str(refreshed["path"])]
            task.error = refreshed.get("error")
            if task.state == ProviderTaskState.FAILED:
                fallback_path = self._render_still_fallback_clip(
                    image_path=str(task.metadata.get("image") or ""),
                    output_dir=render_dir / "clips",
                    label=str(task.metadata.get("label", "clip")),
                    duration_seconds=int(task.metadata.get("duration_seconds") or 5),
                )
                if not fallback_path:
                    self._fail_job(job, f"Video generation failed: {task.error or task.metadata.get('status')}")
                    return False
                task.state = ProviderTaskState.SUCCEEDED
                task.error = None
                task.output_references = [str(fallback_path)]
                task.metadata = {
                    **task.metadata,
                    "status": "succeeded",
                    "path": str(fallback_path),
                    "fallback_used": True,
                    "fallback_reason": refreshed.get("error") or refreshed.get("status"),
                }
                job.degraded = True
                job.decision_log.append(
                    f"Video generation failed for {task.metadata.get('label', 'clip')}; used still-to-video fallback."
                )
            if task.state != ProviderTaskState.SUCCEEDED:
                pending = True
            generated_clips.append(task.metadata)

        job.asset_manifest["generated_clips"] = generated_clips
        if pending:
            job.decision_log.append("Video generation tasks are still in progress.")
            return False

        job.phase = RenderPhase.GENERATE_PREVIEW_AUDIO
        job.decision_log.append("Video generation completed.")
        return True

    def _advance_audio(self, job: RenderJob, episode: Episode, project: ContentProject) -> None:
        render_dir = Path(str(job.metadata.get("render_dir")))
        voice_provider_name = project.provider_preferences.voice_provider_name or self.settings.default_tts_provider
        voice_provider = self.provider_registry.get_voice_provider(voice_provider_name)
        subtitle_provider = self.provider_registry.get_subtitle_provider()
        music_provider = self.provider_registry.get_music_provider()

        voice_lines = [line.model_dump(mode="json") for line in episode.dialogue]
        voice_lines.extend(
            {
                "character_id": "narrator",
                "speaker_name": "Narrator",
                "text": line,
                "delivery_note": "voiceover",
                "emotion": "focused",
            }
            for line in episode.optional_narrator_track
        )
        voice_asset = voice_provider.generate_voice(voice_lines, str(render_dir / "audio"))
        job.provider_tasks.append(
            ProviderTask(
                provider_name=voice_provider.name,
                task_kind="voice_audio",
                model_name=str(project.provider_preferences.voice_model_name or self.settings.replicate_voice_model),
                state=ProviderTaskState.SUCCEEDED,
                input_reference=f"{len(voice_lines)} lines",
                output_references=[str(voice_asset.get("path"))] if voice_asset.get("path") else [],
                metadata=voice_asset,
            )
        )
        subtitle_asset = subtitle_provider.generate_subtitles(episode, str(render_dir))
        music_asset = music_provider.generate_music_bed(episode.tone_mode.value, str(render_dir))

        job.asset_manifest["audio_asset"] = voice_asset
        job.asset_manifest["subtitle_asset"] = subtitle_asset
        job.asset_manifest["music_asset"] = music_asset
        job.phase = RenderPhase.ASSEMBLE_FINAL
        job.decision_log.append("Generated voice, subtitles, and music metadata.")

    def _advance_assembly(self, job: RenderJob, episode: Episode, project: ContentProject) -> None:
        render_dir = Path(str(job.metadata.get("render_dir")))
        voice_asset = job.asset_manifest.get("audio_asset") or {}
        generated_clip_paths = [
            str(entry.get("path"))
            for entry in job.asset_manifest.get("generated_clips", [])
            if isinstance(entry, dict) and entry.get("path")
        ]

        try:
            if generated_clip_paths and ffmpeg_available(self.settings):
                render_result, output_video_path = self._assemble_provider_clips(
                    episode=episode,
                    render_dir=render_dir,
                    clip_paths=generated_clip_paths,
                    voice_asset=voice_asset,
                )
                job.decision_log.append("Assembled final output from provider-generated clip assets.")
            else:
                render_result, output_video_path = self._render_with_ffmpeg_or_placeholder(
                    episode=episode,
                    render_dir=render_dir,
                    voice_asset=voice_asset,
                    job=job,
                )
                job.decision_log.append("Fell back to storyboard assembly for final output.")
        except Exception as exc:
            self._fail_job(job, f"Assembly failed: {exc}")
            return

        job.status = JobStatus.SUCCEEDED
        job.state = RenderState.SUCCEEDED
        job.phase = RenderPhase.COMPLETE
        job.output_video_path = str(output_video_path)
        job.input_assets = generated_clip_paths + [
            str(job.asset_manifest.get("subtitle_asset", {}).get("path") or ""),
            str(voice_asset.get("path") or ""),
        ]
        job.actual_cost_usd = round(
            sum(float(task.metadata.get("actual_cost_usd") or task.metadata.get("estimated_cost_usd") or 0.0) for task in job.provider_tasks)
            + float(voice_asset.get("actual_cost_usd") or voice_asset.get("estimated_cost_usd") or 0.0),
            4,
        )
        job.metadata = {
            **job.metadata,
            "render_result": render_result,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    def _render_legacy_episode(self, episode: Episode, provider_name: str | None = None) -> RenderJob:
        render_dir = self.output_dir / "renders" / episode.episode_id
        render_dir.mkdir(parents=True, exist_ok=True)

        job = RenderJob(
            project_id=episode.project_id,
            episode_id=episode.episode_id,
            provider_name=provider_name or episode.visual_mode.value,
            pipeline_type=episode.visual_pipeline,
            visual_mode=episode.visual_mode,
            status=JobStatus.RUNNING,
            state=RenderState.RENDERING,
            phase=RenderPhase.ASSEMBLE_FINAL,
            decision_log=[
                "Legacy local render job started",
                f"Visual mode: {episode.visual_mode.value}",
                f"Visual style: {episode.visual_style.value}",
                f"Visual pipeline: {episode.visual_pipeline.value}",
            ],
        )
        self.repository.save(job)

        try:
            image_provider = self.provider_registry.get_image_provider()
            animation_provider = self.provider_registry.get_animation_provider()
            voice_provider = self.provider_registry.get_voice_provider()
            lipsync_provider = self.provider_registry.get_lipsync_provider()
            subtitle_provider = self.provider_registry.get_subtitle_provider()
            music_provider = self.provider_registry.get_music_provider()

            character_assets = [
                image_provider.generate_character_asset(character, episode.visual_style.value, str(render_dir))
                for character in self._resolve_characters(episode)
            ]
            shot_assets = [
                animation_provider.animate_scene(
                    {
                        "shot_id": shot.shot_id,
                        "camera": shot.camera,
                        "setting": shot.setting,
                        "notes": shot.animation_notes,
                    },
                    str(render_dir),
                )
                for shot in episode.shot_plan
            ]

            voice_lines = [line.model_dump(mode="json") for line in episode.dialogue]
            voice_lines.extend(
                {
                    "character_id": "narrator",
                    "speaker_name": "Narrator",
                    "text": line,
                    "delivery_note": "voiceover",
                    "emotion": "focused",
                }
                for line in episode.optional_narrator_track
            )
            voice_asset = voice_provider.generate_voice(voice_lines, str(render_dir))
            lipsync_asset = lipsync_provider.generate_lipsync(voice_asset, str(render_dir))
            subtitle_asset = subtitle_provider.generate_subtitles(episode, str(render_dir))
            music_asset = music_provider.generate_music_bed(episode.tone_mode.value, str(render_dir))

            project_assets = self.asset_service.list_project_assets(episode.project_id) if self.asset_service else {}
            asset_summary = self.asset_service.summarize_project_assets(episode.project_id) if self.asset_service else None
            asset_assembly = (
                self.asset_assembly_service.assemble_episode_assets(episode)
                if self.asset_assembly_service and project_assets
                else None
            )

            manifest = {
                "project_id": episode.project_id,
                "episode_id": episode.episode_id,
                "content_mode": episode.content_mode.value,
                "visual_pipeline": episode.visual_pipeline.value,
                "visual_mode": episode.visual_mode.value,
                "visual_style": episode.visual_style.value,
                "character_assets": character_assets,
                "shot_assets": shot_assets,
                "voice_asset": voice_asset,
                "lipsync_asset": lipsync_asset,
                "subtitle_asset": subtitle_asset,
                "music_asset": music_asset,
                "project_assets": {
                    key: [asset.model_dump(mode="json") for asset in values]
                    for key, values in project_assets.items()
                }
                if project_assets
                else {},
                "asset_summary": asset_summary.model_dump(mode="json") if asset_summary else None,
                "asset_assembly": asset_assembly.model_dump(mode="json") if asset_assembly else None,
            }
            manifest_path = render_dir / f"{episode.episode_id}_manifest.json"
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            render_result, output_video_path = self._render_with_ffmpeg_or_placeholder(
                episode=episode,
                render_dir=render_dir,
                voice_asset=voice_asset,
                job=job,
            )

            job.status = JobStatus.SUCCEEDED
            job.state = RenderState.SUCCEEDED
            job.phase = RenderPhase.COMPLETE
            job.output_video_path = str(output_video_path)
            job.input_assets = [
                *[asset["path"] for asset in character_assets if asset.get("path")],
                *[asset["path"] for asset in shot_assets if asset.get("path")],
                subtitle_asset["path"],
                voice_asset["path"],
            ]
            job.asset_manifest = manifest
            job.scene_plan = [shot.model_dump(mode="json") for shot in episode.shot_plan]
            job.provider_trace = [
                image_provider.name,
                animation_provider.name,
                voice_provider.name,
                lipsync_provider.name,
                subtitle_provider.name,
                music_provider.name,
            ]
            job.metadata = {
                "manifest_path": str(manifest_path),
                "pipeline_type": episode.visual_pipeline.value,
                "render_result": render_result,
            }
            job.decision_log.extend(
                [
                    f"Used the {episode.visual_pipeline.value} asset strategy.",
                    self._mode_note(episode.visual_mode),
                    f"Output artifact: {output_video_path}",
                ]
            )
        except Exception as exc:
            self._fail_job(job, f"Render failed: {exc}")

        return self.repository.save(job)

    def _assemble_provider_clips(
        self,
        *,
        episode: Episode,
        render_dir: Path,
        clip_paths: list[str],
        voice_asset: dict[str, Any],
    ) -> tuple[dict[str, Any], Path]:
        ffmpeg_path = shutil.which(self.settings.ffmpeg_path)
        if not ffmpeg_path:
            raise RuntimeError("ffmpeg is required to assemble provider-generated clips.")

        concat_path = render_dir / "provider_concat.txt"
        concat_path.write_text(
            "\n".join(f"file '{Path(path).resolve().as_posix()}'" for path in clip_paths),
            encoding="utf-8",
        )
        stitched_video = render_dir / f"{episode.episode_id}_provider_silent.mp4"
        concat_command = [
            ffmpeg_path,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_path),
            "-c",
            "copy",
            str(stitched_video),
        ]
        subprocess.run(concat_command, check=True, capture_output=True, text=True)

        audio_path = normalize_audio_asset(voice_asset, self.settings, render_dir)
        final_output = render_dir / f"{episode.episode_id}.mp4"
        if audio_path:
            mux_command = [
                ffmpeg_path,
                "-y",
                "-i",
                str(stitched_video),
                "-i",
                audio_path,
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(final_output),
            ]
        else:
            mux_command = [
                ffmpeg_path,
                "-y",
                "-i",
                str(stitched_video),
                "-c",
                "copy",
                str(final_output),
            ]
        subprocess.run(mux_command, check=True, capture_output=True, text=True)
        return (
            {
                "output_video_path": str(final_output),
                "assembly_mode": "provider_concat",
                "clip_count": len(clip_paths),
                "stitched_video_path": str(stitched_video),
                "audio_path": audio_path,
            },
            final_output,
        )

    def _render_still_fallback_clip(
        self,
        *,
        image_path: str,
        output_dir: Path,
        label: str,
        duration_seconds: int,
    ) -> Path | None:
        if not image_path:
            return None
        source = Path(image_path)
        if not source.exists():
            return None
        ffmpeg_path = shutil.which(self.settings.ffmpeg_path)
        if not ffmpeg_path:
            return None

        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{label}_fallback.mp4"
        fps = max(int(self.settings.render_fps), 12)
        frame_count = fps * max(duration_seconds, 1)
        vf = (
            f"scale={self.settings.render_width}:{self.settings.render_height}:force_original_aspect_ratio=increase,"
            f"crop={self.settings.render_width}:{self.settings.render_height},"
            f"zoompan=z='min(zoom+0.0012,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frame_count}:s={self.settings.render_width}x{self.settings.render_height}:fps={fps},"
            "format=yuv420p"
        )
        command = [
            ffmpeg_path,
            "-y",
            "-loop",
            "1",
            "-i",
            str(source),
            "-t",
            str(max(duration_seconds, 1)),
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ]
        subprocess.run(command, check=True, capture_output=True, text=True)
        return output_path

    def _prepare_motion_reference_image(
        self,
        *,
        image_path: str,
        output_dir: Path,
        label: str,
    ) -> Path | None:
        source = Path(image_path)
        if not source.exists():
            return None
        ffmpeg_path = shutil.which(self.settings.ffmpeg_path)
        if not ffmpeg_path:
            return None

        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{label}_fullframe.jpg"
        command = [
            ffmpeg_path,
            "-y",
            "-i",
            str(source),
            "-vf",
            (
                f"scale={self.settings.render_width}:{self.settings.render_height}:force_original_aspect_ratio=increase,"
                f"crop={self.settings.render_width}:{self.settings.render_height},format=yuv420p"
            ),
            "-frames:v",
            "1",
            str(output_path),
        ]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError:
            return None
        return output_path if output_path.exists() else None

    def _render_with_ffmpeg_or_placeholder(
        self,
        *,
        episode: Episode,
        render_dir: Path,
        voice_asset: dict[str, Any],
        job: RenderJob,
    ) -> tuple[dict[str, object], Path]:
        if ffmpeg_available(self.settings):
            render_result = render_storyboard_video(
                episode,
                render_dir=render_dir,
                voice_asset=voice_asset,
                settings=self.settings,
            )
            output_video_path = Path(str(render_result["output_video_path"]))
            job.decision_log.append("Used ffmpeg storyboard renderer for a real video output.")
            return render_result, output_video_path

        output_video_path = self._render_placeholder_video(render_dir / f"{episode.episode_id}.mp4", episode)
        render_result = {"output_video_path": str(output_video_path), "placeholder": True}
        job.decision_log.append("ffmpeg unavailable; generated placeholder render instead of a real composited video.")
        return render_result, output_video_path

    def _render_placeholder_video(self, output_path: Path, episode: Episode) -> Path:
        ffmpeg_path = shutil.which("ffmpeg")
        if not ffmpeg_path:
            output_path.write_text("ffmpeg not available; use manifest for downstream rendering", encoding="utf-8")
            return output_path

        duration = sum(shot.estimated_duration_seconds for shot in episode.shot_plan)
        subprocess.run(
            [
                ffmpeg_path,
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c=0x101828:s=720x1280:d={max(duration, 4)}",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=44100:cl=stereo",
                "-shortest",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                str(output_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return output_path

    def _get_project(self, project_id: str) -> ContentProject | None:
        return self.project_repository.get(project_id) if self.project_repository else None

    def _get_episode(self, episode_id: str) -> Episode | None:
        return self.episode_repository.get(episode_id) if self.episode_repository else None

    def _should_use_replicate_pipeline(self, project: ContentProject | None, provider_name: str | None) -> bool:
        if provider_name and provider_name.startswith("replicate"):
            return True
        if project:
            return any(
                provider.startswith("replicate")
                for provider in (
                    project.provider_preferences.image_provider_name,
                    project.provider_preferences.video_provider_name,
                    project.provider_preferences.voice_provider_name,
                )
            )
        return self.settings.default_animation_provider.startswith("replicate")

    def _provider_trace(self, project: ContentProject | None) -> list[str]:
        if not project:
            return [
                self.settings.default_image_provider,
                self.settings.default_animation_provider,
                self.settings.default_tts_provider,
                self.settings.default_subtitle_provider,
                self.settings.default_music_provider,
            ]
        return [
            project.provider_preferences.image_provider_name,
            project.provider_preferences.video_provider_name,
            project.provider_preferences.voice_provider_name,
            self.settings.default_subtitle_provider,
            self.settings.default_music_provider,
        ]

    def _render_dir(self, episode: Episode) -> Path:
        return self.output_dir / "renders" / episode.episode_id

    def _choose_render_strategy(self, episode: Episode) -> str:
        total_duration = sum(shot.estimated_duration_seconds for shot in episode.shot_plan)
        if episode.narrator_mode.value == "narrator_led" and len(episode.shot_plan) <= 3:
            return "whole_scene"
        if len(episode.dialogue) <= 1 and total_duration <= 10:
            return "whole_scene"
        return "per_shot"

    def _estimate_render_cost(self, episode: Episode, project: ContentProject | None, *, render_strategy: str) -> float:
        image_count = 1 if render_strategy == "whole_scene" else max(len(episode.shot_plan), 1)
        video_seconds = min(
            max(int(sum(shot.estimated_duration_seconds for shot in episode.shot_plan)), 1),
            5 if render_strategy == "whole_scene" else 20,
        )
        transcript = build_transcript(
            [line.model_dump(mode="json") for line in episode.dialogue]
            + [
                {
                    "speaker_name": "Narrator",
                    "text": line,
                }
                for line in episode.optional_narrator_track
            ],
            include_speaker_labels=False,
        )
        voice_chars = len(transcript)
        image_cost = image_count * self.settings.replicate_image_cost_usd
        video_cost = video_seconds * self.settings.replicate_video_cost_per_second_usd
        voice_cost = (voice_chars / 1000.0) * self.settings.replicate_voice_cost_per_1k_chars_usd
        if project and project.provider_preferences.monthly_budget_usd <= 0:
            return 0.0
        return round(image_cost + video_cost + voice_cost, 4)

    def _current_month_spend(self, project_id: str) -> float:
        now = datetime.now(timezone.utc)
        total = 0.0
        for job in self.repository.list():
            if job.project_id != project_id:
                continue
            if job.updated_at.year != now.year or job.updated_at.month != now.month:
                continue
            total += float(job.actual_cost_usd or job.estimated_cost_usd or 0.0)
        return round(total, 4)

    def _provider_state_from_status(self, status: str) -> ProviderTaskState:
        mapping = {
            "starting": ProviderTaskState.RUNNING,
            "queued": ProviderTaskState.QUEUED,
            "processing": ProviderTaskState.RUNNING,
            "running": ProviderTaskState.RUNNING,
            "succeeded": ProviderTaskState.SUCCEEDED,
            "failed": ProviderTaskState.FAILED,
            "canceled": ProviderTaskState.FAILED,
        }
        return mapping.get(status, ProviderTaskState.QUEUED)

    def _build_still_specs(
        self,
        episode: Episode,
        project: ContentProject,
        *,
        render_strategy: str,
    ) -> list[dict[str, Any]]:
        whole_scene_refs = self._resolve_identity_reference_paths(
            project,
            character_keys=episode.character_ids[:3],
            environment_keys=["primary_set"],
        )
        if render_strategy == "whole_scene":
            return [
                {
                    "label": "hero_scene",
                    "prompt": self._whole_scene_prompt(episode, project),
                    "reference_images": whole_scene_refs,
                    "reference_tags": [f"ref{i + 1}" for i, _ in enumerate(whole_scene_refs)],
                }
            ]

        return [
            {
                "label": shot.shot_id,
                "prompt": self._shot_prompt(episode, project, shot),
                "reference_images": self._resolve_identity_reference_paths(
                    project,
                    character_keys=episode.character_ids[:3],
                    environment_keys=[self._environment_key_for_shot(shot.setting)],
                ),
                "reference_tags": [
                    f"ref{i + 1}"
                    for i, _ in enumerate(
                        self._resolve_identity_reference_paths(
                            project,
                            character_keys=episode.character_ids[:3],
                            environment_keys=[self._environment_key_for_shot(shot.setting)],
                        )
                    )
                ],
            }
            for shot in episode.shot_plan
        ]

    def _build_video_specs(
        self,
        episode: Episode,
        project: ContentProject,
        *,
        render_strategy: str,
        still_by_label: dict[str, dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if render_strategy == "whole_scene":
            still = still_by_label.get("hero_scene", {})
            return [
                {
                    "label": "hero_scene_clip",
                    "prompt": self._whole_scene_video_prompt(episode, project),
                    "image": still.get("path"),
                    "duration_seconds": 5,
                }
            ]
        specs: list[dict[str, Any]] = []
        for shot in episode.shot_plan:
            still = still_by_label.get(shot.shot_id, {})
            specs.append(
                {
                    "label": shot.shot_id,
                    "prompt": self._shot_video_prompt(episode, project, shot),
                    "image": still.get("path"),
                    "duration_seconds": max(int(shot.estimated_duration_seconds), 2),
                }
            )
        return specs

    def _whole_scene_prompt(self, episode: Episode, project: ContentProject) -> str:
        character_labels = ", ".join(character_id.replace("_", " ") for character_id in episode.character_ids[:3])
        art_direction = self._visual_direction_for_style(episode.visual_style.value)
        character_notes = self._character_prompt_notes(project, episode.character_ids[:3])
        environment_notes = self._environment_prompt_notes(project, ["shared_house", "confessional_corner", "poolside", "primary_set"])
        return (
            f"Vertical short-form cinematic scene for {project.name}. "
            f"Hook: {episode.hook}. Premise: {episode.premise}. "
            f"Characters: {character_labels}. "
            f"Visual style: {episode.visual_style.value}. "
            f"Art direction: {art_direction}. "
            f"Character look cues: {character_notes}. "
            f"Environment cues: {environment_notes}. "
            "Keep the composition mobile-legible, emotionally clear, premium-looking, and consistent with recurring project references. "
            "Reality-show ensemble energy, expressive faces, clean silhouette separation, no logos, no UI text, no watermarks."
        )

    def _shot_prompt(self, episode: Episode, project: ContentProject, shot: Any) -> str:
        art_direction = self._visual_direction_for_style(episode.visual_style.value)
        character_notes = self._character_prompt_notes(project, episode.character_ids[:3])
        return (
            f"Vertical short-form shot for {project.name}. "
            f"Setting: {shot.setting}. Camera: {shot.camera}. "
            f"Beat: {shot.subtitle_text or shot.setting}. "
            f"Animation notes: {'; '.join(shot.animation_notes)}. "
            f"Visual style: {episode.visual_style.value}. "
            f"Art direction: {art_direction}. "
            f"Character look cues: {character_notes}. "
            "Keep character identity and environment anchors consistent with the locked project references. "
            "Premium vertical social-video frame, expressive acting, readable faces, no logos, no UI text, no watermarks."
        )

    def _whole_scene_video_prompt(self, episode: Episode, project: ContentProject) -> str:
        display_names = self._display_character_names(episode)
        names = ", ".join(display_names[:3]) if display_names else project.name
        primary_setting = episode.shot_plan[0].setting if episode.shot_plan else "stylized set"
        return (
            f"Vertical 9:16 glossy stylized 3D social-drama video. "
            f"{names} in {primary_setting}. "
            f"Beat: {episode.hook}. "
            f"Reality-show tension, expressive faces, subtle body motion, premium lighting, clean silhouettes, no text, no logos, no watermarks."
        )

    def _shot_video_prompt(self, episode: Episode, project: ContentProject, shot: Any) -> str:
        display_names = self._display_character_names(episode)
        names = ", ".join(display_names[:3]) if display_names else project.name
        return (
            f"Vertical 9:16 glossy stylized 3D shot. "
            f"{names}. "
            f"Setting: {shot.setting}. Camera: {shot.camera}. "
            f"Beat: {shot.subtitle_text or episode.hook}. "
            "Expressive acting, slight motion, premium social-video polish, no text, no logos, no watermarks."
        )

    def _display_character_names(self, episode: Episode) -> list[str]:
        display_names = {
            str(key): str(value)
            for key, value in (episode.metadata.get("character_display_names", {}) or {}).items()
        }
        return [display_names.get(character_id, character_id.replace("_", " ")) for character_id in episode.character_ids[:3]]

    def _shot_timeline_for_job(self, job: RenderJob) -> list[ShotUnit]:
        return [ShotUnit.model_validate(entry) for entry in job.asset_manifest.get("shot_timeline", [])]

    def _timed_units_for_job(self, job: RenderJob) -> list[TimedShotUnit]:
        return [TimedShotUnit.model_validate(entry) for entry in job.asset_manifest.get("timed_units", [])]

    def _still_candidates_by_unit(self, job: RenderJob) -> dict[str, list[dict[str, Any]]]:
        payload = job.asset_manifest.get("still_candidates", {}) or {}
        return {
            str(unit_id): [dict(candidate) for candidate in candidates if isinstance(candidate, dict)]
            for unit_id, candidates in payload.items()
            if isinstance(candidates, list)
        }

    def _estimate_preview_cost_for_timeline(self, timeline: list[ShotUnit], candidate_count: int) -> float:
        image_cost = len(timeline) * candidate_count * self.settings.replicate_image_cost_usd
        return round(image_cost, 4)

    def _estimate_final_cost_for_timeline(self, timeline: list[ShotUnit]) -> float:
        video_seconds = sum(
            unit.estimated_duration_seconds
            for unit in timeline
            if unit.allow_motion_generation and unit.unit_type == ShotUnitType.SPEAKER_LINE
        )
        return round(video_seconds * self.settings.replicate_video_cost_per_second_usd, 4)

    def _build_still_candidate_spec(
        self,
        unit: ShotUnit,
        episode: Episode,
        project: ContentProject,
        *,
        candidate_index: int,
    ) -> dict[str, Any]:
        refs = self._reference_paths_for_unit(project, unit)
        return {
            "unit_id": unit.unit_id,
            "candidate_index": candidate_index,
            "label": f"{unit.unit_id}_c{candidate_index}",
            "prompt": self._build_unit_still_prompt(unit, episode, project, candidate_index=candidate_index),
            "reference_images": refs,
            "reference_tags": [f"ref{i + 1}" for i, _ in enumerate(refs)],
            "seed": (unit.order * 1000) + candidate_index,
        }

    def _build_motion_spec(
        self,
        unit: ShotUnit,
        timed_unit: TimedShotUnit,
        episode: Episode,
        project: ContentProject,
        *,
        image_path: str,
        premium: bool,
    ) -> dict[str, Any]:
        duration = max(min(int(round(timed_unit.duration_seconds)), 6), 2)
        return {
            "unit_id": unit.unit_id,
            "label": unit.unit_id,
            "image": image_path,
            "prompt": self._build_unit_video_prompt(unit, episode, project, premium=premium),
            "duration_seconds": duration,
            "premium_requested": premium,
            "model_name": self._motion_model_for_unit(project, unit, premium=premium),
        }

    def _build_prompt_packet_entry(
        self,
        unit: ShotUnit,
        episode: Episode,
        project: ContentProject,
    ) -> dict[str, Any]:
        voice_profile = self._voice_profile_by_key(project, unit.voice_profile_key)
        still_refs = self._reference_paths_for_unit(project, unit)
        timed_duration = round(float(unit.estimated_duration_seconds), 2)
        return {
            "unit_id": unit.unit_id,
            "order": unit.order,
            "shot_role": unit.shot_role,
            "unit_type": unit.unit_type.value,
            "on_screen_characters": unit.on_screen_character_names,
            "active_speaker": unit.active_speaker_name,
            "spoken_line": unit.text,
            "silence_rule": "silent reaction only" if unit.unit_type == ShotUnitType.REACTION else None,
            "voice_profile": voice_profile.model_dump(mode="json") if voice_profile else None,
            "dialogue_strategy": unit.dialogue_strategy,
            "camera_direction": unit.camera_hint,
            "camera_movement": unit.camera_movement,
            "body_language": unit.body_language,
            "lighting_direction": "glossy premium social-drama lighting with stable universe consistency",
            "environment_anchor_refs": still_refs,
            "environment_anchor_key": unit.environment_anchor_key,
            "still_model_name": project.provider_preferences.image_model_name or self.settings.replicate_image_model,
            "video_model_name": self._motion_model_for_unit(project, unit, premium=False),
            "still_prompt": self._build_unit_still_prompt(unit, episode, project, candidate_index=1),
            "video_prompt": self._build_unit_video_prompt(unit, episode, project, premium=False),
            "estimated_preview_cost_usd": round(
                self.settings.replicate_image_cost_usd,
                4,
            ),
            "estimated_final_cost_usd": round(
                timed_duration * self.settings.replicate_video_cost_per_second_usd
                if unit.allow_motion_generation
                else 0.0,
                4,
            ),
        }

    def _motion_model_for_unit(self, project: ContentProject, unit: ShotUnit, *, premium: bool) -> str:
        if not unit.allow_motion_generation:
            return "motion_disabled"
        return self._premium_video_model_name(project) if premium else "bytedance/seedance-1.5-pro"

    def _reference_paths_for_unit(self, project: ContentProject, unit: ShotUnit) -> list[str]:
        character_keys = [item.key for item in project.visual_identity_pack.character_references]
        environment_keys = [item.key for item in project.visual_identity_pack.environment_references]
        active_character_keys = [ref for ref in unit.active_refs if ref in character_keys]
        active_environment_keys = [ref for ref in unit.active_refs if ref in environment_keys]
        return self._resolve_identity_reference_paths(
            project,
            character_keys=active_character_keys,
            environment_keys=active_environment_keys or ["primary_set"],
        )

    def _voice_profile_by_key(self, project: ContentProject, voice_key: str | None) -> VoiceCastingProfile | None:
        if not voice_key:
            return None
        for profile in project.canon_pack.voice_casting:
            if profile.key == voice_key:
                return profile
        return None

    def _voice_casting_map(self, project: ContentProject | None) -> dict[str, dict[str, Any]]:
        if not project:
            return {}
        return {
            profile.character_id: profile.model_dump(mode="json")
            for profile in project.canon_pack.voice_casting
        }

    def _voice_script_line_metadata(self, project: ContentProject, unit: ShotUnit) -> dict[str, Any]:
        profile = self._voice_profile_by_key(project, unit.voice_profile_key)
        if not profile:
            return {}
        return {
            "voice_profile_key": profile.key,
            "preview_voice_name": profile.preview_voice_name,
            "replicate_voice_name": profile.replicate_voice_name,
            "voice_name": profile.replicate_voice_name,
        }

    def _build_unit_still_prompt(
        self,
        unit: ShotUnit,
        episode: Episode,
        project: ContentProject,
        *,
        candidate_index: int,
    ) -> str:
        art_direction = self._visual_direction_for_style(episode.visual_style.value)
        canon_notes = self._character_prompt_notes(project, unit.on_screen_character_ids or [ref for ref in unit.active_refs if ref.startswith("char_")])
        environment_notes = self._environment_prompt_notes(project, [self._environment_key_for_shot(unit.setting)])
        visual_rules = self._viral_prompt_rules(project, episode)
        cast_voice = self._voice_profile_by_key(project, unit.voice_profile_key)
        voice_note = (
            f"Voice casting anchor: {cast_voice.character_name} should read as {cast_voice.presentation}, {cast_voice.speaking_style}."
            if cast_voice
            else "Voice casting anchor: keep performance consistent with canon."
        )
        continuity_note = self._conversation_continuity_note(unit)
        frame_guardrails = self._full_frame_guardrails()
        if unit.unit_type == ShotUnitType.SPEAKER_LINE:
            return (
                "Viral short-form AI microdrama keyframe.\n"
                f"Scene: {project.name} social-drama confrontation in {unit.setting}.\n"
                f"Characters on screen: {', '.join(unit.on_screen_character_names) or unit.speaker_name}. Canon: {canon_notes}.\n"
                f"Active speaker: {unit.active_speaker_name}. Spoken line: '{unit.text}'. Delivery: {unit.delivery_note}.\n"
                f"Scene continuity: {continuity_note}\n"
                f"Dialogue strategy: {unit.dialogue_strategy}. Body language: {unit.body_language}.\n"
                f"Camera: {unit.target_shot_type}, {unit.camera_hint}, movement {unit.camera_movement}, subtitle-safe framing.\n"
                f"Environment: {environment_notes}.\n"
                f"Lighting: cinematic social-series lighting, premium glow, mobile-legible face.\n"
                f"Style: {art_direction}. {visual_rules}\n"
                f"{voice_note}\n"
                f"Variation rule: candidate {candidate_index} should only change framing nuance, eye line, or expression while preserving identity.\n"
                f"Strict rules: this must read as one coherent conversation shot from an ongoing scene, not a random portrait; one visible active speaker, supporting character only if context requires it, {frame_guardrails}, no text, no logos, no watermark."
            )
        if unit.unit_type == ShotUnitType.REACTION:
            return (
                "Viral short-form AI microdrama reaction keyframe.\n"
                f"Scene: status-shift reaction in {unit.setting}.\n"
                f"Characters on screen: {', '.join(unit.on_screen_character_names) or unit.speaker_name}. Canon: {canon_notes}.\n"
                f"Action: silent reaction to '{unit.metadata.get('trigger_line')}'. No speech.\n"
                f"Scene continuity: {continuity_note}\n"
                f"Dialogue strategy: {unit.dialogue_strategy}. Body language: {unit.body_language}.\n"
                f"Camera: {unit.target_shot_type}, {unit.camera_hint}, movement {unit.camera_movement}.\n"
                f"Environment: {environment_notes}.\n"
                f"Lighting: dramatic but clean emotional lighting, premium glossy finish.\n"
                f"Style: {art_direction}. {visual_rules}\n"
                f"Variation rule: candidate {candidate_index} may change angle or facial reaction only.\n"
                f"Strict rules: no speaking mouth, no random filler portrait energy, no extra characters stealing focus, {frame_guardrails}, no text, no logos, no watermark."
            )
        return (
            "Viral short-form AI microdrama bridge keyframe.\n"
            f"Scene: emotional pivot for {project.name} in {unit.setting}.\n"
            f"Action: narrator bridge beat '{unit.text}'.\n"
            f"Camera: {unit.target_shot_type}, {unit.camera_hint}, movement {unit.camera_movement}.\n"
            f"Environment: {environment_notes}.\n"
            f"Lighting: cinematic ensemble lighting with clean silhouettes.\n"
            f"Style: {art_direction}. {visual_rules}\n"
            f"Variation rule: candidate {candidate_index} may shift composition while preserving canon anchors.\n"
            "Strict rules: no text, no logos, no watermark."
        )

    def _build_unit_video_prompt(
        self,
        unit: ShotUnit,
        episode: Episode,
        project: ContentProject,
        *,
        premium: bool,
    ) -> str:
        quality = "premium motion pass" if premium else "cheap reliable motion pass"
        canon_notes = self._character_prompt_notes(project, unit.on_screen_character_ids or [ref for ref in unit.active_refs if ref.startswith("char_")])
        environment_notes = self._environment_prompt_notes(project, [self._environment_key_for_shot(unit.setting)])
        visual_rules = self._viral_prompt_rules(project, episode)
        voice_profile = self._voice_profile_by_key(project, unit.voice_profile_key)
        voice_note = (
            f"Voice and lip-sync requirement: native synced English audio for {voice_profile.character_name}, presentation {voice_profile.presentation}, style {voice_profile.speaking_style}."
            if voice_profile and unit.unit_type == ShotUnitType.SPEAKER_LINE
            else "Voice and lip-sync requirement: keep this shot silent unless explicit narrator audio is requested."
        )
        continuity_note = self._conversation_continuity_note(unit)
        frame_guardrails = self._full_frame_guardrails()
        image_anchor_note = self._video_reference_anchor_note()
        if unit.unit_type == ShotUnitType.SPEAKER_LINE:
            return (
                "Generate a vertical 9:16 social-series shot.\n"
                f"Scene: {project.name} argument beat in {unit.setting}.\n"
                f"Characters on screen: {', '.join(unit.on_screen_character_names) or unit.speaker_name}. Canon: {canon_notes}.\n"
                f"Active speaker: {unit.active_speaker_name}. Exact spoken line in English: '{unit.text}'. Delivery: {unit.delivery_note}.\n"
                f"Scene continuity: {continuity_note}\n"
                f"Dialogue strategy: {unit.dialogue_strategy}. Body language: {unit.body_language}.\n"
                f"Environment: {environment_notes}.\n"
                f"Camera: {unit.target_shot_type}, {unit.camera_hint}, movement {unit.camera_movement}, tight mobile framing.\n"
                "Lighting: glossy premium social-video lighting, cinematic but clean.\n"
                f"Style: {self._visual_direction_for_style(episode.visual_style.value)}. {visual_rules}\n"
                f"Reference image rule: {image_anchor_note}\n"
                f"{voice_note}\n"
                f"Duration: 4-6 seconds. Motion quality: {quality}.\n"
                f"Strict rules: this must feel like one beat from an actual ongoing conversation, not an isolated portrait; one visible active speaker, supporting listener only if composition benefits from it, native synced speech, restrained but meaningful body motion, {frame_guardrails}, no text, no logo, no watermark."
            )
        if unit.unit_type == ShotUnitType.REACTION:
            return (
                "Generate a vertical 9:16 silent reaction shot.\n"
                f"Scene: reaction beat in {unit.setting}.\n"
                f"Characters on screen: {', '.join(unit.on_screen_character_names) or unit.speaker_name}. Canon: {canon_notes}.\n"
                f"Action: absorb the previous insult or status shift with subtle eye and posture movement only.\n"
                f"Scene continuity: {continuity_note}\n"
                f"Environment: {environment_notes}.\n"
                f"Camera: {unit.target_shot_type}, {unit.camera_hint}, movement {unit.camera_movement}.\n"
                "Lighting: dramatic but soft emotional lighting.\n"
                f"Style: {self._visual_direction_for_style(episode.visual_style.value)}. {visual_rules}\n"
                f"Reference image rule: {image_anchor_note}\n"
                f"Duration: 2-3 seconds. Motion quality: {quality}.\n"
                f"Strict rules: no visible talking, no exaggerated motion, no random filler energy, {frame_guardrails}, no text, no logo, no watermark."
            )
        return (
            "Generate a vertical 9:16 emotional bridge shot.\n"
            f"Scene: ensemble tension in {unit.setting}.\n"
            f"Action: narrator bridge beat '{unit.text}' with subtle camera motion and emotionally readable staging.\n"
            f"Environment: {environment_notes}.\n"
            f"Camera: {unit.target_shot_type}, {unit.camera_hint}, movement {unit.camera_movement}.\n"
            "Lighting: cinematic bridge lighting, social-drama mood.\n"
            f"Style: {self._visual_direction_for_style(episode.visual_style.value)}. {visual_rules}\n"
            f"Duration: 2-4 seconds. Motion quality: {quality}.\n"
            "Strict rules: no text, no logo, no watermark. Keep the scene in the same universe as the surrounding dialogue shots."
        )

    def _viral_prompt_rules(self, project: ContentProject, episode: Episode) -> str:
        base = (
            "Large expressive animated eyes, polished stylized 3D characters, glossy non-photoreal materials, "
            "clean silhouettes, attractive social-first composition, emotionally legible faces, consistent recurring cast identity."
        )
        if episode.content_mode.value == "fictional_series":
            return (
                f"{base} Treat this like a trending serialized reality-show clip for {project.name}: "
                "hook-first staging, premium lighting, simple readable drama, and viral short-form energy."
            )
        return base

    def _conversation_continuity_note(self, unit: ShotUnit) -> str:
        previous_line = str(unit.metadata.get("previous_line") or "").strip()
        next_line = str(unit.metadata.get("next_line") or "").strip()
        notes: list[str] = [
            "same exact room, wardrobe, lighting setup, and camera axis as the adjacent conversation beats",
        ]
        if previous_line:
            notes.append(f"this beat happens immediately after '{previous_line}'")
        if next_line:
            notes.append(f"the next response pressure is '{next_line}'")
        return "; ".join(notes) + "."

    def _full_frame_guardrails(self) -> str:
        return (
            "full-frame edge-to-edge vertical composition only, no split-screen, no collage, no triptych, "
            "no duplicated subject, no inset portrait, no embedded square video, no blurred top or bottom banner, "
            "no letterboxing, no reaction montage layout"
        )

    def _video_reference_anchor_note(self) -> str:
        return (
            "use the attached reference image as the exact full-frame opening composition and identity anchor; "
            "animate from it directly instead of placing it inside a smaller portrait or blurred background"
        )

    def _premium_video_model_name(self, project: ContentProject) -> str:
        metadata = project.provider_preferences.metadata or {}
        configured = metadata.get("premium_video_model_name")
        if isinstance(configured, str) and configured.strip():
            return configured.strip()
        return project.provider_preferences.video_model_name or self.settings.replicate_video_model

    def _visual_direction_for_style(self, visual_style: str) -> str:
        directions = {
            "glossy_stylized": "premium stylized 3D, glossy materials, cinematic key light, collectible-character finish, expressive eyes, elegant depth of field",
            "toy_plastic": "toy-grade stylized 3D, smooth bevels, clean plastic materials, charming exaggerated proportions, bright readable color blocking",
            "cinematic_semi_real": "cinematic CG realism, polished skin and fabric shading, believable lighting, dramatic composition, emotionally legible facial performance",
            "surreal_meme": "surreal stylized CG, punchy shapes, absurd but clean character design, strong contrast, instantly readable mobile composition",
        }
        return directions.get(
            visual_style,
            "premium stylized 3D, strong silhouette, cinematic lighting, expressive face, mobile-first composition",
        )

    def _character_prompt_notes(self, project: ContentProject, character_ids: list[str]) -> str:
        canon_map = {character.character_id: character for character in project.canon_pack.characters}
        canon_fragments: list[str] = []
        for character_id in character_ids:
            canon_character = canon_map.get(character_id)
            if not canon_character:
                continue
            parts = canon_character.silhouette_notes[:1] + canon_character.styling_notes[:2]
            canon_fragments.append(f"{canon_character.character_name}: {'; '.join(parts)}")
        if canon_fragments:
            return " | ".join(canon_fragments)
        show_bible = project.show_bible
        if not show_bible:
            return "consistent recurring cast styling"
        fragments: list[str] = []
        character_map = {character.character_id: character for character in show_bible.cast}
        for character_id in character_ids:
            character = character_map.get(character_id)
            if not character:
                continue
            design_rules = ", ".join(character.visual_design_rules[:2]) if character.visual_design_rules else "distinct original character design"
            fragments.append(f"{character.name}: {character.archetype}; {design_rules}")
        return " | ".join(fragments) if fragments else "consistent recurring cast styling"

    def _environment_prompt_notes(self, project: ContentProject, environment_keys: list[str]) -> str:
        canon_environment_map = {item.key: item for item in project.canon_pack.environments}
        canon_fragments: list[str] = []
        for key in environment_keys:
            environment = canon_environment_map.get(key)
            if environment:
                canon_fragments.append(f"{environment.label}: {'; '.join(environment.anchor_notes[:2])}")
        if canon_fragments:
            return " | ".join(canon_fragments)
        environment_map = {item.key: item for item in project.visual_identity_pack.environment_references}
        fragments: list[str] = []
        for key in environment_keys:
            identity = environment_map.get(key)
            if not identity:
                continue
            if identity.prompt_notes:
                fragments.append(f"{identity.label}: {'; '.join(identity.prompt_notes[:2])}")
            else:
                fragments.append(identity.label)
        if fragments:
            return " | ".join(fragments)
        show_bible = project.show_bible
        if show_bible and show_bible.recurring_settings:
            return ", ".join(show_bible.recurring_settings[:3])
        return "consistent recurring social-drama environment anchors"

    def _resolve_identity_reference_paths(
        self,
        project: ContentProject,
        *,
        character_keys: list[str],
        environment_keys: list[str],
    ) -> list[str]:
        refs: list[str] = []
        refs.extend(project.visual_identity_pack.style_reference_paths)
        character_map = {item.key: item for item in project.visual_identity_pack.character_references}
        environment_map = {item.key: item for item in project.visual_identity_pack.environment_references}
        for key in character_keys:
            identity = character_map.get(key)
            if identity:
                refs.extend(identity.reference_paths)
                if identity.locked_asset_path:
                    refs.append(identity.locked_asset_path)
        for key in environment_keys:
            identity = environment_map.get(key)
            if identity:
                refs.extend(identity.reference_paths)
                if identity.locked_asset_path:
                    refs.append(identity.locked_asset_path)
        unique_refs: list[str] = []
        seen: set[str] = set()
        for ref in refs:
            if not ref or ref in seen:
                continue
            seen.add(ref)
            unique_refs.append(ref)
            if len(unique_refs) >= 3:
                break
        return unique_refs

    def _environment_key_for_shot(self, setting: str) -> str:
        return setting.lower().replace(" ", "_")[:48] or "primary_set"

    def _build_final_voice_assets(
        self,
        *,
        timed_units: list[TimedShotUnit],
        timeline_map: dict[str, ShotUnit],
        motion_paths: dict[str, str],
        preview_voice_assets: dict[str, dict[str, Any]],
        render_dir: Path,
    ) -> dict[str, dict[str, Any]]:
        final_assets: dict[str, dict[str, Any]] = {}
        for timed_unit in timed_units:
            shot_unit = timeline_map.get(timed_unit.unit_id)
            if not shot_unit:
                continue
            if shot_unit.unit_type == ShotUnitType.SPEAKER_LINE:
                extracted_audio = self._extract_audio_track(
                    video_path=motion_paths.get(timed_unit.unit_id),
                    output_dir=render_dir / "audio" / "native",
                    label=timed_unit.unit_id,
                )
                if extracted_audio:
                    duration = probe_media_duration(extracted_audio) or timed_unit.duration_seconds
                    final_assets[timed_unit.unit_id] = {
                        "path": str(extracted_audio),
                        "duration_seconds": duration,
                        "measured_duration_seconds": duration,
                        "provider": "native_video_audio",
                    }
                    continue
                raise RuntimeError(
                    f"native audio missing for speaking shot {timed_unit.unit_id}; refusing preview-audio fallback"
                )
            preview_asset = preview_voice_assets.get(timed_unit.unit_id)
            if preview_asset:
                final_assets[timed_unit.unit_id] = preview_asset
        return final_assets

    def _build_editorial_plan(
        self,
        *,
        episode: Episode,
        project: ContentProject,
        timed_units: list[TimedShotUnit],
        timeline_map: dict[str, ShotUnit],
        motion_paths: dict[str, str],
        voice_assets_by_unit: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        segment_inputs = collect_editorial_segment_inputs(
            timed_units=timed_units,
            timeline_map=timeline_map,
            motion_paths=motion_paths,
            voice_assets_by_unit=voice_assets_by_unit,
        )
        heuristic_plan = build_heuristic_editorial_plan(segment_inputs)
        planner = OpenAIEditorialPlanner(self.settings)
        try:
            plan = planner.build_plan(
                project=project,
                episode=episode,
                segment_inputs=segment_inputs,
                heuristic_plan=heuristic_plan,
            )
        except Exception as exc:
            plan = {
                **heuristic_plan,
                "notes": [
                    *list(heuristic_plan.get("notes", [])),
                    f"Fell back to heuristic editorial plan after OpenAI error: {exc}",
                ],
            }
        return clamp_editorial_plan(plan=plan, segment_inputs=segment_inputs)

    def _apply_editorial_plan(
        self,
        *,
        timed_units: list[TimedShotUnit],
        editorial_plan: dict[str, Any],
        voice_assets_by_unit: dict[str, dict[str, Any]],
        render_dir: Path,
    ) -> tuple[list[TimedShotUnit], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
        segments = {
            str(segment.get("unit_id")): segment
            for segment in list(editorial_plan.get("segments", []) or [])
            if isinstance(segment, dict) and segment.get("unit_id")
        }
        edited_timed_units = build_edited_timed_units(
            timed_units,
            segment_edits_by_unit=segments,
        )

        edited_voice_assets: dict[str, dict[str, Any]] = {}
        trimmed_audio_dir = render_dir / "audio" / "editorial"
        trimmed_audio_dir.mkdir(parents=True, exist_ok=True)
        for unit in edited_timed_units:
            asset = voice_assets_by_unit.get(unit.unit_id)
            if not asset or not asset.get("path"):
                continue
            segment = segments.get(unit.unit_id, {})
            trim_start = float(segment.get("trim_start_seconds") or 0.0)
            output_duration = float(segment.get("output_duration_seconds") or unit.duration_seconds)
            source_path = str(asset.get("path"))
            trimmed_path = trimmed_audio_dir / f"{unit.unit_id}.m4a"
            try:
                trim_audio_segment(
                    source_path,
                    trimmed_path,
                    trim_start_seconds=trim_start,
                    duration_seconds=output_duration,
                    settings=self.settings,
                )
                edited_voice_assets[unit.unit_id] = {
                    **asset,
                    "path": str(trimmed_path),
                    "duration_seconds": output_duration,
                    "measured_duration_seconds": output_duration,
                }
            except Exception:
                edited_voice_assets[unit.unit_id] = asset

        return edited_timed_units, edited_voice_assets, segments

    def _extract_audio_track(self, *, video_path: str | None, output_dir: Path, label: str) -> Path | None:
        if not video_path:
            return None
        source = Path(video_path)
        if not source.exists():
            return None
        ffmpeg_path = shutil.which(self.settings.ffmpeg_path)
        if not ffmpeg_path:
            return None
        output_dir.mkdir(parents=True, exist_ok=True)
        destination = output_dir / f"{label}.m4a"
        command = [
            ffmpeg_path,
            "-y",
            "-i",
            str(source),
            "-vn",
            "-acodec",
            "aac",
            "-b:a",
            "192k",
            str(destination),
        ]
        completed = subprocess.run(command, capture_output=True, text=True)
        if completed.returncode != 0 or not destination.exists():
            return None
        return destination

    def _fail_job(self, job: RenderJob, message: str) -> None:
        job.status = JobStatus.FAILED
        job.state = RenderState.FAILED
        job.error = message
        job.decision_log.append(message)

    def _resolve_characters(self, episode: Episode) -> list[object]:
        display_names = {
            str(key): str(value)
            for key, value in (episode.metadata.get("character_display_names", {}) or {}).items()
            if key and value
        }
        if episode.character_ids:
            return [
                type(
                    "CharacterAssetStub",
                    (),
                    {"character_id": character_id, "name": display_names.get(character_id, character_id)},
                )()
                for character_id in episode.character_ids
            ]
        return [type("CharacterAssetStub", (), {"character_id": episode.content_mode.value, "name": episode.content_mode.value})()]

    def _build_blender_shot_sequence(self, episode: Episode) -> list[dict[str, object]]:
        dialogue_by_beat = {line.beat_id: line for line in episode.dialogue if line.beat_id}
        sequence: list[dict[str, object]] = []
        for shot in episode.shot_plan:
            dialogue_line = dialogue_by_beat.get(shot.beat_id)
            sequence.append(
                {
                    "shot_id": shot.shot_id,
                    "title": episode.title if shot.order == 1 else shot.subtitle_text or f"Beat {shot.order}",
                    "caption": dialogue_line.text if dialogue_line else shot.subtitle_text or shot.setting,
                    "camera": shot.camera,
                    "setting": shot.setting,
                    "duration_seconds": shot.estimated_duration_seconds,
                    "notes": shot.animation_notes,
                }
            )
        return sequence

    def _build_blender_asset_bundle(
        self,
        project_assets: dict[str, object],
        asset_assembly: EpisodeAssetAssembly | None = None,
    ) -> dict[str, object]:
        if asset_assembly:
            return {
                "bundle_id": asset_assembly.bundle_id,
                "characters": [character.model_dump(mode="json") for character in asset_assembly.characters],
                "scene": asset_assembly.scene.model_dump(mode="json") if asset_assembly.scene else None,
                "motion": asset_assembly.motion.model_dump(mode="json") if asset_assembly.motion else None,
                "shots": [shot.model_dump(mode="json") for shot in asset_assembly.shots],
                "notes": asset_assembly.notes,
                "metadata": asset_assembly.metadata,
            }
        if not project_assets:
            return {}
        return {
            "characters": [asset.model_dump(mode="json") for asset in project_assets.get("character_assets", [])[:4]],
            "scene_templates": [asset.model_dump(mode="json") for asset in project_assets.get("scene_templates", [])[:2]],
            "animation_presets": [asset.model_dump(mode="json") for asset in project_assets.get("animation_presets", [])[:2]],
            "bundles": [asset.model_dump(mode="json") for asset in project_assets.get("asset_bundles", [])[:1]],
        }

    def _mode_note(self, visual_mode: VisualMode) -> str:
        if visual_mode == VisualMode.CHEAP:
            return "Cheap mode: static reusable scene packs, expression swaps, fast camera pushes."
        if visual_mode == VisualMode.BALANCED:
            return "Balanced mode: more expressive motion layers, richer scene variance, improved performance timing."
        return "Premium mode: highest animation effort, richer environments, and expanded motion complexity."
