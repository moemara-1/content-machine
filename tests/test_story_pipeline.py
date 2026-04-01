from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from app.analytics.service import AnalyticsService
from app.api import deps
from app.config.settings import Settings, get_settings
from app.continuity.service import ContinuityService
from app.experiments.service import ExperimentService
from app.main import app
from app.models.analytics import PerformanceMetric
from app.models.common import (
    ContentMode,
    DurationBand,
    HookStyle,
    JobStatus,
    NarratorMode,
    PublishState,
    RenderPhase,
    RenderState,
    ToneMode,
    VisualMode,
    VisualStyle,
)
from app.models.episode import Episode
from app.models.remix import ClipJobState, ProjectSource, ProjectSourceKind
from app.models.jobs import ProviderTask
from app.models.jobs import PublishJob, RenderJob
from app.models.experiments import ExperimentConfig, ExperimentDimension
from app.projects.samples import build_ai_wars_project, build_generic_project, PIPELINE_BY_MODE
from app.providers.registry import ProviderRegistry
from app.providers.base import ScriptGenerationProvider
from app.publishing.service import PublishingService
from app.rendering.assembler import VideoAssembler
from app.scoring.service import ScoreService
from app.remix.service import ClipRemixService
from app.storage.repositories import (
    ClipJobRepository,
    EpisodeIdeaRepository,
    EpisodeRepository,
    ExperimentConfigRepository,
    ExperimentResultRepository,
    PerformanceInsightRepository,
    PerformanceMetricRepository,
    ProjectAssetRepository,
    ProjectRepository,
    PublishJobRepository,
    ProjectSourceRepository,
    RenderJobRepository,
)
from app.story_engine.originality import OriginalityGuardrailService
from app.story_engine.service import StoryEngineService


def clear_dependency_caches() -> None:
    get_settings.cache_clear()
    deps.settings.cache_clear()
    deps.provider_registry.cache_clear()
    deps.show_repository.cache_clear()
    deps.project_repository.cache_clear()
    deps.idea_repository.cache_clear()
    deps.episode_repository.cache_clear()
    deps.variant_repository.cache_clear()
    deps.render_job_repository.cache_clear()
    deps.publish_job_repository.cache_clear()
    deps.clip_job_repository.cache_clear()
    deps.experiment_config_repository.cache_clear()
    deps.experiment_result_repository.cache_clear()
    deps.performance_metric_repository.cache_clear()
    deps.performance_insight_repository.cache_clear()
    deps.character_asset_repository.cache_clear()
    deps.project_asset_repository.cache_clear()
    deps.project_source_repository.cache_clear()
    deps.scene_template_repository.cache_clear()
    deps.animation_preset_repository.cache_clear()
    deps.asset_bundle_repository.cache_clear()
    deps.asset_service.cache_clear()
    deps.asset_assembly_service.cache_clear()
    deps.continuity_service.cache_clear()
    deps.originality_guard.cache_clear()
    deps.score_service.cache_clear()
    deps.project_service.cache_clear()
    deps.briefing_service.cache_clear()
    deps.clip_remix_service.cache_clear()
    deps.show_service.cache_clear()
    deps.story_engine_service.cache_clear()
    deps.experiment_service.cache_clear()
    deps.analytics_service.cache_clear()
    deps.video_assembler.cache_clear()
    deps.publishing_service.cache_clear()
    deps.orchestrator.cache_clear()


def build_services(tmp_path: Path):
    project = build_ai_wars_project()
    project.project_id = "project_test_ai_wars"
    project.config.show_bible.show_id = project.project_id
    originality = OriginalityGuardrailService()
    continuity = ContinuityService()
    score = ScoreService(originality, continuity)
    settings = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path / "output",
        replicate_api_token="",
        default_script_provider="template",
        openai_api_key=None,
        n8n_publish_webhook_url=None,
        n8n_publish_status_webhook_url=None,
        n8n_publish_shared_secret=None,
        tiktok_uploader_username=None,
    )
    registry = ProviderRegistry(settings)
    story = StoryEngineService(continuity, score, originality, registry.get_script_provider())
    project_repo = ProjectRepository(tmp_path)
    episode_repo = EpisodeRepository(tmp_path)
    render = VideoAssembler(
        RenderJobRepository(tmp_path),
        registry,
        tmp_path / "output",
        settings,
        project_repository=project_repo,
        episode_repository=episode_repo,
    )
    analytics = AnalyticsService(PerformanceMetricRepository(tmp_path), PerformanceInsightRepository(tmp_path))
    experiments = ExperimentService(ExperimentConfigRepository(tmp_path), ExperimentResultRepository(tmp_path), score)
    ideas_repo = EpisodeIdeaRepository(tmp_path)
    return project, story, render, analytics, experiments, ideas_repo, project_repo, episode_repo


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("REPLICATE_API_TOKEN", "")
    monkeypatch.setenv("DEFAULT_SCRIPT_PROVIDER", "template")
    monkeypatch.setenv("OPENAI_LOCAL_SECRET_PATH", str(tmp_path / ".secrets" / "openai_api_key"))
    monkeypatch.setenv("GEMINI_OAUTH_CLIENT_SECRET_PATH", str(tmp_path / ".secrets" / "gemini_client_secret.json"))
    monkeypatch.setenv("GEMINI_OAUTH_TOKEN_PATH", str(tmp_path / ".secrets" / "gemini_oauth_token.json"))
    monkeypatch.setenv("GCLOUD_BINARY", str(tmp_path / ".tools" / "missing-gcloud"))
    monkeypatch.setenv("GCLOUD_CONFIG_DIR", str(tmp_path / ".secrets" / "gcloud"))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("N8N_PUBLISH_WEBHOOK_URL", "")
    monkeypatch.setenv("N8N_PUBLISH_STATUS_WEBHOOK_URL", "")
    monkeypatch.setenv("N8N_PUBLISH_SHARED_SECRET", "")
    monkeypatch.setenv("TIKTOK_UPLOADER_USERNAME", "")
    monkeypatch.setenv("TIKTOK_UPLOADER_REPO_PATH", "")
    monkeypatch.setenv("TIKTOK_UPLOADER_CLI_PATH", "")
    monkeypatch.setenv("TIKTOK_UPLOADER_VIDEOS_DIR", "")
    monkeypatch.setenv("TIKTOK_UPLOADER_COOKIES_DIR", "")
    clear_dependency_caches()
    with TestClient(app) as test_client:
        yield test_client
    clear_dependency_caches()


def test_story_engine_generates_ranked_ideas_for_all_content_modes(tmp_path: Path):
    originality = OriginalityGuardrailService()
    continuity = ContinuityService()
    score = ScoreService(originality, continuity)
    registry = ProviderRegistry(
        Settings(
            data_dir=tmp_path,
            output_dir=tmp_path / "output",
            default_script_provider="template",
            openai_api_key=None,
            n8n_publish_webhook_url=None,
            n8n_publish_status_webhook_url=None,
            n8n_publish_shared_secret=None,
            tiktok_uploader_username=None,
        )
    )
    story = StoryEngineService(continuity, score, originality, registry.get_script_provider())

    for content_mode in ContentMode:
        project = build_ai_wars_project() if content_mode == ContentMode.FICTIONAL_SERIES else build_generic_project(
            name=f"{content_mode.value.title()} Project",
            content_mode=content_mode,
        )
        project.project_id = f"project_{content_mode.value}"
        if project.show_bible:
            project.config.show_bible.show_id = project.project_id

        ideas = story.generate_episode_ideas(project, count=3)

        assert len(ideas) == 3
        assert all(idea.project_id == project.project_id for idea in ideas)
        assert all(idea.content_mode == content_mode for idea in ideas)
        assert all(idea.visual_pipeline == PIPELINE_BY_MODE[content_mode].pipeline_type for idea in ideas)
        assert ideas[0].score_breakdown["total"] >= ideas[-1].score_breakdown["total"]


def test_variant_episode_creation_and_render_job(tmp_path: Path):
    project, story, render, _, experiments, _, project_repo, episode_repo = build_services(tmp_path)
    idea = story.generate_episode_ideas(project, count=1)[0]
    config = ExperimentConfig(
        project_id=project.project_id,
        name="Variant test",
        description="Variant test",
        dimensions=[
            ExperimentDimension(name="visual_mode", values=[VisualMode.BALANCED.value]),
            ExperimentDimension(name="narrator_mode", values=[NarratorMode.NARRATOR_LED.value]),
            ExperimentDimension(name="format_type", values=["mockumentary"]),
        ],
        max_variants=1,
    )
    variant = experiments.create_variants(project, idea, config)[0]
    effective_idea = idea.model_copy(
        update={
            "format_type": variant.format_type,
            "narrator_mode": variant.narrator_mode,
            "visual_pipeline": variant.visual_pipeline,
        }
    )

    episode = story.create_episode(
        project,
        effective_idea,
        visual_mode=variant.visual_mode,
        visual_style=variant.visual_style,
        variant_id=variant.variant_id,
    )
    project_repo.save(project)
    episode_repo.save(episode)
    job = render.render_episode(episode)
    assert job.phase == RenderPhase.AWAIT_PLAN_APPROVAL
    job = render.approve_plan(job.render_job_id)
    job = render.refresh_job(job.render_job_id)
    job = render.approve_preview(job.render_job_id)
    job = render.refresh_job(job.render_job_id)

    assert episode.source_variant_id == variant.variant_id
    assert episode.project_id == project.project_id
    assert episode.visual_pipeline == project.default_visual_pipeline.pipeline_type
    assert job.status == JobStatus.SUCCEEDED
    assert job.state == RenderState.SUCCEEDED
    assert job.pipeline_type == episode.visual_pipeline
    assert job.asset_manifest["project_id"] == project.project_id
    assert job.asset_manifest["prompt_packet"]
    assert job.asset_manifest["canon_pack_snapshot"]
    assert job.asset_manifest["voice_casting_map"]
    assert job.asset_manifest["editorial_plan"]["segments"]
    assert job.asset_manifest["edited_timed_units"]
    assert all("static_fallback" not in path for path in job.asset_manifest["generated_motion_clips"].values())


def test_template_script_provider_varies_fictional_series_dialogue_by_idea(tmp_path: Path):
    project, story, _, _, _, _, _, _ = build_services(tmp_path)
    ideas = story.generate_episode_ideas(project, count=2)

    episode_one = story.create_episode(project, ideas[0])
    episode_two = story.create_episode(project, ideas[1])

    lines_one = [line.text for line in episode_one.dialogue]
    lines_two = [line.text for line in episode_two.dialogue]

    assert lines_one != lines_two
    assert any("normal" in line.lower() or "room" in line.lower() for line in lines_one)
    assert any("normal" in line.lower() or "room" in line.lower() for line in lines_two)


def test_retry_blocked_preview_stills_requeues_only_failed_units(tmp_path: Path):
    project, story, render, _, _, _, project_repo, episode_repo = build_services(tmp_path)
    idea = story.generate_episode_ideas(project, count=1)[0]
    episode = story.create_episode(project, idea)
    project_repo.save(project)
    episode_repo.save(episode)

    job = render.render_episode(episode)
    job = render.approve_plan(job.render_job_id)

    blocked_unit_id = str(job.asset_manifest["approved_unit_ids"][0])
    healthy_unit_id = str(job.asset_manifest["approved_unit_ids"][1])
    job.phase = RenderPhase.AWAIT_PLAN_APPROVAL
    job.status = JobStatus.NEEDS_REVIEW
    job.state = RenderState.REVIEW_REQUIRED
    job.asset_manifest["still_candidates"] = {
        blocked_unit_id: [{"unit_id": blocked_unit_id, "path": "bad.png"}],
        healthy_unit_id: [{"unit_id": healthy_unit_id, "path": "good.png"}],
    }
    job.asset_manifest["selected_stills"] = {
        blocked_unit_id: "bad.png",
        healthy_unit_id: "good.png",
    }
    job.asset_manifest["generated_stills"] = [
        {"unit_id": blocked_unit_id, "path": "bad.png"},
        {"unit_id": healthy_unit_id, "path": "good.png"},
    ]
    job.asset_manifest["blocked_unit_ids"] = [blocked_unit_id]
    job.asset_manifest["blocked_units"] = {blocked_unit_id: "rate limited"}
    job.provider_tasks.append(
        ProviderTask(
            provider_name="replicate_image",
            task_kind="preview_still",
            state="failed",
            metadata={"unit_id": blocked_unit_id, "candidate_index": 1, "path": "bad.png"},
            error="rate limited",
        )
    )
    job.provider_tasks.append(
        ProviderTask(
            provider_name="replicate_image",
            task_kind="preview_still",
            state="succeeded",
            metadata={"unit_id": healthy_unit_id, "candidate_index": 1, "path": "good.png"},
        )
    )
    render.repository.save(job)

    retried = render.retry_blocked_units(job.render_job_id)

    assert retried.phase == RenderPhase.GENERATE_PREVIEW_STILLS
    assert retried.status == JobStatus.RUNNING
    assert retried.state == RenderState.RENDERING
    assert retried.asset_manifest["blocked_unit_ids"] == []
    assert retried.asset_manifest["blocked_units"] == {}
    assert blocked_unit_id not in retried.asset_manifest["still_candidates"]
    assert blocked_unit_id not in retried.asset_manifest["selected_stills"]
    assert all(
        str(task.metadata.get("unit_id")) != blocked_unit_id
        for task in retried.provider_tasks
        if task.task_kind == "preview_still"
    )
    assert healthy_unit_id in retried.asset_manifest["still_candidates"]
    assert any("Retrying preview still generation" in line for line in retried.decision_log)


def test_project_routes_and_show_compatibility(client: TestClient):
    project_response = client.post(
        "/api/projects",
        json={"name": "Commentary Lab", "content_mode": "faceless_commentary", "preset_id": None},
    )
    assert project_response.status_code == 200
    project = project_response.json()

    ideas_response = client.post(
        f"/api/projects/{project['project_id']}/ideas/generate",
        json={"count": 2},
    )
    assert ideas_response.status_code == 200
    ideas_payload = ideas_response.json()
    idea = ideas_payload["ideas"][0]
    assert idea["content_mode"] == "faceless_commentary"

    variants_response = client.post(
        f"/api/projects/{project['project_id']}/episodes/create-variants",
        json={
            "idea_id": idea["idea_id"],
            "experiment_name": "Commentary sweep",
            "description": "Test a couple of wrappers",
            "dimensions": [
                {"name": "visual_mode", "values": ["cheap", "balanced"]},
                {"name": "narrator_mode", "values": ["narrator_led"]},
            ],
            "max_variants": 2,
        },
    )
    assert variants_response.status_code == 200
    variant = variants_response.json()["variants"][0]

    episode_response = client.post(
        f"/api/projects/{project['project_id']}/episodes/create",
        json={"variant_id": variant["variant_id"]},
    )
    assert episode_response.status_code == 200
    episode = episode_response.json()
    assert episode["project_id"] == project["project_id"]
    assert episode["source_variant_id"] == variant["variant_id"]

    render_response = client.post(f"/api/episodes/{episode['episode_id']}/render", json={})
    assert render_response.status_code == 200
    render_job = render_response.json()
    assert render_job["status"] == "needs_review"
    assert render_job["state"] == "review_required"
    assert render_job["phase"] == "await_plan_approval"
    assert render_job["asset_manifest"]["prompt_packet"]
    assert render_job["asset_manifest"]["canon_pack_snapshot"]
    assert render_job["asset_manifest"]["voice_casting_map"]

    plan_approval = client.post(
        f"/api/render-jobs/{render_job['render_job_id']}/approve-plan",
        json={},
    )
    assert plan_approval.status_code == 200
    render_job = plan_approval.json()
    assert render_job["phase"] == "generate_preview_audio"

    refreshed_render = client.post(f"/api/render-jobs/{render_job['render_job_id']}/refresh")
    assert refreshed_render.status_code == 200
    render_job = refreshed_render.json()

    assert render_job["status"] == "needs_review"
    assert render_job["state"] == "review_required"
    assert render_job["phase"] == "await_preview_approval"
    assert render_job["asset_manifest"]["paper_cut_path"]

    approval = client.post(
        f"/api/render-jobs/{render_job['render_job_id']}/approve-preview",
        json={},
    )
    assert approval.status_code == 200
    render_job = approval.json()
    assert render_job["phase"] == "generate_motion_shots"

    refreshed_render = client.post(f"/api/render-jobs/{render_job['render_job_id']}/refresh")
    assert refreshed_render.status_code == 200
    render_job = refreshed_render.json()
    assert render_job["status"] == "succeeded"
    assert render_job["state"] == "succeeded"
    assert render_job["phase"] == "complete"

    render_job_lookup = client.get(f"/api/render-jobs/{render_job['render_job_id']}")
    assert render_job_lookup.status_code == 200
    assert render_job_lookup.json()["render_job_id"] == render_job["render_job_id"]

    latest_render_lookup = client.get(f"/api/episodes/{episode['episode_id']}/render-jobs/latest")
    assert latest_render_lookup.status_code == 200
    assert latest_render_lookup.json()["render_job_id"] == render_job["render_job_id"]

    publish_response = client.post(f"/api/episodes/{episode['episode_id']}/publish", json={})
    assert publish_response.status_code == 200
    publish_job = publish_response.json()
    assert publish_job["status"] == "needs_review"
    assert publish_job["state"] == "review_required"

    publish_job_lookup = client.get(f"/api/publish-jobs/{publish_job['publish_job_id']}")
    assert publish_job_lookup.status_code == 200
    assert publish_job_lookup.json()["publish_job_id"] == publish_job["publish_job_id"]

    latest_publish_lookup = client.get(f"/api/episodes/{episode['episode_id']}/publish-jobs/latest")
    assert latest_publish_lookup.status_code == 200
    assert latest_publish_lookup.json()["publish_job_id"] == publish_job["publish_job_id"]

    refreshed_publish = client.post(f"/api/publish-jobs/{publish_job['publish_job_id']}/refresh")
    assert refreshed_publish.status_code == 200
    assert refreshed_publish.json()["status"] == "needs_review"
    assert refreshed_publish.json()["state"] == "review_required"

    show_response = client.post("/api/shows", json={})
    assert show_response.status_code == 200
    show = show_response.json()
    show_id = show["show_id"]

    show_ideas_response = client.post(f"/api/shows/{show_id}/ideas/generate", json={"count": 2})
    assert show_ideas_response.status_code == 200
    show_ideas = show_ideas_response.json()
    assert show_ideas["show_id"] == show_id
    assert show_ideas["project_id"] == show_id

    metric_response = client.post(
        "/api/metrics/ingest",
        json={
            "project_id": show_id,
            "episode_id": episode["episode_id"],
            "publish_time": datetime.now(timezone.utc).isoformat(),
            "video_length_seconds": 28,
            "content_mode": "fictional_series",
            "format_type": "mockumentary",
            "narrator_mode": "dialogue_only",
            "visual_mode": "cheap",
            "visual_style": "glossy_stylized",
            "visual_pipeline": "character_fake_3d",
            "tone_mode": "mildly_spicy",
            "duration_band": "short_story",
            "characters_used": ["rex", "claressa"],
            "conflict_type": "status_clash",
            "hook_style": "status_flip",
            "views": 1200,
            "likes": 145,
            "shares": 23,
            "comments": 11,
            "completion_rate": 0.58,
            "average_watch_time_seconds": 16.4,
            "source": "test",
        },
    )
    assert metric_response.status_code == 200

    analytics_by_project = client.get(f"/api/analytics/summary?project_id={show_id}")
    assert analytics_by_project.status_code == 200
    assert analytics_by_project.json()["summary"]["count"] == 1

    analytics_by_show = client.get(f"/api/analytics/summary?show_id={show_id}")
    assert analytics_by_show.status_code == 200
    assert analytics_by_show.json()["summary"]["count"] == 1

    experiments_summary = client.get(f"/api/experiments/summary?project_id={project['project_id']}")
    assert experiments_summary.status_code == 200
    assert experiments_summary.json()["active_experiments"] >= 1


def test_openai_connection_routes_use_local_workspace_secret(client: TestClient, tmp_path: Path):
    secret_path = tmp_path / ".secrets" / "openai_api_key"

    status_response = client.get("/api/settings/integrations/openai")
    assert status_response.status_code == 200
    assert status_response.json()["connected"] is False
    assert status_response.json()["source"] == "none"

    connect_response = client.post(
        "/api/settings/integrations/openai",
        json={"api_key": "sk-test-12345678901234567890"},
    )
    assert connect_response.status_code == 200
    payload = connect_response.json()
    assert payload["connected"] is True
    assert payload["source"] == "workspace_secret"
    assert payload["can_disconnect_locally"] is True
    assert secret_path.exists()
    assert secret_path.read_text(encoding="utf-8").strip() == "sk-test-12345678901234567890"

    disconnect_response = client.delete("/api/settings/integrations/openai")
    assert disconnect_response.status_code == 200
    payload = disconnect_response.json()
    assert payload["connected"] is False
    assert payload["source"] == "none"
    assert not secret_path.exists()


def test_gemini_connection_routes_store_client_secret_locally(client: TestClient, tmp_path: Path):
    client_secret_source = tmp_path / "desktop_client.json"
    client_secret_source.write_text(
        '{"installed":{"client_id":"test-client","project_id":"demo-project","auth_uri":"https://accounts.google.com/o/oauth2/auth","token_uri":"https://oauth2.googleapis.com/token","client_secret":"secret","redirect_uris":["http://localhost"]}}',
        encoding="utf-8",
    )
    target_path = tmp_path / ".secrets" / "gemini_client_secret.json"

    status_response = client.get("/api/settings/integrations/gemini")
    assert status_response.status_code == 200
    assert status_response.json()["connected"] is False
    assert status_response.json()["ready_for_login"] is False

    connect_response = client.post(
        "/api/settings/integrations/gemini/client-secret",
        json={"client_secret_path": str(client_secret_source)},
    )
    assert connect_response.status_code == 200
    payload = connect_response.json()
    assert payload["connected"] is False
    assert payload["ready_for_login"] is True
    assert target_path.exists()
    assert target_path.read_text(encoding="utf-8") == client_secret_source.read_text(encoding="utf-8")

    disconnect_response = client.delete("/api/settings/integrations/gemini")
    assert disconnect_response.status_code == 200
    assert disconnect_response.json()["ready_for_login"] is True


def test_tiktok_uploader_status_route_reports_login_required(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    repo_path = tmp_path / "uploader"
    cookies_dir = repo_path / "CookiesDir"
    videos_dir = repo_path / "VideosDirPath"
    repo_path.mkdir(parents=True)
    cookies_dir.mkdir()
    videos_dir.mkdir()
    cli_path = repo_path / "cli.py"
    cli_path.write_text("print('stub cli')\n", encoding="utf-8")

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("REPLICATE_API_TOKEN", "")
    monkeypatch.setenv("DEFAULT_SCRIPT_PROVIDER", "template")
    monkeypatch.setenv("OPENAI_LOCAL_SECRET_PATH", str(tmp_path / ".secrets" / "openai_api_key"))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("TIKTOK_UPLOADER_USERNAME", "tiktok_test_account")
    monkeypatch.setenv("TIKTOK_UPLOADER_REPO_PATH", str(repo_path))
    monkeypatch.setenv("TIKTOK_UPLOADER_PYTHON", str(Path(sys.executable)))
    monkeypatch.setenv("TIKTOK_UPLOADER_CLI_PATH", str(cli_path))
    monkeypatch.setenv("TIKTOK_UPLOADER_VIDEOS_DIR", str(videos_dir))
    monkeypatch.setenv("TIKTOK_UPLOADER_COOKIES_DIR", str(cookies_dir))
    clear_dependency_caches()

    with TestClient(app) as test_client:
        response = test_client.get("/api/settings/integrations/tiktok-uploader")
        assert response.status_code == 200
        payload = response.json()
        assert payload["configured"] is True
        assert payload["status"] == "login_required"
        assert payload["has_saved_session"] is False
        assert payload["username"] == "tiktok_test_account"

    clear_dependency_caches()


def test_tiktok_uploader_login_route_starts_local_login(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    repo_path = tmp_path / "uploader"
    cookies_dir = repo_path / "CookiesDir"
    videos_dir = repo_path / "VideosDirPath"
    repo_path.mkdir(parents=True)
    cookies_dir.mkdir()
    videos_dir.mkdir()
    cli_path = repo_path / "cli.py"
    cli_path.write_text("print('stub cli')\n", encoding="utf-8")

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("REPLICATE_API_TOKEN", "")
    monkeypatch.setenv("DEFAULT_SCRIPT_PROVIDER", "template")
    monkeypatch.setenv("OPENAI_LOCAL_SECRET_PATH", str(tmp_path / ".secrets" / "openai_api_key"))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("TIKTOK_UPLOADER_USERNAME", "tiktok_test_account")
    monkeypatch.setenv("TIKTOK_UPLOADER_REPO_PATH", str(repo_path))
    monkeypatch.setenv("TIKTOK_UPLOADER_PYTHON", str(Path(sys.executable)))
    monkeypatch.setenv("TIKTOK_UPLOADER_CLI_PATH", str(cli_path))
    monkeypatch.setenv("TIKTOK_UPLOADER_VIDEOS_DIR", str(videos_dir))
    monkeypatch.setenv("TIKTOK_UPLOADER_COOKIES_DIR", str(cookies_dir))

    captured: dict[str, object] = {}

    def fake_launch(self, command):
        captured["command"] = command
        captured["cwd"] = str(repo_path)
        return {"pid": 4321, "launch_mode": "terminal"}

    monkeypatch.setattr(
        "app.providers.tiktok_requests_uploader.TikTokRequestsUploaderProvider._launch_login_command",
        fake_launch,
    )
    clear_dependency_caches()

    with TestClient(app) as test_client:
        response = test_client.post(
            "/api/settings/integrations/tiktok-uploader/login",
            json={"username": "custom_alias"},
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "login_started"
        assert payload["username"] == "custom_alias"
        assert captured["command"][-3:] == ["login", "-n", "custom_alias"]
        assert captured["cwd"] == str(repo_path)
        assert payload["launch_mode"] == "terminal"

    clear_dependency_caches()


def test_delete_project_cascades_related_records_and_files(client: TestClient, tmp_path: Path):
    project_response = client.post(
        "/api/projects",
        json={"name": "Delete Me", "content_mode": "fictional_series", "preset_id": None},
    )
    assert project_response.status_code == 200
    project = project_response.json()
    project_id = project["project_id"]

    source_video = tmp_path / "source.mp4"
    subprocess.run(
        [
            deps.settings().ffmpeg_path,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=720x1280:d=2",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(source_video),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    asset_response = client.post(
        f"/api/projects/{project_id}/assets/upload",
        files={"file": ("source.mp4", source_video.read_bytes(), "video/mp4")},
        data={"label": "Source Video"},
    )
    assert asset_response.status_code == 200
    asset = asset_response.json()["asset"]

    source_response = client.post(
        f"/api/projects/{project_id}/sources",
        json={
            "title": "Uploaded source",
            "rights_confirmed": True,
            "asset_id": asset["asset_id"],
        },
    )
    assert source_response.status_code == 200
    source = source_response.json()["source"]

    clip_job_response = client.post(
        f"/api/projects/{project_id}/clip-jobs/analyze",
        json={"source_id": source["source_id"], "preferred_clip_count": 2},
    )
    assert clip_job_response.status_code == 200
    clip_job = clip_job_response.json()

    clip_job_render_approval = client.post(
        f"/api/clip-jobs/{clip_job['clip_job_id']}/approve",
        json={"candidate_ids": [candidate["candidate_id"] for candidate in clip_job["candidates"][:1]]},
    )
    assert clip_job_render_approval.status_code == 200

    clip_job_render = client.post(f"/api/clip-jobs/{clip_job['clip_job_id']}/render")
    assert clip_job_render.status_code == 200
    rendered_clip_job = clip_job_render.json()
    assert rendered_clip_job["output_video_paths"]

    ideas_response = client.post(f"/api/projects/{project_id}/ideas/generate", json={"count": 1})
    assert ideas_response.status_code == 200
    idea = ideas_response.json()["ideas"][0]

    episode_response = client.post(
        f"/api/projects/{project_id}/episodes/create",
        json={"idea_id": idea["idea_id"]},
    )
    assert episode_response.status_code == 200
    episode = episode_response.json()

    render_response = client.post(f"/api/episodes/{episode['episode_id']}/render", json={})
    assert render_response.status_code == 200
    render_job = render_response.json()

    project_asset_path = Path(asset["path"])
    remix_output_path = Path(rendered_clip_job["output_video_paths"][0])
    render_dir = Path(render_job["metadata"]["render_dir"])
    assert project_asset_path.exists()
    assert remix_output_path.exists()
    assert render_dir.exists()

    delete_response = client.delete(f"/api/projects/{project_id}")
    assert delete_response.status_code == 200
    delete_payload = delete_response.json()
    assert delete_payload["deleted"] is True
    assert delete_payload["deleted_counts"]["episodes"] == 1
    assert delete_payload["deleted_counts"]["render_jobs"] == 1
    assert delete_payload["deleted_counts"]["clip_jobs"] == 1

    assert client.get(f"/api/projects/{project_id}").status_code == 404
    assert not project_asset_path.exists()
    assert not remix_output_path.exists()
    assert not render_dir.exists()


def test_brief_creation_and_clip_remix_pipeline_routes(client: TestClient, tmp_path: Path):
    project_response = client.post(
        "/api/projects/from-brief",
        json={
            "name": "Clip Vault",
            "recipe_family": "clip_remix",
            "master_brief": "Turn long interviews into sharp, subtitle-first short clips.",
            "reference_urls": ["https://www.youtube.com/watch?v=example"],
            "attachment_asset_ids": [],
            "initial_idea_count": 0,
        },
    )
    assert project_response.status_code == 200
    payload = project_response.json()
    project_id = payload["project"]["project_id"]
    assert payload["project"]["recipe_family"] == "clip_remix"
    assert payload["recipe"]["master_brief"].startswith("Turn long interviews")
    assert payload["ideas"] == []

    recipe_response = client.get(f"/api/projects/{project_id}/recipe")
    assert recipe_response.status_code == 200
    assert recipe_response.json()["recipe_family"] == "clip_remix"

    settings = deps.settings()
    sample_video = tmp_path / "sample_source.mp4"
    subprocess.run(
        [
            settings.ffmpeg_path,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x3355aa:s=720x1280:d=6",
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
            str(sample_video),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    with sample_video.open("rb") as handle:
        upload_response = client.post(
            f"/api/projects/{project_id}/assets/upload",
            files={"file": ("sample_source.mp4", handle, "video/mp4")},
            data={"label": "Interview Source"},
        )
    assert upload_response.status_code == 200
    asset = upload_response.json()["asset"]
    assert asset["kind"] == "video"

    refine_response = client.post(
        f"/api/projects/{project_id}/briefs/refine",
        json={
            "master_brief": "Use punchy hooks and preserve the original speaker cadence.",
            "attachment_asset_ids": [asset["asset_id"]],
            "reference_urls": ["https://youtube.com/watch?v=example"],
            "note": "Attach first source upload.",
        },
    )
    assert refine_response.status_code == 200
    assert refine_response.json()["recipe"]["attachment_asset_ids"] == [asset["asset_id"]]

    source_response = client.post(
        f"/api/projects/{project_id}/sources",
        json={
            "title": "Interview Source",
            "rights_confirmed": True,
            "asset_id": asset["asset_id"],
        },
    )
    assert source_response.status_code == 200
    source = source_response.json()["source"]
    assert source["kind"] == "uploaded_asset"

    sources_response = client.get(f"/api/projects/{project_id}/sources")
    assert sources_response.status_code == 200
    assert len(sources_response.json()["sources"]) == 1

    analyze_response = client.post(
        f"/api/projects/{project_id}/clip-jobs/analyze",
        json={
            "source_id": source["source_id"],
            "preferred_clip_count": 3,
            "analysis_mode": "speaker_turns",
            "framing_mode": "speaker_focus",
            "subtitle_preset": "karaoke",
            "min_clip_seconds": 8,
            "max_clip_seconds": 20,
        },
    )
    assert analyze_response.status_code == 200
    clip_job = analyze_response.json()
    assert clip_job["state"] == "review_required"
    assert len(clip_job["candidates"]) == 3
    assert clip_job["metadata"]["analysis_config"]["analysis_mode"] == "speaker_turns"
    assert clip_job["metadata"]["analysis_config"]["subtitle_preset"] == "karaoke"
    assert clip_job["candidates"][0]["vertical_strategy"] == "speaker_focus"
    assert clip_job["candidates"][0]["subtitle_strategy"] == "karaoke_subtitles"

    project_clip_jobs = client.get(f"/api/projects/{project_id}/clip-jobs")
    assert project_clip_jobs.status_code == 200
    assert len(project_clip_jobs.json()["clip_jobs"]) == 1

    approved_candidate_id = clip_job["candidates"][0]["candidate_id"]
    approve_response = client.post(
        f"/api/clip-jobs/{clip_job['clip_job_id']}/approve",
        json={"candidate_ids": [approved_candidate_id]},
    )
    assert approve_response.status_code == 200
    assert approve_response.json()["approved_candidate_ids"] == [approved_candidate_id]

    render_response = client.post(f"/api/clip-jobs/{clip_job['clip_job_id']}/render")
    assert render_response.status_code == 200
    rendered_job = render_response.json()
    assert rendered_job["state"] == "succeeded"
    assert len(rendered_job["output_video_paths"]) == 1
    assert rendered_job["metadata"]["render_progress"]["total_exports"] == 1
    assert rendered_job["metadata"]["render_progress"]["completed_exports"] == 1

    render_jobs_response = client.get(f"/api/projects/{project_id}/render-jobs")
    assert render_jobs_response.status_code == 200
    assert render_jobs_response.json()["render_jobs"] == []

    publish_jobs_response = client.get(f"/api/projects/{project_id}/publish-jobs")
    assert publish_jobs_response.status_code == 200
    assert publish_jobs_response.json()["publish_jobs"] == []


def test_prompt_packet_includes_full_frame_guardrails(client: TestClient):
    project_response = client.post(
        "/api/projects",
        json={"name": "AI Wars Guardrails", "content_mode": "fictional_series", "preset_id": "ai_wars", "bootstrap_sample": True},
    )
    assert project_response.status_code == 200
    project = project_response.json()

    ideas_response = client.post(
        f"/api/projects/{project['project_id']}/ideas/generate",
        json={"count": 1, "narrator_modes": ["dialogue_only"], "duration_bands": ["ultra_short"]},
    )
    assert ideas_response.status_code == 200
    idea = ideas_response.json()["ideas"][0]

    episode_response = client.post(
        f"/api/projects/{project['project_id']}/episodes/create",
        json={"idea_id": idea["idea_id"], "visual_mode": "cheap", "visual_style": "glossy_stylized"},
    )
    assert episode_response.status_code == 200
    episode = episode_response.json()

    render_response = client.post(f"/api/episodes/{episode['episode_id']}/render-preview", json={})
    assert render_response.status_code == 200
    prompt_packet = render_response.json()["asset_manifest"]["prompt_packet"]
    assert prompt_packet
    assert any("no split-screen" in entry["video_prompt"] for entry in prompt_packet)
    assert any("full-frame edge-to-edge vertical composition only" in entry["video_prompt"] for entry in prompt_packet)


def test_project_creation_bootstraps_assets_and_exposes_asset_routes(client: TestClient):
    project_response = client.post(
        "/api/projects",
        json={"name": "AI Wars", "content_mode": "fictional_series", "preset_id": "ai_wars"},
    )
    assert project_response.status_code == 200
    project = project_response.json()

    assets_response = client.get(f"/api/projects/{project['project_id']}/assets")
    assert assets_response.status_code == 200
    assets_payload = assets_response.json()

    assert assets_payload["summary"]["character_asset_count"] >= 3
    assert assets_payload["summary"]["scene_template_count"] >= 1
    assert assets_payload["summary"]["animation_preset_count"] >= 1
    assert assets_payload["summary"]["bundle_count"] >= 1
    assert len(assets_payload["character_assets"]) >= 3
    assert assets_payload["asset_bundles"][0]["project_id"] == project["project_id"]

    bootstrap_response = client.post(f"/api/projects/{project['project_id']}/assets/bootstrap")
    assert bootstrap_response.status_code == 200
    assert bootstrap_response.json()["summary"]["character_asset_count"] >= 3

    identity_response = client.get(f"/api/projects/{project['project_id']}/identity")
    assert identity_response.status_code == 200
    assert "visual_identity_pack" in identity_response.json()

    update_identity_response = client.post(
        f"/api/projects/{project['project_id']}/identity",
        json={
            "style_reference_paths": ["/tmp/style_ref.png"],
            "notes": ["Updated in test"],
            "merge": True,
        },
    )
    assert update_identity_response.status_code == 200
    assert update_identity_response.json()["visual_identity_pack"]["style_reference_paths"] == ["/tmp/style_ref.png"]


def test_analytics_service_summarizes_project_metrics(tmp_path: Path):
    project, story, _, analytics, _, _, _, _ = build_services(tmp_path)
    idea = story.generate_episode_ideas(project, count=1)[0]

    metric = PerformanceMetric(
        project_id=project.project_id,
        episode_id="ep_test",
        publish_time=datetime.now(timezone.utc),
        video_length_seconds=24,
        content_mode=project.content_mode,
        format_type="mockumentary",
        narrator_mode=NarratorMode.NARRATOR_LED,
        visual_mode=VisualMode.BALANCED,
        visual_style=VisualStyle.GLOSSY_STYLIZED,
        visual_pipeline=project.default_visual_pipeline.pipeline_type,
        tone_mode=ToneMode.MILDLY_SPICY,
        duration_band=DurationBand.SHORT_STORY,
        characters_used=idea.character_ids,
        conflict_type=idea.conflict_type,
        hook_style=HookStyle.STATUS_FLIP,
        views=1000,
        likes=120,
        shares=40,
        comments=15,
        completion_rate=0.54,
        average_watch_time_seconds=15.2,
        format_wrapper_id=idea.format_wrapper_id,
        edginess_level=idea.tone_mode.value,
    )
    analytics.ingest_metric(metric)
    summary = analytics.summary(project.project_id)

    assert summary["count"] == 1
    assert "top_dimensions" in summary
    assert "visual_pipeline" in summary["top_dimensions"]


def test_publishing_service_state_machine(tmp_path: Path):
    project, story, render, _, _, _, project_repo, episode_repo = build_services(tmp_path)
    idea = story.generate_episode_ideas(project, count=1)[0]
    episode = story.create_episode(project, idea, visual_mode=VisualMode.CHEAP, visual_style=VisualStyle.GLOSSY_STYLIZED)
    project_repo.save(project)
    episode_repo.save(episode)
    render_job = render.render_episode(episode)
    assert render_job.phase == RenderPhase.AWAIT_PLAN_APPROVAL
    render_job = render.approve_plan(render_job.render_job_id)
    render_job = render.refresh_job(render_job.render_job_id)
    assert render_job.phase == RenderPhase.AWAIT_PREVIEW_APPROVAL
    render_job = render.approve_preview(render_job.render_job_id)
    render_job = render.refresh_job(render_job.render_job_id)

    assert render_job.state == RenderState.SUCCEEDED
    assert all("static_fallback" not in path for path in render_job.asset_manifest["generated_motion_clips"].values())

    publishing = PublishingService(
        PublishJobRepository(tmp_path),
        RenderJobRepository(tmp_path),
        ClipJobRepository(tmp_path),
        project_repo,
        episode_repo,
        ProjectSourceRepository(tmp_path),
        ProviderRegistry(
            Settings(
                data_dir=tmp_path,
                output_dir=tmp_path / "output",
                default_script_provider="template",
                default_publishing_provider="tiktok_n8n_manual",
                openai_api_key=None,
                n8n_publish_webhook_url=None,
                n8n_publish_status_webhook_url=None,
                n8n_publish_shared_secret=None,
                tiktok_uploader_username=None,
            )
        ),
    )
    publish_job = publishing.publish_episode(episode)

    assert publish_job.status == JobStatus.NEEDS_REVIEW
    assert publish_job.state == PublishState.REVIEW_REQUIRED

    publish_again = publishing.publish_episode(episode)

    assert publish_again.publish_job_id == publish_job.publish_job_id
    assert "reusing existing publish job" in publish_again.audit_log[-1].lower()

    refreshed = publishing.refresh_job(publish_job.publish_job_id)

    assert refreshed.status == JobStatus.NEEDS_REVIEW
    assert refreshed.state == PublishState.REVIEW_REQUIRED


def test_workspace_alias_routes_and_dev_filtering(client: TestClient):
    show_response = client.post(
        "/api/shows/from-brief",
        json={
            "name": "Office Orbit",
            "master_brief": "A premium 3D office drama show.",
            "reference_urls": ["https://example.com/show-board"],
            "attachment_asset_ids": [],
            "feature_defaults": {},
            "overrides": {},
            "initial_idea_count": 2,
        },
    )
    assert show_response.status_code == 200
    show_payload = show_response.json()
    show = show_payload["project"]
    assert show_payload["show_id"] == show["project_id"]
    assert show["recipe_family"] == "series_3d"
    assert len(show_payload["ideas"]) == 2

    episode_response = client.post(
        f"/api/shows/{show['project_id']}/episodes",
        json={"idea_id": show_payload["ideas"][0]["idea_id"], "visual_mode": "cheap"},
    )
    assert episode_response.status_code == 200
    assert episode_response.json()["project_id"] == show["project_id"]

    meme_response = client.post(
        "/api/meme-labs/from-brief",
        json={
            "name": "Reaction Meme Lab",
            "master_brief": "Build fast meme drafts from workplace screenshots.",
            "reference_urls": [],
            "attachment_asset_ids": [],
            "feature_defaults": {},
            "overrides": {},
            "initial_idea_count": 2,
        },
    )
    assert meme_response.status_code == 200
    meme_payload = meme_response.json()
    assert meme_payload["lab_id"] == meme_payload["project"]["project_id"]
    assert meme_payload["lab"]["recipe_family"] == "meme_video"

    editorial_response = client.post(
        "/api/remix/editorial-projects",
        json={
            "name": "Podcast Hook Desk",
            "master_brief": "Prefer tension, short setup, and punchy captions.",
            "reference_urls": [],
            "attachment_asset_ids": [],
            "feature_defaults": {"clip_remix_defaults": {"analysis_mode": "hook_first"}},
            "overrides": {},
            "initial_idea_count": 0,
        },
    )
    assert editorial_response.status_code == 200
    editorial_payload = editorial_response.json()
    assert editorial_payload["editorial_project"]["project_feature"] == "clip_remix_studio"
    assert (
        editorial_payload["editorial_project"]["recipe_profile"]["model_defaults"]["clip_remix_mode"]
        == "clip_remix"
    )

    smoke_response = client.post(
        "/api/projects",
        json={"name": "Ops Smoke", "content_mode": "faceless_commentary", "preset_id": None},
    )
    assert smoke_response.status_code == 200

    visible_projects = client.get("/api/projects")
    assert visible_projects.status_code == 200
    visible_names = {project["name"] for project in visible_projects.json()["projects"]}
    assert "Office Orbit" in visible_names
    assert "Reaction Meme Lab" in visible_names
    assert "Podcast Hook Desk" in visible_names
    assert "Ops Smoke" not in visible_names

    all_projects = client.get("/api/projects?include_dev=true")
    assert all_projects.status_code == 200
    all_names = {project["name"] for project in all_projects.json()["projects"]}
    assert "Ops Smoke" in all_names


def test_publish_creates_new_job_when_provider_changes(tmp_path: Path):
    project, story, render, _, _, _, project_repo, episode_repo = build_services(tmp_path)
    idea = story.generate_episode_ideas(project, count=1)[0]
    episode = story.create_episode(project, idea, visual_mode=VisualMode.CHEAP, visual_style=VisualStyle.GLOSSY_STYLIZED)
    project_repo.save(project)
    episode_repo.save(episode)
    render_job = render.render_episode(episode)
    render_job = render.approve_plan(render_job.render_job_id)
    render_job = render.refresh_job(render_job.render_job_id)
    render_job = render.approve_preview(render_job.render_job_id)
    render_job = render.refresh_job(render_job.render_job_id)

    render_repo = RenderJobRepository(tmp_path)
    publish_repo = PublishJobRepository(tmp_path)
    settings = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path / "output",
        default_script_provider="template",
        default_publishing_provider="tiktok_stub",
        openai_api_key=None,
        n8n_publish_webhook_url=None,
        n8n_publish_status_webhook_url=None,
        n8n_publish_shared_secret=None,
        tiktok_uploader_username=None,
    )
    publishing = PublishingService(
        publish_repo,
        render_repo,
        ClipJobRepository(tmp_path),
        project_repo,
        episode_repo,
        ProjectSourceRepository(tmp_path),
        ProviderRegistry(settings),
    )

    existing_job = PublishJob(
        project_id=episode.project_id,
        episode_id=episode.episode_id,
        provider_name="tiktok_n8n_manual",
        caption="Old caption",
        hashtags=["#test"],
        status=JobStatus.NEEDS_REVIEW,
        state=PublishState.REVIEW_REQUIRED,
        audit_log=["Existing manual review job."],
    )
    publish_repo.save(existing_job)

    new_job = publishing.publish_episode(episode)

    assert new_job.publish_job_id != existing_job.publish_job_id
    assert new_job.provider_name == "tiktok_stub"
    preserved_existing = publish_repo.get(existing_job.publish_job_id)
    assert preserved_existing is not None
    assert "creating a new job instead of reusing" in preserved_existing.audit_log[-1].lower()


def test_direct_remix_session_and_outputs_library(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.remix.service.probe_media_duration", lambda _path: 96.0)

    session_response = client.post(
        "/api/remix/sessions",
        data={
            "title": "Interview Hooks",
            "rights_confirmed": "true",
            "preferred_clip_count": "3",
            "analysis_mode": "viral_intelligence",
            "framing_mode": "speaker_focus",
            "subtitle_preset": "karaoke",
            "min_clip_seconds": "8",
            "max_clip_seconds": "20",
        },
        files={"file": ("source.mp4", b"fake-video-data", "video/mp4")},
    )
    assert session_response.status_code == 200
    payload = session_response.json()
    assert payload["session"]["recipe_family"] == "clip_remix"
    assert payload["session"]["recipe_profile"]["model_defaults"]["clip_remix_mode"] == "clip_remix"
    assert payload["clip_job"]["state"] == "review_required"
    assert len(payload["clip_job"]["candidates"]) == 3
    assert payload["clip_job"]["metadata"]["analysis_config"]["analysis_mode"] == "viral_intelligence"

    clip_job = deps.clip_job_repository().get(payload["clip_job"]["clip_job_id"])
    clip_job.output_video_paths = ["/tmp/interview_hooks_export.mp4"]
    clip_job.status = JobStatus.SUCCEEDED
    clip_job.state = ClipJobState.SUCCEEDED
    clip_job.metadata["rendered_outputs"] = [
        {
            "output_id": f"{clip_job.clip_job_id}:{clip_job.candidates[0].candidate_id}",
            "candidate_id": clip_job.candidates[0].candidate_id,
            "title": "Part 1",
            "path": "/tmp/interview_hooks_export.mp4",
            "source_id": payload["source"]["source_id"],
            "source_title": payload["source"]["title"],
            "part_number": 1,
        }
    ]
    deps.clip_job_repository().save(clip_job)

    outputs_response = client.get("/api/outputs")
    assert outputs_response.status_code == 200
    outputs = outputs_response.json()["outputs"]
    session_output = next(output for output in outputs if output["project_id"] == payload["session_id"])
    assert session_output["origin_type"] == "clip_remix"
    assert session_output["project_name"] == "Interview Hooks"
    assert session_output["title"] == "Part 1"


def test_publish_project_output_supports_remix_exports(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.remix.service.probe_media_duration", lambda _path: 96.0)

    session_response = client.post(
        "/api/remix/sessions",
        data={
            "title": "Long-form Parts",
            "rights_confirmed": "true",
            "preferred_clip_count": "3",
            "analysis_mode": "consecutive_parts",
            "framing_mode": "auto",
            "subtitle_preset": "clean",
            "min_clip_seconds": "10",
            "max_clip_seconds": "24",
        },
        files={"file": ("source.mp4", b"fake-video-data", "video/mp4")},
    )
    assert session_response.status_code == 200
    payload = session_response.json()
    clip_job = deps.clip_job_repository().get(payload["clip_job"]["clip_job_id"])
    first_candidate = clip_job.candidates[0]
    clip_job.output_video_paths = ["/tmp/long_form_part_1.mp4"]
    clip_job.status = JobStatus.SUCCEEDED
    clip_job.state = ClipJobState.SUCCEEDED
    clip_job.metadata["rendered_outputs"] = [
        {
            "output_id": f"{clip_job.clip_job_id}:{first_candidate.candidate_id}",
            "candidate_id": first_candidate.candidate_id,
            "title": first_candidate.title,
            "path": "/tmp/long_form_part_1.mp4",
            "source_id": payload["source"]["source_id"],
            "source_title": payload["source"]["title"],
            "part_number": 1,
        }
    ]
    deps.clip_job_repository().save(clip_job)

    publish_response = client.post(
        f"/api/projects/{payload['session_id']}/outputs/publish",
        json={
            "output_id": f"{clip_job.clip_job_id}:{first_candidate.candidate_id}",
            "tiktok_account_alias": "test_alias",
        },
    )
    assert publish_response.status_code == 200
    publish_job = publish_response.json()
    assert publish_job["output_kind"] == "remix_export"
    assert publish_job["clip_job_id"] == clip_job.clip_job_id
    assert publish_job["output_title"] == first_candidate.title
    assert publish_job["state"] == "review_required"


def test_consecutive_parts_mode_builds_serial_clip_candidates(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("app.remix.service.probe_media_duration", lambda _path: 84.0)

    session_response = client.post(
        "/api/remix/sessions",
        data={
            "title": "Consecutive Parts",
            "rights_confirmed": "true",
            "preferred_clip_count": "4",
            "analysis_mode": "consecutive_parts",
            "framing_mode": "auto",
            "subtitle_preset": "clean",
            "min_clip_seconds": "10",
            "max_clip_seconds": "24",
        },
        files={"file": ("source.mp4", b"fake-video-data", "video/mp4")},
    )
    assert session_response.status_code == 200
    clip_job = session_response.json()["clip_job"]
    assert clip_job["metadata"]["analysis_config"]["analysis_mode"] == "consecutive_parts"
    assert clip_job["candidates"][0]["title"] == "Part 1"
    assert clip_job["candidates"][1]["start_seconds"] >= clip_job["candidates"][0]["end_seconds"]
    assert clip_job["candidates"][0]["vertical_strategy"] == "speaker_focus"


def test_viral_intelligence_clip_analysis_uses_ai_editorial_selection(tmp_path: Path):
    class FakeClipIntelligenceProvider(ScriptGenerationProvider):
        name = "fake_clip_llm"

        def generate_script(self, project, idea, context):
            raise NotImplementedError

        def select_viral_clip_candidates(self, project, source, candidates, context=None):
            assert project.project_id == "project_clip_lab"
            assert source["title"] == "Podcast Interview"
            assert len(candidates) >= 3
            return {
                "analysis_notes": [
                    "Prioritized clips that open with conflict and still land a self-contained payoff."
                ],
                "selections": [
                    {
                        "candidate_id": candidates[1]["candidate_id"],
                        "title": "The admission hits before the viewer can scroll away",
                        "hook_reason": "Strong accusation opens the clip and the reveal lands inside the same window.",
                        "editorial_angle": "instant-conflict-with-payoff",
                        "caption_strategy": "lead with the accusation and let the payoff answer it",
                        "recommended_subtitle_strategy": "hook_caption",
                        "score": 9.4,
                    }
                ],
            }

    settings = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path / "output",
        default_script_provider="template",
        openai_api_key=None,
        n8n_publish_webhook_url=None,
        n8n_publish_status_webhook_url=None,
        n8n_publish_shared_secret=None,
        tiktok_uploader_username=None,
    )
    project_repo = ProjectRepository(tmp_path)
    asset_repo = ProjectAssetRepository(tmp_path)
    source_repo = ProjectSourceRepository(tmp_path)
    clip_repo = ClipJobRepository(tmp_path)

    project = build_generic_project(name="Clip Lab", content_mode=ContentMode.CLIP_REMIX_REACTION)
    project.project_id = "project_clip_lab"
    project.recipe_profile.master_brief = "Find clips that open on tension and still resolve enough to feel complete."
    project_repo.save(project)

    source = source_repo.save(
        ProjectSource(
            project_id=project.project_id,
            kind=ProjectSourceKind.UPLOADED_ASSET,
            rights_confirmed=True,
            title="Podcast Interview",
            local_media_path="/tmp/podcast.mp4",
            transcript_text=(
                "WEBVTT\n\n"
                "00:00:00.000 --> 00:00:03.000\n"
                "Wait, you told the whole team you were not involved.\n\n"
                "00:00:03.000 --> 00:00:06.800\n"
                "I said I was not leading it, which is very different.\n\n"
                "00:00:06.800 --> 00:00:11.200\n"
                "That only sounds different if nobody heard the promise you made on camera.\n\n"
                "00:00:11.200 --> 00:00:15.800\n"
                "Fine, I changed the plan after the numbers collapsed.\n\n"
                "00:00:15.800 --> 00:00:20.000\n"
                "So the real story is that you changed it and hoped nobody would notice.\n"
            ),
            duration_seconds=20.0,
        )
    )

    service = ClipRemixService(
        settings,
        project_repo,
        asset_repo,
        source_repo,
        clip_repo,
        FakeClipIntelligenceProvider(),
    )
    job = service.analyze_source(
        project_id=project.project_id,
        source_id=source.source_id,
        preferred_clip_count=1,
        analysis_mode="viral_intelligence",
        framing_mode="auto",
        subtitle_preset="clean",
        min_clip_seconds=6,
        max_clip_seconds=16,
    )

    assert job.state == ClipJobState.REVIEW_REQUIRED
    assert len(job.candidates) == 1
    assert job.metadata["analysis_config"]["analysis_mode"] == "viral_intelligence"
    assert job.metadata["editorial_selection"]["ai_ranked"] is True
    assert job.candidates[0].title == "The admission hits before the viewer can scroll away"
    assert job.candidates[0].subtitle_strategy == "hook_caption"
    assert job.candidates[0].metadata["llm_selected"] is True
    assert any("Prioritized clips" in note for note in job.analysis_notes)


def test_clip_transcript_parser_normalizes_html_and_rolling_cues(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        output_dir=tmp_path / "output",
        default_script_provider="template",
        openai_api_key=None,
        n8n_publish_webhook_url=None,
        n8n_publish_status_webhook_url=None,
        n8n_publish_shared_secret=None,
        tiktok_uploader_username=None,
    )
    service = ClipRemixService(
        settings,
        ProjectRepository(tmp_path),
        ProjectAssetRepository(tmp_path),
        ProjectSourceRepository(tmp_path),
        ClipJobRepository(tmp_path),
        ProviderRegistry(settings).get_script_provider(),
    )
    cues = service._normalize_cues(
        service._parse_vtt(
        "WEBVTT\n\n"
        "00:00:00.000 --> 00:00:02.000\n"
        "&gt;&gt; And you know\n\n"
        "00:00:01.800 --> 00:00:04.000\n"
        "&gt;&gt; And you know, but what else has he done that makes sustainable abundance?\n"
        )
    )
    assert len(cues) == 1
    assert cues[0]["text"] == "And you know, but what else has he done that makes sustainable abundance?"


def test_direct_remix_session_accepts_youtube_without_real_file(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    def fake_download(_self, source):
        return {
            "media_path": f"/tmp/{source.source_id}.mp4",
            "transcript_path": None,
            "transcript_text": "mock transcript",
        }

    def fake_probe(_path: str | None) -> float:
        return 30.0

    monkeypatch.setattr("app.remix.service.ClipRemixService._download_youtube_source", fake_download)
    monkeypatch.setattr("app.remix.service.probe_media_duration", fake_probe)
    session_response = client.post(
        "/api/remix/sessions",
        data={
            "title": "YouTube Hooks",
            "rights_confirmed": "true",
            "youtube_url": "https://www.youtube.com/shorts/5Uk-2ngKgJw",
        },
        files={"file": ("", b"", "application/octet-stream")},
    )
    assert session_response.status_code == 200
    payload = session_response.json()
    assert payload["session"]["recipe_family"] == "clip_remix"
    assert payload["source"]["kind"] == "youtube_url"
    assert payload["source"]["source_url"] == "https://www.youtube.com/shorts/5Uk-2ngKgJw"


def test_global_outputs_and_publish_queue_views(client: TestClient):
    show_response = client.post(
        "/api/shows/from-brief",
        json={
            "name": "Status Spiral",
            "master_brief": "A premium 3D social drama show.",
            "reference_urls": [],
            "attachment_asset_ids": [],
            "feature_defaults": {},
            "overrides": {},
            "initial_idea_count": 1,
        },
    )
    assert show_response.status_code == 200
    show_payload = show_response.json()
    show_id = show_payload["show_id"]
    show = deps.project_repository().get(show_id)

    episode_response = client.post(
        f"/api/shows/{show_id}/episodes",
        json={"idea_id": show_payload["ideas"][0]["idea_id"], "visual_mode": "cheap"},
    )
    assert episode_response.status_code == 200
    episode = episode_response.json()

    render_job = RenderJob(
        project_id=show_id,
        episode_id=episode["episode_id"],
        provider_name="replicate_video",
        pipeline_type=show.default_visual_pipeline.pipeline_type,
        visual_mode=VisualMode.CHEAP,
        status=JobStatus.SUCCEEDED,
        state=RenderState.SUCCEEDED,
        phase=RenderPhase.COMPLETE,
        output_video_path="/tmp/status_spiral_final.mp4",
    )
    deps.render_job_repository().save(render_job)

    publish_job = PublishJob(
        project_id=show_id,
        episode_id=episode["episode_id"],
        provider_name="tiktok_n8n_manual",
        caption="Status Spiral episode 1",
        hashtags=["#aiwars"],
        status=JobStatus.NEEDS_REVIEW,
        state=PublishState.REVIEW_REQUIRED,
    )
    deps.publish_job_repository().save(publish_job)

    outputs_response = client.get("/api/outputs")
    assert outputs_response.status_code == 200
    output = next(item for item in outputs_response.json()["outputs"] if item["output_id"] == render_job.render_job_id)
    assert output["origin_type"] == "show"
    assert output["title"] == episode["title"]

    publish_response = client.get("/api/publish-queue")
    assert publish_response.status_code == 200
    queued = next(item for item in publish_response.json()["publish_jobs"] if item["publish_job_id"] == publish_job.publish_job_id)
    assert queued["project_name"] == "Status Spiral"
    assert queued["episode_title"] == episode["title"]


def test_publish_status_callback_updates_job(client: TestClient):
    publish_job = PublishJob(
        project_id="project_callback",
        episode_id="episode_callback",
        provider_name="tiktok_n8n_manual",
        caption="Callback test",
        hashtags=["#callback"],
        status=JobStatus.NEEDS_REVIEW,
        state=PublishState.REVIEW_REQUIRED,
    )
    deps.publish_job_repository().save(publish_job)

    response = client.post(
        f"/api/publish-jobs/{publish_job.publish_job_id}/status",
        json={
            "status": "scheduled",
            "external_id": "n8n_123",
            "metadata": {"ticket": "ops-1"},
            "note": "n8n accepted the draft",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "succeeded"
    assert payload["state"] == "scheduled"
    assert payload["external_id"] == "n8n_123"
    assert payload["metadata"]["ticket"] == "ops-1"
    assert payload["audit_log"][-2:] == [
        "n8n accepted the draft",
        "External status update: scheduled",
    ]


def test_publish_status_callback_requires_secret(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("REPLICATE_API_TOKEN", "")
    monkeypatch.setenv("DEFAULT_SCRIPT_PROVIDER", "template")
    monkeypatch.setenv("OPENAI_LOCAL_SECRET_PATH", str(tmp_path / ".secrets" / "openai_api_key"))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("N8N_PUBLISH_SHARED_SECRET", "topsecret")
    clear_dependency_caches()

    with TestClient(app) as secured_client:
        publish_job = PublishJob(
            project_id="project_secured_callback",
            episode_id="episode_secured_callback",
            provider_name="tiktok_n8n_manual",
            caption="Secured callback test",
            hashtags=["#secure"],
            status=JobStatus.NEEDS_REVIEW,
            state=PublishState.REVIEW_REQUIRED,
        )
        deps.publish_job_repository().save(publish_job)

        denied = secured_client.post(
            f"/api/publish-jobs/{publish_job.publish_job_id}/status",
            json={"status": "scheduled"},
        )
        assert denied.status_code == 403

        allowed = secured_client.post(
            f"/api/publish-jobs/{publish_job.publish_job_id}/status",
            headers={"X-N8N-Secret": "topsecret"},
            json={"status": "scheduled", "external_id": "n8n_secure"},
        )
        assert allowed.status_code == 200
        assert allowed.json()["state"] == "scheduled"

    clear_dependency_caches()
