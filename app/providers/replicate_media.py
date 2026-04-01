from __future__ import annotations

import base64
import json
import mimetypes
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.config.settings import Settings
from app.models.show import Character
from app.providers.base import AnimationProvider, ImageGenerationProvider, VoiceProvider
from app.providers.local_media import SayVoiceProvider, build_transcript, probe_media_duration, safe_slug


class ReplicateError(RuntimeError):
    pass


class ReplicateRateLimitError(ReplicateError):
    def __init__(self, retry_after_seconds: float, message: str) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


@dataclass(frozen=True)
class ReplicateProfile:
    api_token: str | None
    base_url: str
    image_model: str
    video_model: str
    video_resolution: str
    voice_model: str
    timeout_seconds: int
    image_cost_usd: float
    video_cost_per_second_usd: float
    voice_cost_per_1k_chars_usd: float
    voice_name: str = "Adam"


def _normalize_model_path(model_name: str) -> str:
    return model_name.strip("/")


def _model_slug(model_name: str) -> str:
    return _normalize_model_path(model_name).replace("/", "__").replace(":", "__")


def _local_file_to_data_uri(value: str) -> str:
    path = Path(value).expanduser()
    if not path.exists() or not path.is_file():
        return value
    mime_type, _ = mimetypes.guess_type(path.name)
    mime_type = mime_type or "application/octet-stream"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def _normalize_reference_value(value: str) -> str:
    value = value.strip()
    if value.startswith(("http://", "https://", "data:")):
        return value
    return _local_file_to_data_uri(value)


def _is_nano_banana_model(model_name: str) -> bool:
    normalized = _normalize_model_path(model_name).lower()
    return "nano-banana" in normalized


def _image_resolution_for_model(model_name: str, requested: str) -> str:
    if _is_nano_banana_model(model_name):
        allowed = {"512px", "1k", "2k", "4k"}
        normalized = requested.strip().lower()
        return requested if normalized in allowed else "1K"
    return requested


def _is_seedance_model(model_name: str) -> bool:
    normalized = _normalize_model_path(model_name).lower()
    return "seedance" in normalized


def _is_veo_model(model_name: str) -> bool:
    normalized = _normalize_model_path(model_name).lower()
    return "veo" in normalized


def _retry_after_seconds(response: httpx.Response, attempt: int) -> float:
    retry_after = response.headers.get("retry-after")
    if retry_after:
        try:
            return max(float(retry_after), 1.0)
        except ValueError:
            pass
    return min(2.0 * (attempt + 1), 12.0)


def _is_retryable_overload_error(error: object) -> bool:
    if not isinstance(error, str):
        return False
    normalized = error.lower()
    retryable_markers = (
        "429 too many requests",
        "service is currently unavailable due to high demand",
        "modelratelimiterror",
        "(e003)",
        "please try again later",
        "gemini flash",
    )
    return any(marker in normalized for marker in retryable_markers)


MOCK_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jX2kAAAAASUVORK5CYII="
)


class ReplicateClient:
    def __init__(self, profile: ReplicateProfile) -> None:
        self.profile = profile

    def is_configured(self) -> bool:
        return bool(self.profile.api_token)

    def _headers(self) -> dict[str, str]:
        if not self.profile.api_token:
            raise ReplicateError("Replicate API token is not configured.")
        return {
            "Authorization": f"Token {self.profile.api_token}",
            "Content-Type": "application/json",
        }

    def create_prediction(self, model_name: str, input_payload: dict[str, Any]) -> dict[str, Any]:
        last_error: httpx.HTTPStatusError | None = None
        cooldown_seconds = 12.0
        for attempt in range(4):
            response = httpx.post(
                f"{self.profile.base_url}/models/{_normalize_model_path(model_name)}/predictions",
                headers=self._headers(),
                json={"input": input_payload},
                timeout=self.profile.timeout_seconds,
            )
            if response.status_code != 429:
                response.raise_for_status()
                return response.json()
            cooldown_seconds = _retry_after_seconds(response, attempt)
            last_error = httpx.HTTPStatusError(
                "Replicate rate limited the prediction request (429 Too Many Requests).",
                request=response.request,
                response=response,
            )
            if attempt == 3:
                break
            time.sleep(cooldown_seconds)
        if last_error is not None:
            raise ReplicateRateLimitError(
                retry_after_seconds=max(cooldown_seconds, 12.0),
                message="Replicate is under high demand right now (429 Too Many Requests).",
            ) from last_error
        raise ReplicateError("Replicate prediction request failed before reaching the API.")

    def get_prediction(self, url: str) -> dict[str, Any]:
        response = httpx.get(
            url,
            headers=self._headers(),
            timeout=self.profile.timeout_seconds,
        )
        response.raise_for_status()
        return response.json()

    def wait_for_prediction(self, prediction_url: str) -> dict[str, Any]:
        deadline = time.time() + self.profile.timeout_seconds
        current = self.get_prediction(prediction_url)
        while current.get("status") not in {"succeeded", "failed", "canceled"}:
            if time.time() >= deadline:
                raise ReplicateError("Timed out while waiting for Replicate prediction to complete.")
            time.sleep(2.0)
            current = self.get_prediction(prediction_url)
        return current

    def download_to_path(self, asset_url: str, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with httpx.stream("GET", asset_url, timeout=self.profile.timeout_seconds) as response:
            response.raise_for_status()
            with destination.open("wb") as handle:
                for chunk in response.iter_bytes():
                    handle.write(chunk)
        return destination


class ReplicateImageProvider(ImageGenerationProvider):
    name = "replicate_image"

    def __init__(self, profile: ReplicateProfile) -> None:
        self.profile = profile
        self.client = ReplicateClient(profile)

    def estimate_cost(self, *, image_count: int = 1) -> float:
        return round(max(image_count, 0) * self.profile.image_cost_usd, 4)

    def build_input(
        self,
        *,
        prompt: str,
        reference_images: list[str] | None = None,
        reference_tags: list[str] | None = None,
        aspect_ratio: str = "9:16",
        resolution: str = "1080p",
        seed: int | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
        }
        model_name = self.profile.image_model
        payload["resolution"] = _image_resolution_for_model(model_name, resolution)
        normalized_refs = [_normalize_reference_value(item) for item in (reference_images or [])[:3]]
        if _is_nano_banana_model(model_name):
            if normalized_refs:
                payload["image_input"] = normalized_refs
            payload["output_format"] = "jpg"
            payload["google_search"] = False
            payload["image_search"] = False
        else:
            if normalized_refs:
                payload["reference_images"] = normalized_refs
            if reference_tags:
                payload["reference_tags"] = reference_tags[: len(reference_images or [])]
        if seed is not None:
            payload["seed"] = seed
        return payload

    def submit_image_prediction(
        self,
        *,
        prompt: str,
        output_dir: str,
        label: str,
        reference_images: list[str] | None = None,
        reference_tags: list[str] | None = None,
        aspect_ratio: str = "9:16",
        resolution: str = "1080p",
        seed: int | None = None,
        allow_mock_fallback: bool = True,
    ) -> dict[str, Any]:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        if not self.client.is_configured():
            return self._mock_image_result(
                output_path=output_path,
                label=label,
                prompt=prompt,
                reference_images=reference_images,
                reference_tags=reference_tags,
            )

        try:
            prediction = self.client.create_prediction(
                self.profile.image_model,
                self.build_input(
                    prompt=prompt,
                    reference_images=reference_images,
                    reference_tags=reference_tags,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    seed=seed,
                ),
            )
        except ReplicateRateLimitError as exc:
            if not allow_mock_fallback:
                return {
                    "provider": self.name,
                    "status": "queued",
                    "model": self.profile.image_model,
                    "estimated_cost_usd": self.estimate_cost(),
                    "prompt": prompt,
                    "reference_images": reference_images or [],
                    "reference_tags": reference_tags or [],
                    "aspect_ratio": aspect_ratio,
                    "resolution": resolution,
                    "seed": seed,
                    "rate_limited": True,
                    "retry_after_seconds": exc.retry_after_seconds,
                    "retry_not_before": time.time() + exc.retry_after_seconds,
                    "error": str(exc),
                }
            return self._mock_image_result(
                output_path=output_path,
                label=label,
                prompt=prompt,
                reference_images=reference_images,
                reference_tags=reference_tags,
                error=str(exc),
            )
        except httpx.HTTPError as exc:
            if not allow_mock_fallback:
                return {
                    "provider": self.name,
                    "status": "failed",
                    "model": self.profile.image_model,
                    "estimated_cost_usd": self.estimate_cost(),
                    "error": str(exc),
                }
            return self._mock_image_result(
                output_path=output_path,
                label=label,
                prompt=prompt,
                reference_images=reference_images,
                reference_tags=reference_tags,
                error=str(exc),
            )
        return {
            "provider": self.name,
            "status": prediction.get("status", "starting"),
            "external_id": prediction.get("id"),
            "prediction_url": prediction.get("urls", {}).get("get"),
            "model": self.profile.image_model,
            "estimated_cost_usd": self.estimate_cost(),
            "prompt": prompt,
        }

    def _mock_image_result(
        self,
        *,
        output_path: Path,
        label: str,
        prompt: str,
        reference_images: list[str] | None,
        reference_tags: list[str] | None,
        error: str | None = None,
    ) -> dict[str, Any]:
        image_path = output_path / f"{safe_slug(label)}_mock_image.png"
        image_path.write_bytes(base64.b64decode(MOCK_PNG_BASE64))
        mock_path = output_path / f"{safe_slug(label)}_mock_image.json"
        mock_payload = {
            "provider": self.name,
            "prompt": prompt,
            "reference_images": reference_images or [],
            "reference_tags": reference_tags or [],
            "mock": True,
            "fallback_error": error,
            "image_path": str(image_path),
        }
        mock_path.write_text(json.dumps(mock_payload, indent=2), encoding="utf-8")
        return {
            "provider": self.name,
            "status": "succeeded",
            "path": str(image_path),
            "metadata_path": str(mock_path),
            "model": self.profile.image_model,
            "mock": True,
            "estimated_cost_usd": self.estimate_cost(),
            "fallback_error": error,
        }

    def refresh_prediction(self, task_payload: dict[str, Any], *, output_dir: str, label: str) -> dict[str, Any]:
        if task_payload.get("mock"):
            return task_payload

        if task_payload.get("rate_limited") and not task_payload.get("prediction_url"):
            retry_not_before = float(task_payload.get("retry_not_before") or 0.0)
            if time.time() < retry_not_before:
                return {
                    **task_payload,
                    "status": "queued",
                }
            try:
                retry_prediction = self.client.create_prediction(
                    self.profile.image_model,
                    self.build_input(
                        prompt=str(task_payload.get("prompt") or ""),
                        reference_images=list(task_payload.get("reference_images") or []),
                        reference_tags=list(task_payload.get("reference_tags") or []),
                        aspect_ratio=str(task_payload.get("aspect_ratio") or "9:16"),
                        resolution=str(task_payload.get("resolution") or "1080p"),
                        seed=task_payload.get("seed"),
                    ),
                )
            except ReplicateRateLimitError as exc:
                return {
                    **task_payload,
                    "status": "queued",
                    "rate_limited": True,
                    "retry_after_seconds": exc.retry_after_seconds,
                    "retry_not_before": time.time() + exc.retry_after_seconds,
                    "error": str(exc),
                }
            except httpx.HTTPError as exc:
                return {
                    **task_payload,
                    "status": "failed",
                    "error": str(exc),
                    "rate_limited": False,
                }
            return {
                **task_payload,
                "status": retry_prediction.get("status", "starting"),
                "external_id": retry_prediction.get("id"),
                "prediction_url": retry_prediction.get("urls", {}).get("get"),
                "rate_limited": False,
                "retry_after_seconds": None,
                "retry_not_before": None,
                "error": None,
            }

        prediction_url = task_payload.get("prediction_url")
        if not isinstance(prediction_url, str):
            raise ReplicateError("Missing Replicate prediction URL for image task.")

        prediction = self.client.get_prediction(prediction_url)
        status = prediction.get("status", "unknown")
        if status != "succeeded":
            if status in {"failed", "canceled"}:
                error_message = prediction.get("error")
                if _is_retryable_overload_error(error_message):
                    retry_after_seconds = 20.0
                    return {
                        **task_payload,
                        "status": "queued",
                        "rate_limited": True,
                        "retry_after_seconds": retry_after_seconds,
                        "retry_not_before": time.time() + retry_after_seconds,
                        "error": str(error_message),
                        "previous_external_id": task_payload.get("external_id"),
                        "external_id": None,
                        "prediction_url": None,
                    }
                return {
                    **task_payload,
                    "status": status,
                    "error": error_message,
                }
            return {
                **task_payload,
                "status": status,
            }

        output = prediction.get("output")
        if isinstance(output, list):
            output = output[0] if output else None
        if not isinstance(output, str):
            raise ReplicateError("Replicate image prediction completed without an output URL.")

        extension = Path(output).suffix or ".png"
        destination = Path(output_dir) / f"{safe_slug(label)}_{_model_slug(self.profile.image_model)}{extension}"
        self.client.download_to_path(output, destination)
        return {
            **task_payload,
            "status": "succeeded",
            "path": str(destination),
            "output_url": output,
            "actual_cost_usd": task_payload.get("estimated_cost_usd", 0.0),
        }

    def _wait_and_download(self, task_payload: dict[str, Any], *, output_dir: str, label: str) -> dict[str, Any]:
        if task_payload.get("mock"):
            return task_payload
        prediction = self.client.wait_for_prediction(str(task_payload["prediction_url"]))
        terminal = {**task_payload, "status": prediction.get("status", "failed")}
        if terminal["status"] != "succeeded":
            terminal["error"] = prediction.get("error")
            return terminal
        return self.refresh_prediction(terminal, output_dir=output_dir, label=label)

    def generate_character_asset(self, character: Character, visual_style: str, output_dir: str) -> dict[str, Any]:
        prompt = (
            f"Generate a polished consistent character still of {character.name}. "
            f"Style: {visual_style}. Preserve mobile readability, strong silhouette, clear face, and social-media-ready framing."
        )
        task = self.submit_image_prediction(prompt=prompt, output_dir=output_dir, label=character.character_id)
        result = self._wait_and_download(task, output_dir=output_dir, label=character.character_id)
        return {
            "path": result.get("path"),
            "kind": "replicate_character_image",
            "provider": self.name,
            "model": result.get("model"),
            "estimated_cost_usd": result.get("estimated_cost_usd", 0.0),
            "actual_cost_usd": result.get("actual_cost_usd", result.get("estimated_cost_usd", 0.0)),
            "metadata": result,
        }

    def generate_scene_asset(self, prompt: str, output_dir: str) -> dict[str, Any]:
        task = self.submit_image_prediction(prompt=prompt, output_dir=output_dir, label="scene")
        result = self._wait_and_download(task, output_dir=output_dir, label="scene")
        return {
            "path": result.get("path"),
            "kind": "replicate_scene_image",
            "provider": self.name,
            "model": result.get("model"),
            "estimated_cost_usd": result.get("estimated_cost_usd", 0.0),
            "actual_cost_usd": result.get("actual_cost_usd", result.get("estimated_cost_usd", 0.0)),
            "metadata": result,
        }


class ReplicateVideoProvider(AnimationProvider):
    name = "replicate_video"

    def __init__(self, profile: ReplicateProfile, settings: Settings) -> None:
        self.profile = profile
        self.client = ReplicateClient(profile)
        self.settings = settings

    def estimate_cost(self, *, duration_seconds: float) -> float:
        return round(max(duration_seconds, 0.0) * self.profile.video_cost_per_second_usd, 4)

    def build_input(
        self,
        *,
        prompt: str,
        model_name: str | None = None,
        image: str | None = None,
        aspect_ratio: str = "9:16",
        duration: int = 5,
        seed: int | None = None,
    ) -> dict[str, Any]:
        model_name = model_name or self.profile.video_model
        normalized_duration = duration if duration in {5, 10} else (5 if duration < 8 else 10)
        payload: dict[str, Any] = {
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
            "duration": normalized_duration,
        }
        if image:
            payload["image"] = _normalize_reference_value(image)
        if _is_seedance_model(model_name):
            payload["resolution"] = self.profile.video_resolution
            payload["fps"] = 24
            payload["camera_fixed"] = False
            payload["duration"] = normalized_duration
        if _is_veo_model(model_name):
            payload["resolution"] = "720p"
            payload["generate_audio"] = False
        if seed is not None:
            payload["seed"] = seed
        return payload

    def submit_video_prediction(
        self,
        *,
        prompt: str,
        output_dir: str,
        label: str,
        model_name: str | None = None,
        image: str | None = None,
        aspect_ratio: str = "9:16",
        duration_seconds: int = 5,
        seed: int | None = None,
    ) -> dict[str, Any]:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        estimated_cost = self.estimate_cost(duration_seconds=duration_seconds)
        resolved_model_name = model_name or self.profile.video_model
        if not self.client.is_configured():
            return self._mock_video_result(
                output_path=output_path,
                label=label,
                duration_seconds=duration_seconds,
                estimated_cost=estimated_cost,
                model_name=resolved_model_name,
            )

        try:
            prediction = self.client.create_prediction(
                resolved_model_name,
                self.build_input(
                    prompt=prompt,
                    model_name=resolved_model_name,
                    image=image,
                    aspect_ratio=aspect_ratio,
                    duration=duration_seconds,
                    seed=seed,
                ),
            )
        except httpx.HTTPError as exc:
            return self._mock_video_result(
                output_path=output_path,
                label=label,
                duration_seconds=duration_seconds,
                estimated_cost=estimated_cost,
                model_name=resolved_model_name,
                error=str(exc),
            )
        return {
            "provider": self.name,
            "status": prediction.get("status", "starting"),
            "external_id": prediction.get("id"),
            "prediction_url": prediction.get("urls", {}).get("get"),
            "model": resolved_model_name,
            "estimated_cost_usd": estimated_cost,
            "prompt": prompt,
            "duration_seconds": duration_seconds,
        }

    def _mock_video_result(
        self,
        *,
        output_path: Path,
        label: str,
        duration_seconds: int,
        estimated_cost: float,
        model_name: str,
        error: str | None = None,
    ) -> dict[str, Any]:
        clip_path = output_path / f"{safe_slug(label)}_mock_video.mp4"
        self._render_mock_clip(clip_path, label=label, duration_seconds=duration_seconds)
        return {
            "provider": self.name,
            "status": "succeeded",
            "path": str(clip_path),
            "model": model_name,
            "mock": True,
            "estimated_cost_usd": estimated_cost,
            "actual_cost_usd": estimated_cost,
            "fallback_error": error,
        }

    def refresh_prediction(self, task_payload: dict[str, Any], *, output_dir: str, label: str) -> dict[str, Any]:
        if task_payload.get("mock"):
            return task_payload

        prediction_url = task_payload.get("prediction_url")
        if not isinstance(prediction_url, str):
            raise ReplicateError("Missing Replicate prediction URL for video task.")

        prediction = self.client.get_prediction(prediction_url)
        status = prediction.get("status", "unknown")
        if status != "succeeded":
            if status in {"failed", "canceled"}:
                return {**task_payload, "status": status, "error": prediction.get("error")}
            return {**task_payload, "status": status}

        output = prediction.get("output")
        if isinstance(output, list):
            output = output[0] if output else None
        if not isinstance(output, str):
            raise ReplicateError("Replicate video prediction completed without an output URL.")

        extension = Path(output).suffix or ".mp4"
        model_name = str(task_payload.get("model") or self.profile.video_model)
        destination = Path(output_dir) / f"{safe_slug(label)}_{_model_slug(model_name)}{extension}"
        self.client.download_to_path(output, destination)
        return {
            **task_payload,
            "status": "succeeded",
            "path": str(destination),
            "output_url": output,
            "actual_cost_usd": task_payload.get("estimated_cost_usd", 0.0),
        }

    def animate_scene(self, shot_context: dict[str, Any], output_dir: str) -> dict[str, Any]:
        label = str(shot_context.get("shot_id", "scene"))
        prompt = str(
            shot_context.get("prompt")
            or f"{shot_context.get('setting', 'scene')}, {shot_context.get('camera', 'medium shot')}, {shot_context.get('notes', '')}"
        )
        duration = max(int(float(shot_context.get("duration_seconds", 5))), 1)
        task = self.submit_video_prediction(
            prompt=prompt,
            output_dir=output_dir,
            label=label,
            model_name=str(shot_context.get("model_name") or self.profile.video_model),
            duration_seconds=duration,
        )
        if not task.get("mock"):
            task = self.client.wait_for_prediction(str(task["prediction_url"]))
            task = self.refresh_prediction(
                {
                    "provider": self.name,
                    "prediction_url": task.get("urls", {}).get("get"),
                    "model": self.profile.video_model,
                    "estimated_cost_usd": self.estimate_cost(duration_seconds=duration),
                },
                output_dir=output_dir,
                label=label,
            )
        return {
            "path": task.get("path"),
            "kind": "replicate_video",
            "provider": self.name,
            "model": self.profile.video_model,
            "estimated_cost_usd": task.get("estimated_cost_usd", 0.0),
            "actual_cost_usd": task.get("actual_cost_usd", task.get("estimated_cost_usd", 0.0)),
            "metadata": task,
        }

    def _render_mock_clip(self, output_path: Path, *, label: str, duration_seconds: int) -> None:
        ffmpeg_path = shutil.which(self.settings.ffmpeg_path)
        if not ffmpeg_path:
            output_path.write_text(
                json.dumps({"label": label, "duration_seconds": duration_seconds, "mock": True}, indent=2),
                encoding="utf-8",
            )
            return

        command = [
            ffmpeg_path,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x172033:s={self.settings.render_width}x{self.settings.render_height}:d={duration_seconds}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=220:sample_rate=44100:duration={duration_seconds}",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-pix_fmt",
            "yuv420p",
            "-shortest",
            str(output_path),
        ]
        subprocess.run(command, check=True, capture_output=True, text=True)


class ReplicateVoiceProvider(VoiceProvider):
    name = "replicate_voice"

    def __init__(self, profile: ReplicateProfile, fallback_provider: VoiceProvider | None = None) -> None:
        self.profile = profile
        self.client = ReplicateClient(profile)
        self.fallback_provider = fallback_provider or SayVoiceProvider()

    def estimate_cost(self, script_lines: list[dict[str, Any]]) -> float:
        transcript = build_transcript(script_lines, include_speaker_labels=False)
        char_count = len(transcript)
        return round((char_count / 1000.0) * self.profile.voice_cost_per_1k_chars_usd, 4)

    def generate_voice(self, script_lines: list[dict[str, Any]], output_dir: str) -> dict[str, Any]:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        estimated_cost = self.estimate_cost(script_lines)
        transcript = build_transcript(script_lines, include_speaker_labels=False)
        voice_name = next(
            (
                str(line.get("replicate_voice_name") or line.get("voice_name"))
                for line in script_lines
                if line.get("replicate_voice_name") or line.get("voice_name")
            ),
            self.profile.voice_name,
        )

        if not self.client.is_configured():
            try:
                fallback = self.fallback_provider.generate_voice(script_lines, output_dir)
            except Exception:
                transcript_path = output_path / "replicate_voice_transcript.txt"
                transcript_path.write_text(transcript, encoding="utf-8")
                fallback = {
                    "path": None,
                    "kind": "voice_transcript_only",
                    "transcript_path": str(transcript_path),
                    "estimated_duration_seconds": max(len(transcript.split()) / 2.8, 1.0),
                }
            return {
                **fallback,
                "provider": self.name,
                "fallback_provider": getattr(self.fallback_provider, "name", "unknown"),
                "estimated_cost_usd": estimated_cost,
                "actual_cost_usd": 0.0,
                "mock": True,
            }

        try:
            prediction = self.client.create_prediction(
                self.profile.voice_model,
                {
                    "prompt": transcript,
                    "voice": voice_name,
                },
            )
        except httpx.HTTPError:
            fallback = self.fallback_provider.generate_voice(script_lines, output_dir)
            return {
                **fallback,
                "provider": self.name,
                "fallback_provider": getattr(self.fallback_provider, "name", "unknown"),
                "estimated_cost_usd": estimated_cost,
                "actual_cost_usd": 0.0,
                "mock": True,
            }
        prediction_url = prediction.get("urls", {}).get("get")
        if not isinstance(prediction_url, str):
            raise ReplicateError("Missing Replicate prediction URL for voice task.")

        terminal = self.client.wait_for_prediction(prediction_url)
        if terminal.get("status") != "succeeded":
            raise ReplicateError(str(terminal.get("error") or "Replicate voice prediction failed."))

        output = terminal.get("output")
        if isinstance(output, list):
            output = output[0] if output else None
        if not isinstance(output, str):
            raise ReplicateError("Replicate voice prediction completed without an output URL.")

        extension = Path(output).suffix or ".mp3"
        destination = output_path / f"{safe_slug('replicate_voice')}{extension}"
        self.client.download_to_path(output, destination)
        measured_duration = probe_media_duration(destination)
        metadata_path = output_path / "replicate_voice.json"
        metadata = {
            "provider": self.name,
            "model": self.profile.voice_model,
            "voice": voice_name,
            "estimated_cost_usd": estimated_cost,
            "actual_cost_usd": estimated_cost,
            "prediction_id": prediction.get("id"),
            "prediction_url": prediction_url,
            "output_url": output,
            "transcript": transcript,
            "estimated_duration_seconds": max(len(transcript.split()) / 2.8, 1.0),
            "measured_duration_seconds": measured_duration,
        }
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return {
            "path": str(destination),
            "kind": "voice_audio",
            "metadata_path": str(metadata_path),
            "provider": self.name,
            "model": self.profile.voice_model,
            "voice": voice_name,
            "estimated_duration_seconds": metadata["estimated_duration_seconds"],
            "measured_duration_seconds": measured_duration,
            "duration_seconds": measured_duration or metadata["estimated_duration_seconds"],
            "estimated_cost_usd": estimated_cost,
            "actual_cost_usd": estimated_cost,
        }
