from __future__ import annotations

from pathlib import Path

import httpx

from app.config.settings import Settings
from app.providers.local_media import build_transcript
from app.providers.replicate_media import (
    ReplicateImageProvider,
    ReplicateProfile,
    ReplicateRateLimitError,
    ReplicateVideoProvider,
    ReplicateVoiceProvider,
)


def build_profile() -> ReplicateProfile:
    return ReplicateProfile(
        api_token=None,
        base_url="https://api.replicate.com/v1",
        image_model="runwayml/gen4-image-turbo",
        video_model="bytedance/seedance-1.5-pro",
        video_resolution="480p",
        voice_model="elevenlabs/turbo-v2.5",
        timeout_seconds=60,
        image_cost_usd=0.02,
        video_cost_per_second_usd=0.025,
        voice_cost_per_1k_chars_usd=0.10,
    )


def test_replicate_image_provider_builds_reference_driven_input() -> None:
    provider = ReplicateImageProvider(build_profile())
    payload = provider.build_input(
        prompt="A recurring host in a bright studio.",
        reference_images=["https://example.com/a.png", "https://example.com/b.png"],
        reference_tags=["host", "style"],
        aspect_ratio="9:16",
        resolution="1080p",
        seed=7,
    )

    assert payload["prompt"] == "A recurring host in a bright studio."
    assert payload["reference_images"] == ["https://example.com/a.png", "https://example.com/b.png"]
    assert payload["reference_tags"] == ["host", "style"]
    assert payload["aspect_ratio"] == "9:16"
    assert payload["resolution"] == "1080p"
    assert payload["seed"] == 7


def test_replicate_video_provider_mock_mode_creates_local_clip(tmp_path: Path) -> None:
    provider = ReplicateVideoProvider(build_profile(), Settings(data_dir=tmp_path, output_dir=tmp_path / "output"))
    task = provider.submit_video_prediction(
        prompt="A dramatic vertical reaction shot.",
        output_dir=str(tmp_path),
        label="reaction",
        duration_seconds=4,
    )

    assert task["status"] == "succeeded"
    assert Path(task["path"]).exists()
    assert task["actual_cost_usd"] == 0.1


def test_replicate_video_provider_builds_seedance_cheap_input() -> None:
    provider = ReplicateVideoProvider(build_profile(), Settings(data_dir=Path("data"), output_dir=Path("output")))

    payload = provider.build_input(
        prompt="A speaker-focused vertical dialogue shot.",
        model_name="bytedance/seedance-1.5-pro",
        image="https://example.com/keyframe.jpg",
        aspect_ratio="9:16",
        duration=2,
    )

    assert payload["prompt"] == "A speaker-focused vertical dialogue shot."
    assert payload["image"] == "https://example.com/keyframe.jpg"
    assert payload["aspect_ratio"] == "9:16"
    assert payload["resolution"] == "480p"
    assert payload["fps"] == 24
    assert payload["duration"] == 5


def test_replicate_voice_provider_estimates_cost_by_transcript_characters(tmp_path: Path) -> None:
    provider = ReplicateVoiceProvider(build_profile())
    script_lines = [
        {"speaker_name": "Ava", "text": "This is a fast test line."},
        {"speaker_name": "Noah", "text": "And this is another one."},
    ]

    transcript = build_transcript(script_lines, include_speaker_labels=False)
    estimated = provider.estimate_cost(script_lines)

    assert estimated == round((len(transcript) / 1000.0) * 0.10, 4)


def test_replicate_image_provider_strict_mode_surfaces_http_failure_without_mock(
    tmp_path: Path, monkeypatch
) -> None:
    profile = ReplicateProfile(
        api_token="token",
        base_url="https://api.replicate.com/v1",
        image_model="google/nano-banana-2",
        video_model="bytedance/seedance-1.5-pro",
        video_resolution="480p",
        voice_model="elevenlabs/turbo-v2.5",
        timeout_seconds=60,
        image_cost_usd=0.02,
        video_cost_per_second_usd=0.025,
        voice_cost_per_1k_chars_usd=0.10,
    )
    provider = ReplicateImageProvider(profile)
    calls = {"count": 0}

    def fake_post(url: str, **_: object) -> httpx.Response:
        calls["count"] += 1
        return httpx.Response(
            status_code=500,
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("app.providers.replicate_media.httpx.post", fake_post)
    monkeypatch.setattr("app.providers.replicate_media.time.sleep", lambda _: None)

    result = provider.submit_image_prediction(
        prompt="A vertical reaction shot.",
        output_dir=str(tmp_path),
        label="reaction",
        allow_mock_fallback=False,
    )

    assert calls["count"] == 1
    assert result["status"] == "failed"
    assert "500" in result["error"]
    assert "path" not in result
    assert not result.get("mock")


def test_replicate_image_provider_rate_limit_stays_queued_for_retry(
    tmp_path: Path, monkeypatch
) -> None:
    profile = ReplicateProfile(
        api_token="token",
        base_url="https://api.replicate.com/v1",
        image_model="google/nano-banana-2",
        video_model="bytedance/seedance-1.5-pro",
        video_resolution="480p",
        voice_model="elevenlabs/turbo-v2.5",
        timeout_seconds=60,
        image_cost_usd=0.02,
        video_cost_per_second_usd=0.025,
        voice_cost_per_1k_chars_usd=0.10,
    )
    provider = ReplicateImageProvider(profile)

    monkeypatch.setattr(
        provider.client,
        "create_prediction",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            ReplicateRateLimitError(
                retry_after_seconds=15,
                message="Replicate is under high demand right now (429 Too Many Requests).",
            )
        ),
    )

    result = provider.submit_image_prediction(
        prompt="A vertical reaction shot.",
        output_dir=str(tmp_path),
        label="reaction",
        allow_mock_fallback=False,
    )

    assert result["status"] == "queued"
    assert result["rate_limited"] is True
    assert result["retry_after_seconds"] == 15
    assert "prediction_url" not in result or result["prediction_url"] is None


def test_replicate_image_provider_requeues_retryable_e003_failure(
    tmp_path: Path, monkeypatch
) -> None:
    provider = ReplicateImageProvider(build_profile())
    task_payload = {
        "status": "failed",
        "prompt": "A stylized reaction shot.",
        "reference_images": [],
        "reference_tags": [],
        "aspect_ratio": "9:16",
        "resolution": "1K",
        "seed": 7,
        "external_id": "pred_123",
        "prediction_url": "https://api.replicate.com/v1/predictions/pred_123",
    }

    monkeypatch.setattr(
        provider.client,
        "get_prediction",
        lambda *_args, **_kwargs: {
            "status": "failed",
            "error": "Service is currently unavailable due to high demand. Please try again later. (E003) (1cah9wlWR9)",
        },
    )

    refreshed = provider.refresh_prediction(
        task_payload,
        output_dir=str(tmp_path),
        label="retryable_still",
    )

    assert refreshed["status"] == "queued"
    assert refreshed["rate_limited"] is True
    assert refreshed["prediction_url"] is None
    assert refreshed["external_id"] is None
    assert refreshed["previous_external_id"] == "pred_123"
