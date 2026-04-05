from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from app.models.common import JobStatus, PublishState
from app.models.episode import Episode
from app.models.jobs import PublishJob
from app.models.project import ContentProject
from app.models.remix import ClipCandidate, ClipJob, ProjectSource
from app.providers.ai_text_common import deterministic_remix_caption
from app.providers.registry import ProviderRegistry
from app.publishing.tiktok import TIKTOK_PROVIDER_PRIORITY
from app.storage.repositories import (
    ClipJobRepository,
    EpisodeRepository,
    ProjectRepository,
    ProjectSourceRepository,
    PublishJobRepository,
    RenderJobRepository,
)


@dataclass(frozen=True)
class PublishTarget:
    project_id: str
    output_id: str
    output_kind: str
    output_title: str
    output_path: str
    caption: str
    hashtags: list[str]
    episode_id: str | None = None
    render_job_id: str | None = None
    clip_job_id: str | None = None
    source_id: str | None = None


class PublishingService:
    def __init__(
        self,
        repository: PublishJobRepository,
        render_job_repository: RenderJobRepository,
        clip_job_repository: ClipJobRepository,
        project_repository: ProjectRepository,
        episode_repository: EpisodeRepository,
        source_repository: ProjectSourceRepository,
        provider_registry: ProviderRegistry,
    ) -> None:
        self.repository = repository
        self.render_job_repository = render_job_repository
        self.clip_job_repository = clip_job_repository
        self.project_repository = project_repository
        self.episode_repository = episode_repository
        self.source_repository = source_repository
        self.provider_registry = provider_registry

    def publish_episode(
        self,
        episode: Episode,
        *,
        provider_name: str | None = None,
        caption_override: str | None = None,
        scheduled_at: datetime | None = None,
        upload_options: dict[str, object] | None = None,
    ) -> PublishJob:
        render_job = self._latest_successful_render(episode.episode_id)
        if not render_job or not render_job.output_video_path:
            raise ValueError("Episode must be rendered successfully before publishing.")

        text_provider = self.provider_registry.get_script_provider()
        target = PublishTarget(
            project_id=episode.project_id,
            output_id=render_job.render_job_id,
            output_kind="render",
            output_title=episode.title,
            output_path=render_job.output_video_path,
            caption=text_provider.generate_publish_caption(
                episode,
                {"caption_override": caption_override},
            ),
            hashtags=episode.hashtags,
            episode_id=episode.episode_id,
            render_job_id=render_job.render_job_id,
        )
        return self._publish_target(
            target,
            provider_name=provider_name,
            scheduled_at=scheduled_at,
            upload_options=upload_options,
        )

    def publish_output(
        self,
        *,
        project_id: str,
        output_id: str,
        provider_name: str | None = None,
        caption_override: str | None = None,
        scheduled_at: datetime | None = None,
        upload_options: dict[str, object] | None = None,
    ) -> PublishJob:
        target = self._resolve_publish_target(
            project_id=project_id,
            output_id=output_id,
            context={"caption_override": caption_override},
        )
        return self._publish_target(
            target,
            provider_name=provider_name,
            scheduled_at=scheduled_at,
            upload_options=upload_options,
        )

    def _publish_target(
        self,
        target: PublishTarget,
        *,
        provider_name: str | None,
        scheduled_at: datetime | None,
        upload_options: dict[str, object] | None,
    ) -> PublishJob:
        requested_provider = provider_name or self.provider_registry.settings.default_publishing_provider
        provider_chain = [requested_provider]
        provider_chain.extend(
            candidate for candidate in TIKTOK_PROVIDER_PRIORITY if candidate != requested_provider
        )

        latest = self._latest_job_for_target(target)
        if latest and latest.state != PublishState.FAILED:
            latest_provider_status = latest.metadata.get("status") if isinstance(latest.metadata, dict) else None
            should_reuse_same_provider = latest.provider_name == requested_provider and latest_provider_status not in {
                "uploader_login_required",
                "uploader_invalid_options",
            }
            if should_reuse_same_provider:
                latest.audit_log.append("Publish requested again; reusing existing publish job.")
                return self.repository.save(latest)
            latest.audit_log.append(
                f"Publish requested with provider {requested_provider}; creating a new job instead of reusing {latest.provider_name}."
            )
            self.repository.save(latest)

        publish_job = PublishJob(
            project_id=target.project_id,
            episode_id=target.episode_id,
            output_id=target.output_id,
            output_kind=target.output_kind,
            output_title=target.output_title,
            output_path=target.output_path,
            render_job_id=target.render_job_id,
            clip_job_id=target.clip_job_id,
            source_id=target.source_id,
            provider_name=requested_provider,
            caption=target.caption,
            hashtags=target.hashtags,
            scheduled_at=scheduled_at,
            status=JobStatus.PENDING,
            state=PublishState.QUEUED,
            metadata={"upload_options": self._sanitize_upload_options(upload_options)},
            audit_log=[
                f"Publish initiated for {target.output_id}",
                f"Requested provider: {requested_provider}",
                f"Provider chain: {provider_chain}",
            ],
        )
        self.repository.save(publish_job)

        last_error: str | None = None
        for provider_key in provider_chain:
            try:
                provider = self.provider_registry.get_publishing_provider(provider_key)
            except KeyError:
                publish_job.audit_log.append(f"Provider unavailable: {provider_key}")
                continue

            publish_job.provider_name = provider_key
            publish_job.attempts += 1
            publish_job.status = JobStatus.RUNNING
            publish_job.state = PublishState.DRAFTING
            response = provider.initiate_upload(publish_job, target.output_path)
            provider_status = response.get("status", "unknown_publish_failure")
            publish_job.audit_log.append(f"{provider_key} response: {provider_status}")
            publish_job.external_id = response.get("external_id")
            publish_job.metadata = {**publish_job.metadata, **response}
            self._apply_provider_status(publish_job, provider_status)
            if publish_job.state != PublishState.FAILED:
                return self.repository.save(publish_job)
            last_error = provider_status

        publish_job.status = JobStatus.FAILED
        publish_job.state = PublishState.FAILED
        publish_job.error = last_error or "No publishing provider succeeded."
        return self.repository.save(publish_job)

    def _sanitize_upload_options(self, upload_options: dict[str, object] | None) -> dict[str, object]:
        if not upload_options:
            return {}
        cleaned: dict[str, object] = {}
        for key, value in upload_options.items():
            if value is None:
                continue
            if isinstance(value, str):
                trimmed = value.strip()
                if trimmed:
                    cleaned[key] = trimmed
                continue
            cleaned[key] = value
        return cleaned

    def get_job(self, publish_job_id: str) -> PublishJob | None:
        return self.repository.get(publish_job_id)

    def latest_job_for_episode(self, episode_id: str) -> PublishJob | None:
        jobs = [job for job in self.repository.list() if job.episode_id == episode_id]
        if not jobs:
            return None
        return sorted(jobs, key=lambda item: item.updated_at, reverse=True)[0]

    def latest_job_for_output(self, output_id: str) -> PublishJob | None:
        jobs = [job for job in self.repository.list() if job.output_id == output_id]
        if not jobs:
            return None
        return sorted(jobs, key=lambda item: item.updated_at, reverse=True)[0]

    def _latest_job_for_target(self, target: PublishTarget) -> PublishJob | None:
        jobs = [
            job
            for job in self.repository.list()
            if job.output_id == target.output_id
            or (
                target.episode_id is not None
                and job.episode_id == target.episode_id
            )
        ]
        if not jobs:
            return None
        return sorted(jobs, key=lambda item: item.updated_at, reverse=True)[0]

    def refresh_job(self, publish_job_id: str) -> PublishJob:
        publish_job = self.repository.get(publish_job_id)
        if not publish_job:
            raise ValueError("Publish job not found.")

        try:
            provider = self.provider_registry.get_publishing_provider(publish_job.provider_name)
        except KeyError as exc:
            publish_job.audit_log.append(f"Status check unavailable for provider: {publish_job.provider_name}")
            publish_job.status = JobStatus.NEEDS_REVIEW
            publish_job.state = PublishState.REVIEW_REQUIRED
            publish_job.last_checked_at = datetime.now(timezone.utc)
            self.repository.save(publish_job)
            raise ValueError(f"Publishing provider not configured: {publish_job.provider_name}") from exc

        response = provider.check_status(publish_job)
        provider_status = response.get("status", "unknown_publish_failure")
        publish_job.audit_log.append(f"Status check from {publish_job.provider_name}: {provider_status}")
        publish_job.metadata = {**publish_job.metadata, **response}
        publish_job.last_checked_at = datetime.now(timezone.utc)
        self._apply_provider_status(publish_job, provider_status)
        return self.repository.save(publish_job)

    def apply_external_update(
        self,
        publish_job_id: str,
        *,
        provider_status: str,
        external_id: str | None = None,
        scheduled_at: datetime | None = None,
        published_at: datetime | None = None,
        error: str | None = None,
        metadata: dict[str, object] | None = None,
        note: str | None = None,
    ) -> PublishJob:
        publish_job = self.repository.get(publish_job_id)
        if not publish_job:
            raise ValueError("Publish job not found.")

        if external_id:
            publish_job.external_id = external_id
        if metadata:
            publish_job.metadata = {**publish_job.metadata, **metadata}
        if note:
            publish_job.audit_log.append(note)
        if scheduled_at:
            publish_job.scheduled_at = scheduled_at
        if published_at:
            publish_job.published_at = published_at
        if error:
            publish_job.error = error
        publish_job.last_checked_at = datetime.now(timezone.utc)
        publish_job.audit_log.append(f"External status update: {provider_status}")
        self._apply_provider_status(publish_job, provider_status)
        if scheduled_at and publish_job.state == PublishState.SCHEDULED:
            publish_job.scheduled_at = scheduled_at
        if published_at and publish_job.state == PublishState.POSTED:
            publish_job.published_at = published_at
        return self.repository.save(publish_job)

    def _latest_successful_render(self, episode_id: str):
        jobs = [
            job
            for job in self.render_job_repository.list()
            if job.episode_id == episode_id and job.status == JobStatus.SUCCEEDED
        ]
        if not jobs:
            return None
        return sorted(jobs, key=lambda item: item.updated_at, reverse=True)[0]

    def _apply_provider_status(self, publish_job: PublishJob, provider_status: str) -> None:
        if provider_status in {"draft_created", "pending_review", "uploader_login_required", "uploader_invalid_options"}:
            publish_job.status = JobStatus.NEEDS_REVIEW
            publish_job.state = PublishState.REVIEW_REQUIRED
            return
        if provider_status in {"queued", "uploading", "initiated"}:
            publish_job.status = JobStatus.RUNNING
            publish_job.state = PublishState.DRAFTING
            return
        if provider_status == "scheduled":
            publish_job.status = JobStatus.SUCCEEDED
            publish_job.state = PublishState.SCHEDULED
            return
        if provider_status == "posted":
            publish_job.status = JobStatus.SUCCEEDED
            publish_job.state = PublishState.POSTED
            publish_job.published_at = datetime.now(timezone.utc)
            return
        publish_job.status = JobStatus.FAILED
        publish_job.state = PublishState.FAILED
        publish_job.error = provider_status

    def _resolve_publish_target(
        self,
        *,
        project_id: str,
        output_id: str,
        context: dict[str, object] | None = None,
    ) -> PublishTarget:
        context = context or {}
        render_job = self.render_job_repository.get(output_id)
        if render_job and render_job.project_id == project_id and render_job.output_video_path:
            episode = self.episode_repository.get(render_job.episode_id) if render_job.episode_id else None
            if not episode:
                raise ValueError("Rendered output is missing its episode record.")
            text_provider = self.provider_registry.get_script_provider()
            return PublishTarget(
                project_id=project_id,
                output_id=render_job.render_job_id,
                output_kind="render",
                output_title=episode.title,
                output_path=render_job.output_video_path,
                caption=text_provider.generate_publish_caption(episode, context),
                hashtags=episode.hashtags,
                episode_id=episode.episode_id,
                render_job_id=render_job.render_job_id,
            )

        clip_job_id, separator, clip_output_token = output_id.partition(":")
        if separator:
            return self._resolve_remix_publish_target(
                project_id=project_id,
                clip_job_id=clip_job_id,
                clip_output_token=clip_output_token,
                output_id=output_id,
                context=context,
            )

        raise ValueError("Output not found or not publishable yet.")

    def _resolve_remix_publish_target(
        self,
        *,
        project_id: str,
        clip_job_id: str,
        clip_output_token: str,
        output_id: str,
        context: dict[str, object],
    ) -> PublishTarget:
        clip_job = self.clip_job_repository.get(clip_job_id)
        if not clip_job or clip_job.project_id != project_id:
            raise ValueError("Clip export not found.")

        output_meta = self._resolve_clip_output_metadata(clip_job, clip_output_token, output_id)
        if not output_meta:
            raise ValueError("Clip export not found.")
        output_path = str(output_meta.get("path") or "").strip()
        if not output_path:
            raise ValueError("Clip export is missing its output path.")

        source_id = str(output_meta.get("source_id") or clip_job.source_id or "").strip() or None
        source = self.source_repository.get(source_id) if source_id else None
        project = self.project_repository.get(project_id)
        candidate = self._candidate_for_output(clip_job, str(output_meta.get("candidate_id") or ""))
        part_number = output_meta.get("part_number")
        if not isinstance(part_number, int):
            part_number = None
        caption_seed = str(output_meta.get("caption_preview") or output_meta.get("transcript_excerpt") or "").strip()
        analysis_mode = str(
            output_meta.get("analysis_mode")
            or (candidate.metadata.get("analysis_mode") if candidate else "")
            or clip_job.metadata.get("analysis_config", {}).get("analysis_mode")
            or "viral_intelligence"
        ).strip()
        text_provider = self.provider_registry.get_script_provider()
        caption_context = {
            "caption_override": context.get("caption_override"),
            "analysis_mode": analysis_mode,
            "part_number": part_number,
            "caption_seed": caption_seed,
            "use_case": "publish",
        }
        try:
            caption = text_provider.generate_remix_caption(project, source, candidate, caption_context)
        except Exception:
            caption = deterministic_remix_caption(project, source, candidate, caption_context)

        return PublishTarget(
            project_id=project_id,
            output_id=output_id,
            output_kind="remix_export",
            output_title=str(output_meta.get("title") or "Clip export"),
            output_path=output_path,
            caption=caption,
            hashtags=["#shortform", "#clipstudio", "#verticalvideo"],
            clip_job_id=clip_job.clip_job_id,
            source_id=source_id,
        )

    def _resolve_clip_output_metadata(
        self,
        clip_job: ClipJob,
        clip_output_token: str,
        output_id: str,
    ) -> dict[str, object] | None:
        rendered_outputs = clip_job.metadata.get("rendered_outputs") if isinstance(clip_job.metadata, dict) else None
        if isinstance(rendered_outputs, list):
            for index, item in enumerate(rendered_outputs, start=1):
                if not isinstance(item, dict):
                    continue
                item_id = str(item.get("output_id") or "")
                candidate_id = str(item.get("candidate_id") or "")
                if output_id == item_id or clip_output_token == candidate_id or clip_output_token == str(index - 1):
                    normalized = dict(item)
                    analysis_mode = str(
                        normalized.get("analysis_mode")
                        or clip_job.metadata.get("analysis_config", {}).get("analysis_mode")
                        or ""
                    ).strip()
                    if analysis_mode == "consecutive_parts":
                        normalized.setdefault("part_number", index)
                    else:
                        normalized.pop("part_number", None)
                    return normalized

        if clip_output_token.isdigit():
            index = int(clip_output_token)
            if 0 <= index < len(clip_job.output_video_paths):
                candidate = self._candidate_for_index(clip_job, index)
                analysis_mode = str(
                    (candidate.metadata.get("analysis_mode") if candidate else "")
                    or clip_job.metadata.get("analysis_config", {}).get("analysis_mode")
                    or ""
                ).strip()
                return {
                    "output_id": output_id,
                    "candidate_id": candidate.candidate_id if candidate else None,
                    "title": candidate.title if candidate else f"Clip export {index + 1}",
                    "path": clip_job.output_video_paths[index],
                    "source_id": clip_job.source_id,
                    "part_number": index + 1 if analysis_mode == "consecutive_parts" else None,
                    "analysis_mode": analysis_mode,
                }
        return None

    def _candidate_for_output(self, clip_job: ClipJob, candidate_id: str) -> ClipCandidate | None:
        if not candidate_id:
            return None
        for candidate in clip_job.candidates:
            if candidate.candidate_id == candidate_id:
                return candidate
        return None

    def _candidate_for_index(self, clip_job: ClipJob, index: int) -> ClipCandidate | None:
        approved_candidates = [
            candidate
            for candidate in clip_job.candidates
            if candidate.candidate_id in clip_job.approved_candidate_ids
        ]
        if 0 <= index < len(approved_candidates):
            return approved_candidates[index]
        return None
