from __future__ import annotations

import shutil

from app.config.settings import Settings
from app.providers.base import (
    AnimationProvider,
    ImageGenerationProvider,
    LipSyncProvider,
    MusicSfxProvider,
    PublishingProvider,
    ScriptGenerationProvider,
    SubtitleProvider,
    VoiceProvider,
)
from app.providers.blender_render import BlenderRenderProfile, BlenderRenderProvider
from app.providers.cli_lipsync import CliLipSyncProfile, CliLipSyncProvider
from app.providers.codex_chatgpt import CodexChatGPTProfile, CodexChatGPTProvider
from app.providers.gemini_text import GeminiTextProfile, GeminiTextProvider
from app.providers.hunyuan_character import HunyuanCharacterProfile, HunyuanCharacterProvider
from app.providers.local_media import SayVoiceProvider
from app.providers.mock import (
    NativeSubtitleProvider,
    StubAnimationProvider,
    StubImageProvider,
    StubLipSyncProvider,
    StubMusicProvider,
    TikTokBrowserFallbackPublishingProvider,
    StubVoiceProvider,
    TemplateScriptProvider,
    TikTokStubPublishingProvider,
)
from app.providers.openai_script import OpenAIScriptProfile, OpenAIScriptProvider
from app.providers.replicate_media import ReplicateImageProvider, ReplicateProfile, ReplicateVideoProvider, ReplicateVoiceProvider
from app.providers.tiktok_n8n import TikTokN8nManualProfile, TikTokN8nManualPublishingProvider
from app.providers.tiktok_requests_uploader import TikTokRequestsUploaderProfile, TikTokRequestsUploaderProvider


class ProviderRegistry:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        template_script_provider = TemplateScriptProvider()
        self.script_providers = {
            template_script_provider.name: template_script_provider,
            CodexChatGPTProvider.name: CodexChatGPTProvider(
                CodexChatGPTProfile(
                    binary=settings.codex_binary,
                    model=settings.codex_model,
                    timeout_seconds=settings.codex_timeout_seconds,
                )
            ),
            GeminiTextProvider.name: GeminiTextProvider(
                GeminiTextProfile(
                    client_secret_path=settings.gemini_oauth_client_secret_path,
                    token_path=settings.gemini_oauth_token_path,
                    model=settings.gemini_text_model,
                    idea_model=settings.gemini_idea_model,
                    script_model=settings.gemini_script_model,
                    publish_model=settings.gemini_publish_model,
                    gcloud_config_dir=settings.gcloud_config_dir,
                    gcp_project=settings.gemini_gcp_project,
                    location=settings.gemini_gcp_location,
                    timeout_seconds=settings.gemini_timeout_seconds,
                    python_binary=settings.gemini_python_binary,
                    login_entrypoint=settings.gemini_login_entrypoint,
                    gcloud_binary=settings.gcloud_binary,
                )
            ),
            OpenAIScriptProvider.name: OpenAIScriptProvider(
                OpenAIScriptProfile(
                    api_key=settings.openai_api_key,
                    base_url=settings.openai_api_base_url,
                    model=settings.openai_script_model,
                    timeout_seconds=settings.openai_timeout_seconds,
                )
            ),
        }
        self.image_providers = {StubImageProvider.name: StubImageProvider()}
        self.animation_providers = {StubAnimationProvider.name: StubAnimationProvider()}
        self.voice_providers = {
            StubVoiceProvider.name: StubVoiceProvider(),
            SayVoiceProvider.name: SayVoiceProvider(),
        }
        self.lipsync_providers = {
            StubLipSyncProvider.name: StubLipSyncProvider(),
            CliLipSyncProvider.name: CliLipSyncProvider(
                CliLipSyncProfile(binary_name=settings.rhubarb_path)
            ),
        }
        self.subtitle_providers = {NativeSubtitleProvider.name: NativeSubtitleProvider()}
        self.music_providers = {StubMusicProvider.name: StubMusicProvider()}
        self.publishing_providers = {
            TikTokStubPublishingProvider.name: TikTokStubPublishingProvider(),
            TikTokN8nManualPublishingProvider.name: TikTokN8nManualPublishingProvider(
                TikTokN8nManualProfile(
                    webhook_url=settings.n8n_publish_webhook_url,
                    status_webhook_url=settings.n8n_publish_status_webhook_url,
                    shared_secret=settings.n8n_publish_shared_secret,
                    timeout_seconds=settings.n8n_publish_timeout_seconds,
                )
            ),
        }
        if settings.tiktok_uploader_username:
            self.publishing_providers[TikTokRequestsUploaderProvider.name] = TikTokRequestsUploaderProvider(
                TikTokRequestsUploaderProfile(
                    repo_path=str(settings.tiktok_uploader_repo_path),
                    python_binary=settings.tiktok_uploader_python,
                    cli_path=settings.tiktok_uploader_cli_path,
                    username=settings.tiktok_uploader_username,
                    videos_dir=str(settings.tiktok_uploader_videos_dir) if settings.tiktok_uploader_videos_dir else None,
                    cookies_dir=str(settings.tiktok_uploader_cookies_dir) if settings.tiktok_uploader_cookies_dir else None,
                    timeout_seconds=settings.tiktok_uploader_timeout_seconds,
                )
            )
        if settings.enable_tiktok_browser_fallback:
            self.publishing_providers[TikTokBrowserFallbackPublishingProvider.name] = (
                TikTokBrowserFallbackPublishingProvider()
            )
        replicate_profile = ReplicateProfile(
            api_token=settings.replicate_api_token,
            base_url=settings.replicate_api_base_url,
            image_model=settings.replicate_image_model,
            video_model=settings.replicate_video_model,
            video_resolution=settings.replicate_video_resolution,
            voice_model=settings.replicate_voice_model,
            voice_name=settings.replicate_voice_name,
            timeout_seconds=settings.replicate_timeout_seconds,
            image_cost_usd=settings.replicate_image_cost_usd,
            video_cost_per_second_usd=settings.replicate_video_cost_per_second_usd,
            voice_cost_per_1k_chars_usd=settings.replicate_voice_cost_per_1k_chars_usd,
        )
        self.image_providers[ReplicateImageProvider.name] = ReplicateImageProvider(replicate_profile)
        self.animation_providers[ReplicateVideoProvider.name] = ReplicateVideoProvider(replicate_profile, settings)
        self.voice_providers[ReplicateVoiceProvider.name] = ReplicateVoiceProvider(
            replicate_profile,
            fallback_provider=self.voice_providers[SayVoiceProvider.name],
        )
        self.image_providers[HunyuanCharacterProvider.name] = HunyuanCharacterProvider(
            HunyuanCharacterProfile(
                binary_name=settings.hunyuan_binary_name,
                repo_path=str(settings.hunyuan_repo_path),
                entrypoint=settings.hunyuan_entrypoint,
                api_base_url=settings.hunyuan_api_base_url,
                api_host=settings.hunyuan_api_host,
                api_port=settings.hunyuan_api_port,
                model_path=settings.hunyuan_model_path,
                tex_model_path=settings.hunyuan_tex_model_path,
                device=settings.hunyuan_device,
                octree_resolution=settings.hunyuan_octree_resolution,
                num_inference_steps=settings.hunyuan_num_inference_steps,
                guidance_scale=settings.hunyuan_guidance_scale,
                request_timeout_seconds=settings.hunyuan_request_timeout_seconds,
                reference_images_dir=str(settings.hunyuan_reference_images_dir),
                max_reference_images=settings.hunyuan_max_reference_images,
                extra_args=(
                    "--repo-path",
                    str(settings.hunyuan_repo_path),
                    "--model-path",
                    settings.hunyuan_model_path,
                    "--model-subfolder",
                    settings.hunyuan_model_subfolder,
                    "--multiview-model-path",
                    settings.hunyuan_multiview_model_path,
                    "--multiview-model-subfolder",
                    settings.hunyuan_multiview_model_subfolder,
                    "--device",
                    settings.hunyuan_device,
                    "--octree-resolution",
                    str(settings.hunyuan_octree_resolution),
                    "--num-inference-steps",
                    str(settings.hunyuan_num_inference_steps),
                    "--num-chunks",
                    str(settings.hunyuan_num_chunks),
                    "--guidance-scale",
                    str(settings.hunyuan_guidance_scale),
                    "--seed",
                    str(settings.hunyuan_seed),
                ),
            )
        )
        self.blender_render_provider = BlenderRenderProvider(
            BlenderRenderProfile(
                binary_name=settings.blender_path,
                fps=settings.render_fps,
                resolution_width=settings.render_width,
                resolution_height=settings.render_height,
            )
        )

    def get_script_provider(self, name: str | None = None) -> ScriptGenerationProvider:
        return self.script_providers[name or self.settings.default_script_provider]

    def get_image_provider(self, name: str | None = None) -> ImageGenerationProvider:
        return self.image_providers[name or self.settings.default_image_provider]

    def get_animation_provider(self, name: str | None = None) -> AnimationProvider:
        return self.animation_providers[name or self.settings.default_animation_provider]

    def get_voice_provider(self, name: str | None = None) -> VoiceProvider:
        requested = name or self.settings.default_tts_provider
        if requested == SayVoiceProvider.name and shutil.which("say") is None:
            requested = StubVoiceProvider.name
        provider = self.voice_providers.get(requested)
        if provider is None:
            provider = self.voice_providers[StubVoiceProvider.name]
        return provider

    def get_lipsync_provider(self, name: str | None = None) -> LipSyncProvider:
        requested = name or self.settings.default_lipsync_provider
        if requested == CliLipSyncProvider.name and shutil.which(self.settings.rhubarb_path) is None:
            requested = StubLipSyncProvider.name
        provider = self.lipsync_providers.get(requested)
        if provider is None:
            provider = self.lipsync_providers[StubLipSyncProvider.name]
        return provider

    def get_subtitle_provider(self, name: str | None = None) -> SubtitleProvider:
        return self.subtitle_providers[name or self.settings.default_subtitle_provider]

    def get_music_provider(self, name: str | None = None) -> MusicSfxProvider:
        return self.music_providers[name or self.settings.default_music_provider]

    def get_publishing_provider(self, name: str | None = None) -> PublishingProvider:
        return self.publishing_providers[name or self.settings.default_publishing_provider]

    def get_blender_render_provider(self) -> BlenderRenderProvider:
        return self.blender_render_provider
