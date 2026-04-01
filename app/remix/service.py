from __future__ import annotations

import html
import json
import mimetypes
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.config.settings import Settings
from app.models.common import JobStatus
from app.models.project import ContentProject
from app.models.remix import (
    ClipCandidate,
    ClipJob,
    ClipJobState,
    ProjectAsset,
    ProjectAssetKind,
    ProjectSource,
    ProjectSourceKind,
)
from app.providers.base import ScriptGenerationProvider
from app.providers.local_media import probe_media_duration
from app.storage.repositories import ClipJobRepository, ProjectAssetRepository, ProjectRepository, ProjectSourceRepository

try:
    from yt_dlp import YoutubeDL

    HAS_YT_DLP = True
except ImportError:  # pragma: no cover
    HAS_YT_DLP = False


class ClipRemixService:
    def __init__(
        self,
        settings: Settings,
        project_repository: ProjectRepository,
        asset_repository: ProjectAssetRepository,
        source_repository: ProjectSourceRepository,
        clip_job_repository: ClipJobRepository,
        script_provider: ScriptGenerationProvider,
    ) -> None:
        self.settings = settings
        self.project_repository = project_repository
        self.asset_repository = asset_repository
        self.source_repository = source_repository
        self.clip_job_repository = clip_job_repository
        self.script_provider = script_provider

    def store_project_upload(
        self,
        *,
        project_id: str,
        filename: str,
        content: bytes,
        media_type: str | None = None,
        label: str | None = None,
    ) -> ProjectAsset:
        kind = self._asset_kind_for_filename(filename, media_type)
        upload_dir = self.settings.data_dir / "uploads" / project_id
        upload_dir.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).name).strip("._") or "upload.bin"
        destination = upload_dir / f"{project_id}_{safe_name}"
        destination.write_bytes(content)
        asset = ProjectAsset(
            project_id=project_id,
            kind=kind,
            label=label or Path(filename).stem.replace("_", " ").title(),
            path=str(destination),
            original_filename=filename,
            media_type=media_type or mimetypes.guess_type(filename)[0],
        )
        return self.asset_repository.save(asset)

    def list_project_assets(self, project_id: str) -> list[ProjectAsset]:
        return [asset for asset in self.asset_repository.list() if asset.project_id == project_id]

    def create_source(
        self,
        *,
        project_id: str,
        title: str,
        rights_confirmed: bool,
        asset_id: str | None = None,
        youtube_url: str | None = None,
    ) -> ProjectSource:
        if not rights_confirmed:
            raise ValueError("rights_confirmed must be true before ingesting a source clip.")
        if not asset_id and not youtube_url:
            raise ValueError("Either asset_id or youtube_url is required.")
        if asset_id and youtube_url:
            raise ValueError("Provide either asset_id or youtube_url, not both.")

        if asset_id:
            asset = self.asset_repository.get(asset_id)
            if not asset or asset.project_id != project_id:
                raise ValueError("Uploaded asset not found for project.")
            source = ProjectSource(
                project_id=project_id,
                kind=ProjectSourceKind.UPLOADED_ASSET,
                rights_confirmed=True,
                asset_id=asset_id,
                title=title or asset.label,
                local_media_path=asset.path,
                duration_seconds=probe_media_duration(asset.path),
                metadata={"ingest_mode": "uploaded_asset"},
            )
            return self.source_repository.save(source)

        youtube_url = str(youtube_url or "").strip()
        if not self._is_allowed_youtube_url(youtube_url):
            raise ValueError("Only explicit YouTube URLs are allowed in v1.")
        if not HAS_YT_DLP:
            raise ValueError("yt-dlp is not available for YouTube ingestion.")

        source = ProjectSource(
            project_id=project_id,
            kind=ProjectSourceKind.YOUTUBE_URL,
            rights_confirmed=True,
            source_url=youtube_url,
            title=title or "YouTube Source",
            metadata={"ingest_mode": "youtube_url"},
        )
        source = self.source_repository.save(source)
        downloaded = self._download_youtube_source(source)
        source.local_media_path = downloaded.get("media_path")
        source.transcript_path = downloaded.get("transcript_path")
        source.transcript_text = downloaded.get("transcript_text")
        source.duration_seconds = probe_media_duration(source.local_media_path) if source.local_media_path else None
        source.metadata = {**source.metadata, **downloaded}
        return self.source_repository.save(source)

    def list_project_sources(self, project_id: str) -> list[ProjectSource]:
        return [source for source in self.source_repository.list() if source.project_id == project_id]

    def analyze_source(
        self,
        *,
        project_id: str,
        source_id: str,
        preferred_clip_count: int = 5,
        analysis_mode: str = "viral_intelligence",
        framing_mode: str = "auto",
        subtitle_preset: str = "clean",
        min_clip_seconds: float = 10.0,
        max_clip_seconds: float = 24.0,
    ) -> ClipJob:
        source = self.source_repository.get(source_id)
        if not source or source.project_id != project_id:
            raise ValueError("Source clip not found for project.")
        if not source.local_media_path:
            raise ValueError("Source clip has no local media path.")
        if min_clip_seconds >= max_clip_seconds:
            raise ValueError("min_clip_seconds must be lower than max_clip_seconds.")

        job = ClipJob(
            project_id=project_id,
            source_id=source_id,
            status=JobStatus.RUNNING,
            state=ClipJobState.ANALYZING,
            analysis_notes=["Started transcript-first clip analysis."],
            metadata={
                "analysis_config": {
                    "analysis_mode": analysis_mode,
                    "framing_mode": framing_mode,
                    "subtitle_preset": subtitle_preset,
                    "min_clip_seconds": min_clip_seconds,
                    "max_clip_seconds": max_clip_seconds,
                }
            },
        )
        self.clip_job_repository.save(job)

        cues = self._load_transcript_cues(source.transcript_path, source.transcript_text)
        duration = float(source.duration_seconds or probe_media_duration(source.local_media_path) or 0.0)
        editorial_notes: list[str] = []
        editorial_metadata: dict[str, Any] = {}

        if analysis_mode == "viral_intelligence":
            project = self.project_repository.get(project_id)
            if cues and project:
                candidates, editorial_notes, editorial_metadata = self._build_viral_intelligence_candidates(
                    project=project,
                    source=source,
                    cues=cues,
                    preferred_clip_count=preferred_clip_count,
                    framing_mode=framing_mode,
                    subtitle_preset=subtitle_preset,
                    min_clip_seconds=min_clip_seconds,
                    max_clip_seconds=max_clip_seconds,
                )
            else:
                fallback_mode = "hook_first"
                candidates = self._build_duration_candidates(
                    source,
                    duration,
                    preferred_clip_count,
                    analysis_mode=fallback_mode,
                    framing_mode=framing_mode,
                    subtitle_preset=subtitle_preset,
                    min_clip_seconds=min_clip_seconds,
                    max_clip_seconds=max_clip_seconds,
                )
                for candidate in candidates:
                    candidate.metadata.update(
                        {
                            "analysis_mode": analysis_mode,
                            "selection_strategy": "timing_fallback",
                            "llm_selected": False,
                        }
                    )
                editorial_notes.append(
                    "Viral intelligence needs transcript cues and project context; used timing fallback for this source."
                )
                editorial_metadata = {
                    "ai_ranked": False,
                    "candidate_pool_size": len(candidates),
                    "selection_provider": None,
                }
        elif analysis_mode == "consecutive_parts":
            candidates = self._build_consecutive_part_candidates(
                source=source,
                cues=cues,
                preferred_clip_count=preferred_clip_count,
                framing_mode=framing_mode,
                subtitle_preset=subtitle_preset,
                min_clip_seconds=min_clip_seconds,
                max_clip_seconds=max_clip_seconds,
            )
            editorial_notes.append(
                "Built consecutive vertical-ready parts across the full source so the video can be posted in sequence."
            )
            editorial_metadata = {
                "ai_ranked": False,
                "candidate_pool_size": len(candidates),
                "selection_provider": None,
                "selection_strategy": "consecutive_parts",
            }
        else:
            candidates = (
                self._build_transcript_candidates(
                    source,
                    cues,
                    preferred_clip_count,
                    analysis_mode=analysis_mode,
                    framing_mode=framing_mode,
                    subtitle_preset=subtitle_preset,
                    min_clip_seconds=min_clip_seconds,
                    max_clip_seconds=max_clip_seconds,
                )
                if cues
                else self._build_duration_candidates(
                    source,
                    duration,
                    preferred_clip_count,
                    analysis_mode=analysis_mode,
                    framing_mode=framing_mode,
                    subtitle_preset=subtitle_preset,
                    min_clip_seconds=min_clip_seconds,
                    max_clip_seconds=max_clip_seconds,
                )
            )

        job.candidates = candidates
        job.status = JobStatus.NEEDS_REVIEW
        job.state = ClipJobState.REVIEW_REQUIRED
        job.analysis_notes.extend(
            [
                f"Candidate count: {len(candidates)}",
                f"Analysis mode: {analysis_mode}",
                f"Framing mode: {framing_mode}",
                f"Subtitle preset: {subtitle_preset}",
                "Transcript cues used." if cues else "Transcript unavailable; used timing-only heuristics.",
            ]
        )
        job.analysis_notes.extend(editorial_notes)
        if editorial_metadata:
            job.metadata["editorial_selection"] = editorial_metadata
        return self.clip_job_repository.save(job)

    def get_clip_job(self, clip_job_id: str) -> ClipJob | None:
        return self.clip_job_repository.get(clip_job_id)

    def approve_clip_job(self, clip_job_id: str, *, candidate_ids: list[str]) -> ClipJob:
        job = self.clip_job_repository.get(clip_job_id)
        if not job:
            raise ValueError("Clip job not found.")
        valid_ids = {candidate.candidate_id for candidate in job.candidates}
        approved = [candidate_id for candidate_id in candidate_ids if candidate_id in valid_ids]
        if not approved:
            raise ValueError("At least one valid candidate_id must be approved.")
        job.approved_candidate_ids = approved
        job.analysis_notes.append(
            f"Approved {len(approved)} candidate{'s' if len(approved) != 1 else ''} for render."
        )
        return self.clip_job_repository.save(job)

    def render_clip_job(self, clip_job_id: str) -> ClipJob:
        job = self.clip_job_repository.get(clip_job_id)
        if not job:
            raise ValueError("Clip job not found.")
        source = self.source_repository.get(job.source_id)
        if not source or not source.local_media_path:
            raise ValueError("Clip job source is unavailable.")
        if not job.approved_candidate_ids:
            raise ValueError("Approve at least one candidate before rendering.")

        ffmpeg_path = shutil.which(self.settings.ffmpeg_path) or self.settings.ffmpeg_path
        output_dir = self.settings.output_dir / "clip_exports" / job.project_id / clip_job_id
        output_dir.mkdir(parents=True, exist_ok=True)
        cues = self._load_transcript_cues(source.transcript_path, source.transcript_text)
        rendered_paths: list[str] = []
        approved_candidates = [candidate for candidate in job.candidates if candidate.candidate_id in job.approved_candidate_ids]
        total_exports = len(approved_candidates)

        job.status = JobStatus.RUNNING
        job.state = ClipJobState.RENDERING
        job.error = None
        job.analysis_notes.append(f"Started rendering {total_exports} approved clip export{'s' if total_exports != 1 else ''}.")
        job.metadata["render_progress"] = {
            "total_exports": total_exports,
            "completed_exports": 0,
            "current_candidate_id": None,
            "current_output_path": None,
        }
        self.clip_job_repository.save(job)

        try:
            rendered_outputs: list[dict[str, Any]] = []
            for index, candidate in enumerate(approved_candidates, start=1):
                output_path = output_dir / f"{candidate.candidate_id}.mp4"
                subtitle_path = None
                if cues:
                    subtitle_path = self._write_candidate_srt(candidate, cues, output_dir)
                filter_complex = self._build_vertical_filter_graph(candidate, subtitle_path)
                job.metadata["render_progress"] = {
                    "total_exports": total_exports,
                    "completed_exports": len(rendered_paths),
                    "current_candidate_id": candidate.candidate_id,
                    "current_output_path": str(output_path),
                    "current_index": index,
                }
                job.analysis_notes.append(f"Rendering export {index}/{total_exports}: {candidate.title}")
                self.clip_job_repository.save(job)
                subprocess.run(
                    [
                        ffmpeg_path,
                        "-y",
                        "-i",
                        str(source.local_media_path),
                        "-ss",
                        f"{candidate.start_seconds:.2f}",
                        "-t",
                        f"{max(candidate.end_seconds - candidate.start_seconds, 1.0):.2f}",
                        "-filter_complex",
                        filter_complex,
                        "-map",
                        "[vout]",
                        "-map",
                        "0:a?",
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
                        str(output_path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                rendered_paths.append(str(output_path))
                job.output_video_paths = list(rendered_paths)
                rendered_outputs.append(
                    {
                        "output_id": f"{job.clip_job_id}:{candidate.candidate_id}",
                        "candidate_id": candidate.candidate_id,
                        "title": candidate.title,
                        "path": str(output_path),
                        "source_id": source.source_id,
                        "source_title": source.title,
                        "part_number": index,
                        "start_seconds": candidate.start_seconds,
                        "end_seconds": candidate.end_seconds,
                        "subtitle_strategy": candidate.subtitle_strategy,
                        "vertical_strategy": candidate.vertical_strategy,
                    }
                )
                job.metadata["rendered_outputs"] = list(rendered_outputs)
                job.metadata["render_progress"] = {
                    "total_exports": total_exports,
                    "completed_exports": len(rendered_paths),
                    "current_candidate_id": None,
                    "current_output_path": str(output_path),
                    "current_index": index,
                }
                job.analysis_notes.append(f"Finished export {index}/{total_exports}.")
                self.clip_job_repository.save(job)
        except subprocess.CalledProcessError as exc:
            job.output_video_paths = rendered_paths
            job.status = JobStatus.FAILED
            job.state = ClipJobState.FAILED
            job.error = (exc.stderr or exc.stdout or str(exc)).strip()[:1000]
            job.analysis_notes.append("Clip export render failed.")
            return self.clip_job_repository.save(job)

        job.output_video_paths = rendered_paths
        job.status = JobStatus.SUCCEEDED
        job.state = ClipJobState.SUCCEEDED
        job.metadata["rendered_outputs"] = job.metadata.get("rendered_outputs", [])
        job.metadata["render_progress"] = {
            "total_exports": total_exports,
            "completed_exports": len(rendered_paths),
            "current_candidate_id": None,
            "current_output_path": rendered_paths[-1] if rendered_paths else None,
        }
        job.analysis_notes.append(f"Rendered {len(rendered_paths)} vertical clips.")
        return self.clip_job_repository.save(job)

    def _build_vertical_filter_graph(self, candidate: ClipCandidate, subtitle_path: Path | None) -> str:
        width = self.settings.render_width
        height = self.settings.render_height
        overlay_y = self._vertical_overlay_y(candidate.vertical_strategy, height)
        graph_parts = [
            "[0:v]split=2[bgsrc][fgsrc]",
            f"[bgsrc]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},boxblur=28:10[bg]",
            f"[fgsrc]scale={width}:{height}:force_original_aspect_ratio=decrease[fg]",
            f"[bg][fg]overlay=(W-w)/2:{overlay_y}[base]",
        ]
        if subtitle_path:
            graph_parts.append(f"[base]subtitles={self._ffmpeg_escape(subtitle_path)}[vout]")
        else:
            graph_parts.append("[base]null[vout]")
        return ";".join(graph_parts)

    def _download_youtube_source(self, source: ProjectSource) -> dict[str, Any]:
        if not source.source_url:
            raise ValueError("Missing YouTube URL.")
        destination_dir = self.settings.data_dir / "sources" / "youtube" / source.source_id
        destination_dir.mkdir(parents=True, exist_ok=True)
        output_template = str(destination_dir / "%(id)s.%(ext)s")
        info_path = destination_dir / "info.json"
        options = {
            "outtmpl": output_template,
            "format": "mp4/bestvideo+bestaudio/best",
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["en"],
            "skip_download": False,
            "quiet": True,
            "no_warnings": True,
        }
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(source.source_url, download=True)
            info_path.write_text(json.dumps(info, indent=2), encoding="utf-8")
        media_candidates = sorted(destination_dir.glob("*.mp4"))
        transcript_candidates = sorted(destination_dir.glob("*.en.vtt")) or sorted(destination_dir.glob("*.vtt"))
        transcript_path = transcript_candidates[0] if transcript_candidates else None
        transcript_text = transcript_path.read_text(encoding="utf-8", errors="ignore") if transcript_path else None
        return {
            "media_path": str(media_candidates[0]) if media_candidates else None,
            "transcript_path": str(transcript_path) if transcript_path else None,
            "transcript_text": transcript_text,
            "title": info.get("title"),
            "channel": info.get("channel"),
            "webpage_url": info.get("webpage_url"),
        }

    def _load_transcript_cues(self, transcript_path: str | None, transcript_text: str | None) -> list[dict[str, Any]]:
        if transcript_path:
            raw = Path(transcript_path).read_text(encoding="utf-8", errors="ignore")
        elif transcript_text:
            raw = transcript_text
        else:
            return []
        return self._normalize_cues(self._parse_vtt(raw))

    def _parse_vtt(self, raw: str) -> list[dict[str, Any]]:
        lines = [line.rstrip() for line in raw.splitlines()]
        cues: list[dict[str, Any]] = []
        index = 0
        while index < len(lines):
            line = lines[index].strip()
            if "-->" not in line:
                index += 1
                continue
            start_text, end_text = [item.strip() for item in line.split("-->", 1)]
            index += 1
            text_lines: list[str] = []
            while index < len(lines) and lines[index].strip():
                cleaned = html.unescape(re.sub(r"<[^>]+>", "", lines[index]).strip())
                if cleaned:
                    text_lines.append(cleaned)
                index += 1
            cues.append(
                {
                    "start": self._parse_timestamp(start_text),
                    "end": self._parse_timestamp(end_text.split(" ")[0]),
                    "text": " ".join(text_lines).strip(),
                }
            )
            index += 1
        return [cue for cue in cues if cue["end"] > cue["start"] and cue["text"]]

    def _parse_timestamp(self, value: str) -> float:
        parts = value.replace(",", ".").split(":")
        if len(parts) == 3:
            hours, minutes, seconds = parts
        else:
            hours = "0"
            minutes, seconds = parts
        return (int(hours) * 3600) + (int(minutes) * 60) + float(seconds)

    def _normalize_cues(self, cues: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for cue in cues:
            text = self._clean_cue_text(cue.get("text", ""))
            if not text:
                continue
            start = float(cue["start"])
            end = float(cue["end"])
            if normalized:
                previous = normalized[-1]
                overlapping = start <= previous["end"] + 0.35
                if text == previous["text"]:
                    previous["end"] = max(previous["end"], end)
                    continue
                if overlapping and text.startswith(previous["text"]) and len(text) <= len(previous["text"]) + 90:
                    previous["text"] = text
                    previous["end"] = max(previous["end"], end)
                    continue
                if overlapping and previous["text"].startswith(text):
                    previous["end"] = max(previous["end"], end)
                    continue
                if overlapping and self._normalized_cue_signature(text) == self._normalized_cue_signature(previous["text"]):
                    previous["end"] = max(previous["end"], end)
                    continue
            normalized.append({"start": start, "end": end, "text": text})
        return normalized

    def _clean_cue_text(self, value: str) -> str:
        text = html.unescape(str(value or ""))
        text = re.sub(r"^\s*(?:>>\s*)+", "", text)
        text = re.sub(r"\[(?:music|applause|laughter|cheering|noise)[^\]]*\]", "", text, flags=re.IGNORECASE)
        text = re.sub(r"^\s*[A-Z][A-Z0-9 ]{1,24}:\s+", "", text)
        text = re.sub(r"\s+", " ", text).strip(" -\u2013\u2014")
        if not text or text in {"...", "…"}:
            return ""
        return text

    def _normalized_cue_signature(self, text: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

    def _build_transcript_candidates(
        self,
        source: ProjectSource,
        cues: list[dict[str, Any]],
        preferred_clip_count: int,
        *,
        analysis_mode: str,
        framing_mode: str,
        subtitle_preset: str,
        min_clip_seconds: float,
        max_clip_seconds: float,
    ) -> list[ClipCandidate]:
        candidates: list[ClipCandidate] = []
        windows = self._build_transcript_windows(
            source=source,
            cues=cues,
            analysis_mode=analysis_mode,
            min_clip_seconds=min_clip_seconds,
            max_clip_seconds=max_clip_seconds,
        )
        for index, window in enumerate(windows, start=1):
            transcript_excerpt = window["transcript_excerpt"]
            duration_seconds = window["end_seconds"] - window["start_seconds"]
            score = self._score_excerpt(transcript_excerpt, duration_seconds, analysis_mode)
            candidates.append(
                ClipCandidate(
                    source_id=source.source_id,
                    title=self._candidate_title(transcript_excerpt, index),
                    start_seconds=round(window["start_seconds"], 2),
                    end_seconds=round(window["end_seconds"], 2),
                    score=score,
                    transcript_excerpt=transcript_excerpt,
                    hook_reason=self._hook_reason(transcript_excerpt, analysis_mode),
                    vertical_strategy=self._resolve_vertical_strategy(framing_mode, analysis_mode),
                    subtitle_strategy=self._resolve_subtitle_strategy(subtitle_preset),
                    metadata={
                        "cue_start_index": window["cue_start_index"],
                        "cue_end_index": window["cue_end_index"],
                        "analysis_mode": analysis_mode,
                        "duration_seconds": round(duration_seconds, 2),
                        "signal_tokens": self._signal_tokens(transcript_excerpt),
                    },
                )
            )
        candidates.sort(key=lambda item: item.score, reverse=True)
        return candidates[:preferred_clip_count]

    def _build_viral_intelligence_candidates(
        self,
        *,
        project: ContentProject,
        source: ProjectSource,
        cues: list[dict[str, Any]],
        preferred_clip_count: int,
        framing_mode: str,
        subtitle_preset: str,
        min_clip_seconds: float,
        max_clip_seconds: float,
    ) -> tuple[list[ClipCandidate], list[str], dict[str, Any]]:
        heuristic_modes = ("hook_first", "speaker_turns", "story_beats")
        candidate_pool: dict[tuple[int, int], ClipCandidate] = {}

        for seed_mode in heuristic_modes:
            seeded_candidates = self._build_transcript_candidates(
                source,
                cues,
                max(preferred_clip_count * 2, 6),
                analysis_mode=seed_mode,
                framing_mode=framing_mode,
                subtitle_preset=subtitle_preset,
                min_clip_seconds=min_clip_seconds,
                max_clip_seconds=max_clip_seconds,
            )
            for candidate in seeded_candidates:
                key = (int(round(candidate.start_seconds * 10)), int(round(candidate.end_seconds * 10)))
                existing = candidate_pool.get(key)
                if existing is None or candidate.score > existing.score:
                    merged = candidate.model_copy(deep=True)
                    if existing is not None:
                        merged.metadata["seed_analysis_modes"] = sorted(
                            {
                                *existing.metadata.get("seed_analysis_modes", []),
                                seed_mode,
                            }
                        )
                        merged.metadata["signal_tokens"] = sorted(
                            {
                                *existing.metadata.get("signal_tokens", []),
                                *candidate.metadata.get("signal_tokens", []),
                            }
                        )
                    else:
                        merged.metadata["seed_analysis_modes"] = [seed_mode]
                    candidate_pool[key] = merged
                    continue

                existing.metadata["seed_analysis_modes"] = sorted(
                    {
                        *existing.metadata.get("seed_analysis_modes", []),
                        seed_mode,
                    }
                )
                existing.metadata["signal_tokens"] = sorted(
                    {
                        *existing.metadata.get("signal_tokens", []),
                        *candidate.metadata.get("signal_tokens", []),
                    }
                )
                existing.score = round(max(existing.score, candidate.score) + 0.12, 3)

        ranked_pool = sorted(candidate_pool.values(), key=lambda item: item.score, reverse=True)
        ranked_pool = self._diversify_candidates(ranked_pool, max(preferred_clip_count * 3, 8))
        for candidate in ranked_pool:
            candidate.metadata["analysis_mode"] = "viral_intelligence"
            candidate.metadata["selection_strategy"] = "combined_heuristics"
            candidate.metadata["seed_analysis_modes"] = candidate.metadata.get("seed_analysis_modes", ["hook_first"])

        editorial_notes = [
            "Built a combined candidate pool from hook-first, speaker-turn, and story-beat windows.",
            f"Editorial candidate pool size: {len(ranked_pool)}",
        ]
        editorial_metadata: dict[str, Any] = {
            "ai_ranked": False,
            "candidate_pool_size": len(ranked_pool),
            "selection_provider": getattr(self.script_provider, "name", None),
        }
        if not ranked_pool:
            return [], editorial_notes, editorial_metadata

        try:
            ranked_selection = self.script_provider.select_viral_clip_candidates(
                project,
                {
                    "source_id": source.source_id,
                    "title": source.title,
                    "kind": source.kind.value,
                    "duration_seconds": source.duration_seconds,
                    "source_url": source.source_url,
                    "reaction_style": getattr(project.config, "reaction_style", ""),
                    "transformation_rules": getattr(project.config, "transformation_rules", []),
                },
                [self._serialize_clip_candidate(candidate) for candidate in ranked_pool],
                {
                    "preferred_clip_count": preferred_clip_count,
                    "subtitle_preset": subtitle_preset,
                    "framing_mode": framing_mode,
                    "min_clip_seconds": min_clip_seconds,
                    "max_clip_seconds": max_clip_seconds,
                },
            )
        except Exception as exc:
            ranked_selection = None
            editorial_notes.append(
                f"AI editorial ranking failed; using combined heuristics instead. {str(exc).strip()}"
            )

        if not ranked_selection or not ranked_selection.get("selections"):
            editorial_notes.append("AI editorial ranking unavailable; using combined heuristic ordering.")
            fallback_candidates = self._diversify_candidates(ranked_pool, preferred_clip_count)
            for order, candidate in enumerate(fallback_candidates, start=1):
                candidate.metadata["llm_selected"] = False
                candidate.metadata["editorial_rank"] = order
            return fallback_candidates, editorial_notes, editorial_metadata

        pool_by_id = {candidate.candidate_id: candidate for candidate in ranked_pool}
        selected_candidates: list[ClipCandidate] = []
        used_ids: set[str] = set()
        for order, selection in enumerate(ranked_selection.get("selections", []), start=1):
            candidate_id = str(selection.get("candidate_id") or "").strip()
            base = pool_by_id.get(candidate_id)
            if not base or candidate_id in used_ids:
                continue
            used_ids.add(candidate_id)
            enriched = base.model_copy(deep=True)
            enriched.title = str(selection.get("title") or enriched.title)
            enriched.hook_reason = str(selection.get("hook_reason") or enriched.hook_reason)
            enriched.score = round(float(selection.get("score") or enriched.score), 3)
            subtitle_strategy = str(selection.get("recommended_subtitle_strategy") or "").strip()
            if subtitle_strategy in {"clean_subtitles", "hook_caption", "karaoke_subtitles"}:
                enriched.subtitle_strategy = subtitle_strategy
            enriched.metadata.update(
                {
                    "analysis_mode": "viral_intelligence",
                    "selection_strategy": "llm_ranked",
                    "llm_selected": True,
                    "editorial_rank": order,
                    "editorial_angle": str(selection.get("editorial_angle") or "").strip(),
                    "caption_strategy": str(selection.get("caption_strategy") or "").strip(),
                }
            )
            selected_candidates.append(enriched)
            if len(selected_candidates) >= preferred_clip_count:
                break

        if len(selected_candidates) < preferred_clip_count:
            for candidate in ranked_pool:
                if candidate.candidate_id in used_ids:
                    continue
                fallback = candidate.model_copy(deep=True)
                fallback.metadata.update(
                    {
                        "analysis_mode": "viral_intelligence",
                        "selection_strategy": "heuristic_fill",
                        "llm_selected": False,
                        "editorial_rank": len(selected_candidates) + 1,
                    }
                )
                selected_candidates.append(fallback)
                if len(selected_candidates) >= preferred_clip_count:
                    break

        selected_candidates = self._diversify_candidates(selected_candidates, preferred_clip_count)
        for order, candidate in enumerate(selected_candidates, start=1):
            candidate.metadata["editorial_rank"] = order

        analysis_notes = ranked_selection.get("analysis_notes") or []
        editorial_notes.extend(analysis_notes)
        editorial_notes.append(
            f"AI editorial pass selected {len([candidate for candidate in selected_candidates if candidate.metadata.get('llm_selected')])} clip candidates."
        )
        editorial_metadata = {
            "ai_ranked": True,
            "candidate_pool_size": len(ranked_pool),
            "selection_provider": getattr(self.script_provider, "name", None),
            "analysis_notes": analysis_notes,
        }
        return selected_candidates[:preferred_clip_count], editorial_notes, editorial_metadata

    def _serialize_clip_candidate(self, candidate: ClipCandidate) -> dict[str, Any]:
        transcript_excerpt = (candidate.transcript_excerpt or "").strip()
        if len(transcript_excerpt) > 320:
            transcript_excerpt = f"{transcript_excerpt[:317].rstrip()}..."
        return {
            "candidate_id": candidate.candidate_id,
            "title": candidate.title,
            "start_seconds": candidate.start_seconds,
            "end_seconds": candidate.end_seconds,
            "duration_seconds": round(candidate.end_seconds - candidate.start_seconds, 2),
            "score": candidate.score,
            "hook_reason": candidate.hook_reason,
            "transcript_excerpt": transcript_excerpt,
            "vertical_strategy": candidate.vertical_strategy,
            "subtitle_strategy": candidate.subtitle_strategy,
            "signal_tokens": candidate.metadata.get("signal_tokens", []),
            "seed_analysis_modes": candidate.metadata.get("seed_analysis_modes", []),
        }

    def _build_duration_candidates(
        self,
        source: ProjectSource,
        duration_seconds: float,
        preferred_clip_count: int,
        *,
        analysis_mode: str,
        framing_mode: str,
        subtitle_preset: str,
        min_clip_seconds: float,
        max_clip_seconds: float,
    ) -> list[ClipCandidate]:
        if duration_seconds <= 0:
            duration_seconds = 30.0
        clip_length = max(min_clip_seconds, min(max_clip_seconds, 18.0))
        step = max(duration_seconds / max(preferred_clip_count + 1, 2), 6.0)
        candidates: list[ClipCandidate] = []
        start = 0.0
        for index in range(preferred_clip_count):
            end = min(start + clip_length, duration_seconds)
            candidates.append(
                ClipCandidate(
                    source_id=source.source_id,
                    title=f"Candidate Clip {index + 1}",
                    start_seconds=round(start, 2),
                    end_seconds=round(end, 2),
                    score=round(1.0 + max(0.0, 20.0 - abs(15.0 - (end - start))) / 20.0, 3),
                    transcript_excerpt=None,
                    hook_reason="Timing fallback using short-form retention windows from the selected remix profile.",
                    vertical_strategy=self._resolve_vertical_strategy(framing_mode, analysis_mode),
                    subtitle_strategy=self._resolve_subtitle_strategy(subtitle_preset),
                    metadata={
                        "analysis_mode": analysis_mode,
                        "duration_seconds": round(end - start, 2),
                    },
                )
            )
            start = min(start + step, max(duration_seconds - clip_length, 0.0))
        return candidates

    def _build_consecutive_part_candidates(
        self,
        *,
        source: ProjectSource,
        cues: list[dict[str, Any]],
        preferred_clip_count: int,
        framing_mode: str,
        subtitle_preset: str,
        min_clip_seconds: float,
        max_clip_seconds: float,
    ) -> list[ClipCandidate]:
        duration_seconds = float(source.duration_seconds or (cues[-1]["end"] if cues else 0.0) or 0.0)
        if duration_seconds <= 0:
            return []
        target_duration = max(min_clip_seconds, min(max_clip_seconds, 28.0))
        candidates: list[ClipCandidate] = []
        start_seconds = 0.0
        part_number = 1
        while start_seconds < duration_seconds and len(candidates) < max(preferred_clip_count, 1):
            end_seconds = min(duration_seconds, start_seconds + target_duration)
            if cues:
                end_seconds = self._snap_consecutive_end(cues, start_seconds, end_seconds, min_clip_seconds, max_clip_seconds)
                transcript_excerpt = self._excerpt_for_range(cues, start_seconds, end_seconds)
            else:
                transcript_excerpt = None
            candidates.append(
                ClipCandidate(
                    source_id=source.source_id,
                    title=f"Part {part_number}",
                    start_seconds=round(start_seconds, 2),
                    end_seconds=round(max(end_seconds, start_seconds + min_clip_seconds), 2),
                    score=round(2.0 + max(0.0, 1.0 - abs(target_duration - (end_seconds - start_seconds)) / max(target_duration, 1.0)), 3),
                    transcript_excerpt=transcript_excerpt,
                    hook_reason="Sequential part built to preserve the long-form story in vertical upload-ready sections.",
                    vertical_strategy=self._resolve_vertical_strategy(framing_mode, "consecutive_parts"),
                    subtitle_strategy=self._resolve_subtitle_strategy(subtitle_preset),
                    metadata={
                        "analysis_mode": "consecutive_parts",
                        "part_number": part_number,
                        "duration_seconds": round(end_seconds - start_seconds, 2),
                    },
                )
            )
            part_number += 1
            start_seconds = end_seconds
        return candidates

    def _score_excerpt(self, transcript_excerpt: str, duration_seconds: float, analysis_mode: str) -> float:
        text = transcript_excerpt.lower()
        score = 1.0
        score += 0.5 if "?" in transcript_excerpt else 0.0
        score += 0.4 if "!" in transcript_excerpt else 0.0
        score += sum(0.25 for token in ("wait", "what", "why", "no", "crazy", "secret", "caught", "never") if token in text)
        score += 0.35 if any(text.startswith(prefix) for prefix in ("why ", "what ", "how ", "when ", "this ", "that ")) else 0.0
        score -= 0.45 if any(text.startswith(prefix) for prefix in ("and ", "but ", "so ", "because ", "like ", "well ", "yeah ", "i mean ")) else 0.0
        score += 0.2 if transcript_excerpt.rstrip().endswith((".", "!", "?")) else -0.1
        score += 0.15 if 45 <= len(transcript_excerpt) <= 180 else -0.2
        if analysis_mode == "story_beats":
            score += sum(0.22 for token in ("but", "then", "because", "suddenly", "after") if token in text)
            score += max(0.0, 1.1 - abs(22.0 - duration_seconds) / 22.0)
        elif analysis_mode == "speaker_turns":
            score += sum(0.18 for token in ("you", "i", "we", "they") if token in text)
            score += max(0.0, 1.0 - abs(16.0 - duration_seconds) / 16.0)
        else:
            score += max(0.0, 1.0 - abs(14.0 - duration_seconds) / 14.0)
        return round(score, 3)

    def _candidate_title(self, transcript_excerpt: str, index: int) -> str:
        cleaned = re.sub(r"\s+", " ", transcript_excerpt).strip(" \"'")
        if not cleaned:
            return f"Candidate Clip {index}"
        if len(cleaned) > 74:
            return f"{cleaned[:71].rstrip()}..."
        return cleaned

    def _hook_reason(self, transcript_excerpt: str, analysis_mode: str) -> str:
        lowered = transcript_excerpt.lower()
        if any(token in lowered for token in ("wait", "what", "why")):
            return "Question-driven beat with immediate curiosity."
        if any(token in lowered for token in ("caught", "secret", "exposed")):
            return "Reveal-driven beat with strong tension."
        if analysis_mode == "story_beats":
            return "Story-beat window with enough context for a short-form narrative turn."
        if analysis_mode == "speaker_turns":
            return "Speaker-turn window built to preserve conversational momentum."
        if "!" in transcript_excerpt:
            return "High-energy line with emphatic punctuation."
        return "Compact spoken beat likely to land as a short-form hook."

    def _write_candidate_srt(self, candidate: ClipCandidate, cues: list[dict[str, Any]], output_dir: Path) -> Path | None:
        relevant = [
            cue
            for cue in cues
            if cue["end"] >= candidate.start_seconds and cue["start"] <= candidate.end_seconds
        ]
        if not relevant:
            return None
        subtitle_path = output_dir / f"{candidate.candidate_id}.srt"
        lines: list[str] = []
        subtitle_index = 1
        for cue in relevant:
            start = max(cue["start"] - candidate.start_seconds, 0.0)
            end = max(min(cue["end"], candidate.end_seconds) - candidate.start_seconds, start + 0.3)
            entries = self._subtitle_entries_for_cue(
                text=cue["text"],
                start_seconds=start,
                end_seconds=end,
                subtitle_strategy=candidate.subtitle_strategy,
            )
            for entry in entries:
                lines.extend(
                    [
                        str(subtitle_index),
                        f"{self._format_srt_timestamp(entry['start_seconds'])} --> {self._format_srt_timestamp(entry['end_seconds'])}",
                        entry["text"],
                        "",
                    ]
                )
                subtitle_index += 1
        subtitle_path.write_text("\n".join(lines), encoding="utf-8")
        return subtitle_path

    def _build_transcript_windows(
        self,
        *,
        source: ProjectSource,
        cues: list[dict[str, Any]],
        analysis_mode: str,
        min_clip_seconds: float,
        max_clip_seconds: float,
    ) -> list[dict[str, Any]]:
        duration_limit = float(source.duration_seconds or cues[-1]["end"])
        target_duration = {
            "hook_first": min(max_clip_seconds, max(min_clip_seconds, 14.0)),
            "speaker_turns": min(max_clip_seconds, max(min_clip_seconds, 18.0)),
            "story_beats": min(max_clip_seconds, max(min_clip_seconds, 22.0)),
        }[analysis_mode]
        preroll = {"hook_first": 0.8, "speaker_turns": 0.4, "story_beats": 1.5}[analysis_mode]
        max_cues = {"hook_first": 2, "speaker_turns": 4, "story_beats": 6}[analysis_mode]

        windows: list[dict[str, Any]] = []
        seen: set[tuple[int, int]] = set()

        for start_index, cue in enumerate(cues):
            start_seconds = max(float(cue["start"]) - preroll, 0.0)
            end_index = start_index
            excerpt_parts = [cue["text"]]
            end_seconds = float(cue["end"])

            while (
                end_index + 1 < len(cues)
                and end_index - start_index + 1 < max_cues
                and end_seconds - start_seconds < target_duration
            ):
                next_cue = cues[end_index + 1]
                next_duration = float(next_cue["end"]) - start_seconds
                if next_duration > max_clip_seconds:
                    break
                excerpt_parts.append(next_cue["text"])
                end_index += 1
                end_seconds = float(next_cue["end"])
                if end_seconds - start_seconds >= min_clip_seconds and self._is_good_window_stop(next_cue["text"], analysis_mode):
                    break

            end_seconds = min(end_seconds + (1.2 if analysis_mode == "story_beats" else 0.6), duration_limit)
            key = (int(start_seconds * 10), int(end_seconds * 10))
            if key in seen:
                continue
            seen.add(key)
            windows.append(
                {
                    "start_seconds": start_seconds,
                    "end_seconds": end_seconds,
                    "transcript_excerpt": " ".join(excerpt_parts).strip(),
                    "cue_start_index": start_index,
                    "cue_end_index": end_index,
                }
            )
        return windows

    def _is_good_window_stop(self, cue_text: str, analysis_mode: str) -> bool:
        lowered = cue_text.lower()
        if analysis_mode == "hook_first":
            return cue_text.endswith(("?", "!", ".")) or any(token in lowered for token in ("wait", "what", "why", "never"))
        if analysis_mode == "story_beats":
            return cue_text.endswith(".") or any(token in lowered for token in ("but", "then", "because", "suddenly", "after"))
        return cue_text.endswith(("?", ".", "!"))

    def _resolve_vertical_strategy(self, framing_mode: str, analysis_mode: str) -> str:
        if framing_mode != "auto":
            return framing_mode
        if analysis_mode == "consecutive_parts":
            return "speaker_focus"
        if analysis_mode == "speaker_turns":
            return "speaker_focus"
        if analysis_mode == "story_beats":
            return "face_focus"
        return "center_crop"

    def _vertical_overlay_y(self, vertical_strategy: str, frame_height: int) -> str:
        if vertical_strategy == "face_focus":
            return "((H-h)*0.12)"
        if vertical_strategy == "speaker_focus":
            return "((H-h)*0.18)"
        return "(H-h)/2"

    def _resolve_subtitle_strategy(self, subtitle_preset: str) -> str:
        mapping = {
            "clean": "clean_subtitles",
            "hook": "hook_caption",
            "karaoke": "karaoke_subtitles",
        }
        return mapping[subtitle_preset]

    def _signal_tokens(self, transcript_excerpt: str) -> list[str]:
        lowered = transcript_excerpt.lower()
        tracked = ("wait", "what", "why", "no", "crazy", "secret", "caught", "never", "but", "then", "because")
        return [token for token in tracked if token in lowered]

    def _diversify_candidates(self, candidates: list[ClipCandidate], limit: int) -> list[ClipCandidate]:
        selected: list[ClipCandidate] = []
        for candidate in sorted(candidates, key=lambda item: item.score, reverse=True):
            if any(self._clip_overlap_ratio(candidate, existing) > 0.58 for existing in selected):
                continue
            selected.append(candidate)
            if len(selected) >= limit:
                break
        if len(selected) < min(limit, len(candidates)):
            for candidate in sorted(candidates, key=lambda item: item.score, reverse=True):
                if candidate in selected:
                    continue
                selected.append(candidate)
                if len(selected) >= limit:
                    break
        return selected

    def _clip_overlap_ratio(self, left: ClipCandidate, right: ClipCandidate) -> float:
        start = max(left.start_seconds, right.start_seconds)
        end = min(left.end_seconds, right.end_seconds)
        overlap = max(0.0, end - start)
        if overlap <= 0:
            return 0.0
        left_duration = max(left.end_seconds - left.start_seconds, 0.1)
        right_duration = max(right.end_seconds - right.start_seconds, 0.1)
        return overlap / min(left_duration, right_duration)

    def _subtitle_entries_for_cue(
        self,
        *,
        text: str,
        start_seconds: float,
        end_seconds: float,
        subtitle_strategy: str,
    ) -> list[dict[str, Any]]:
        if subtitle_strategy == "karaoke_subtitles":
            words = text.split()
            if len(words) <= 3:
                return [{"start_seconds": start_seconds, "end_seconds": end_seconds, "text": text}]
            entries: list[dict[str, Any]] = []
            chunks = [" ".join(words[index : index + 3]) for index in range(0, len(words), 3)]
            total_duration = max(end_seconds - start_seconds, 0.6)
            slice_duration = total_duration / max(len(chunks), 1)
            for index, chunk in enumerate(chunks):
                chunk_start = start_seconds + (index * slice_duration)
                chunk_end = min(end_seconds, chunk_start + slice_duration)
                entries.append({"start_seconds": chunk_start, "end_seconds": max(chunk_end, chunk_start + 0.2), "text": chunk})
            return entries
        if subtitle_strategy == "hook_caption":
            emphasized = text.upper() if len(text.split()) <= 8 else text
            return [{"start_seconds": start_seconds, "end_seconds": end_seconds, "text": emphasized}]
        return [{"start_seconds": start_seconds, "end_seconds": end_seconds, "text": text}]

    def _format_srt_timestamp(self, seconds: float) -> str:
        milliseconds = int(round((seconds % 1) * 1000))
        whole_seconds = int(seconds)
        minutes, secs = divmod(whole_seconds, 60)
        hours, mins = divmod(minutes, 60)
        return f"{hours:02}:{mins:02}:{secs:02},{milliseconds:03}"

    def _asset_kind_for_filename(self, filename: str, media_type: str | None) -> ProjectAssetKind:
        suffix = Path(filename).suffix.lower()
        guessed = (media_type or mimetypes.guess_type(filename)[0] or "").lower()
        if suffix in {".png", ".jpg", ".jpeg", ".webp"} or guessed.startswith("image/"):
            return ProjectAssetKind.IMAGE
        if suffix in {".mp4", ".mov", ".m4v", ".webm"} or guessed.startswith("video/"):
            return ProjectAssetKind.VIDEO
        if suffix in {".mp3", ".wav", ".m4a"} or guessed.startswith("audio/"):
            return ProjectAssetKind.AUDIO
        if suffix in {".srt", ".vtt", ".txt"}:
            return ProjectAssetKind.TRANSCRIPT
        return ProjectAssetKind.DOCUMENT

    def _is_allowed_youtube_url(self, raw_url: str) -> bool:
        parsed = urlparse(raw_url)
        host = (parsed.netloc or "").lower()
        return "youtube.com" in host or "youtu.be" in host

    def _ffmpeg_escape(self, path: Path) -> str:
        return str(path).replace("\\", "\\\\").replace(":", "\\:").replace(",", "\\,").replace("[", "\\[").replace("]", "\\]")

    def _snap_consecutive_end(
        self,
        cues: list[dict[str, Any]],
        start_seconds: float,
        proposed_end: float,
        min_clip_seconds: float,
        max_clip_seconds: float,
    ) -> float:
        best_end = proposed_end
        best_distance = float("inf")
        for cue in cues:
            cue_end = float(cue["end"])
            if cue_end <= start_seconds + min_clip_seconds:
                continue
            if cue_end > start_seconds + max_clip_seconds:
                break
            distance = abs(cue_end - proposed_end)
            if distance < best_distance:
                best_end = cue_end
                best_distance = distance
        return best_end

    def _excerpt_for_range(self, cues: list[dict[str, Any]], start_seconds: float, end_seconds: float) -> str | None:
        relevant = [
            cue["text"]
            for cue in cues
            if float(cue["end"]) >= start_seconds and float(cue["start"]) <= end_seconds
        ]
        if not relevant:
            return None
        excerpt = " ".join(relevant).strip()
        excerpt = re.sub(r"\s+", " ", excerpt)
        if len(excerpt) > 160:
            excerpt = f"{excerpt[:157].rstrip()}..."
        return excerpt
