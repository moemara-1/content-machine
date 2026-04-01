from __future__ import annotations

from collections import Counter

from app.models.assets import (
    AnimationPreset,
    AssetBundle,
    AssetBundleType,
    AssetOrigin,
    AssetQualityTier,
    AssetRegistrySummary,
    CharacterAsset,
    HeroCharacterAssetBlueprint,
    SceneTemplate,
)
from app.models.common import ContentMode, VisualMode, VisualStyle
from app.models.project import ContentProject
from app.storage.repositories import (
    AnimationPresetRepository,
    AssetBundleRepository,
    CharacterAssetRepository,
    SceneTemplateRepository,
)


class AssetService:
    def __init__(
        self,
        character_repository: CharacterAssetRepository,
        scene_repository: SceneTemplateRepository,
        animation_repository: AnimationPresetRepository,
        bundle_repository: AssetBundleRepository,
    ) -> None:
        self.character_repository = character_repository
        self.scene_repository = scene_repository
        self.animation_repository = animation_repository
        self.bundle_repository = bundle_repository

    def bootstrap_project_assets(self, project: ContentProject, *, force: bool = False) -> dict[str, object]:
        existing = self.list_project_assets(project.project_id)
        if not force and any(existing[key] for key in ("character_assets", "scene_templates", "animation_presets", "asset_bundles")):
            return {
                "project_id": project.project_id,
                "created": False,
                "summary": self.summarize_project_assets(project.project_id),
                **existing,
            }

        character_assets = self._ensure_character_assets(project)
        scene_templates = self._ensure_scene_templates(project)
        animation_presets = self._ensure_animation_presets(project)
        bundle = self._ensure_asset_bundle(project, character_assets, scene_templates, animation_presets)
        return {
            "project_id": project.project_id,
            "created": True,
            "summary": self.summarize_project_assets(project.project_id),
            "character_assets": character_assets,
            "scene_templates": scene_templates,
            "animation_presets": animation_presets,
            "asset_bundles": [bundle],
        }

    def bootstrap_hero_character_asset(
        self,
        project: ContentProject,
        blueprint: HeroCharacterAssetBlueprint,
        *,
        force: bool = False,
    ) -> dict[str, object]:
        existing = next(
            (
                asset
                for asset in self.character_repository.list()
                if asset.project_id == project.project_id and asset.metadata.get("hero_key") == blueprint.hero_key
            ),
            None,
        )
        if existing and not force:
            return {
                "project_id": project.project_id,
                "created": False,
                "hero_character_asset": existing,
            }

        character_asset = blueprint.build_character_asset(
            project.project_id,
            character_asset_id=existing.character_asset_id if existing else None,
        )
        saved_asset = self.character_repository.save(character_asset)
        return {
            "project_id": project.project_id,
            "created": existing is None,
            "hero_character_asset": saved_asset,
        }

    def list_project_assets(self, project_id: str) -> dict[str, list[object]]:
        return {
            "character_assets": [asset for asset in self.character_repository.list() if asset.project_id == project_id],
            "scene_templates": [asset for asset in self.scene_repository.list() if asset.project_id == project_id],
            "animation_presets": [asset for asset in self.animation_repository.list() if asset.project_id == project_id],
            "asset_bundles": [asset for asset in self.bundle_repository.list() if asset.project_id == project_id],
        }

    def summarize_project_assets(self, project_id: str) -> AssetRegistrySummary:
        assets = self.list_project_assets(project_id)
        quality_counts: Counter[AssetQualityTier] = Counter()
        origin_counts: Counter[AssetOrigin] = Counter()
        for collection_name in ("character_assets", "scene_templates", "animation_presets", "asset_bundles"):
            for asset in assets[collection_name]:
                quality_counts[asset.quality_tier] += 1
                origin_counts[asset.asset_origin] += 1
        return AssetRegistrySummary(
            project_id=project_id,
            character_asset_count=len(assets["character_assets"]),
            scene_template_count=len(assets["scene_templates"]),
            animation_preset_count=len(assets["animation_presets"]),
            bundle_count=len(assets["asset_bundles"]),
            quality_tiers=dict(quality_counts),
            asset_origins=dict(origin_counts),
        )

    def _ensure_character_assets(self, project: ContentProject) -> list[CharacterAsset]:
        existing = {asset.name: asset for asset in self.character_repository.list() if asset.project_id == project.project_id}
        created: list[CharacterAsset] = []
        if project.show_bible:
            for character in project.show_bible.cast:
                asset = existing.get(character.name)
                if asset:
                    created.append(asset)
                    continue
                asset = CharacterAsset(
                    project_id=project.project_id,
                    name=character.name,
                    inspiration_source=character.inspiration_source,
                    social_role=character.social_role,
                    archetype=character.archetype,
                    flaws=character.flaws,
                    strengths=character.strengths,
                    insecurities=character.insecurities,
                    speech_style=character.speech_style,
                    voice_style=character.voice_style,
                    visual_design_rules=character.visual_design_rules,
                    recurring_conflict_triggers=character.recurring_conflict_triggers,
                    relationship_notes=[
                        f"{relationship.target_character_id}: {relationship.public_dynamic}"
                        for relationship in character.relationships
                    ],
                    asset_origin=AssetOrigin.HYBRID,
                    quality_tier=AssetQualityTier.TEST,
                    visual_style=project.show_bible.allowed_visual_styles[0],
                    visual_mode=VisualMode.BALANCED,
                    content_modes=[project.content_mode],
                    tags=["bootstrap", "hero-cast"],
                    notes=["Bootstrapped from the project show bible for reusable render assets."],
                    metadata={
                        "character_id": character.character_id,
                        "voice_style": character.voice_style,
                        "asset_goal": "lock reusable hero character before premium generation",
                    },
                )
                created.append(self.character_repository.save(asset))
        else:
            fallback_asset = CharacterAsset(
                project_id=project.project_id,
                name=project.name,
                inspiration_source="project persona bootstrap",
                social_role="primary content voice",
                archetype="project anchor",
                speech_style="clear and direct",
                voice_style="neutral but expressive",
                asset_origin=AssetOrigin.GENERATED,
                quality_tier=AssetQualityTier.TEST,
                visual_mode=VisualMode.BALANCED,
                content_modes=[project.content_mode],
                tags=["bootstrap"],
                notes=["Fallback asset created for non-fiction project bootstrap."],
                metadata={"content_mode": project.content_mode.value},
            )
            created.append(self.character_repository.save(fallback_asset))
        return created

    def _ensure_scene_templates(self, project: ContentProject) -> list[SceneTemplate]:
        existing = [asset for asset in self.scene_repository.list() if asset.project_id == project.project_id]
        if existing:
            return existing

        scene_templates: list[SceneTemplate] = []
        recurring_settings = project.show_bible.recurring_settings if project.show_bible else [project.name]
        format_types = [wrapper.format_type.value for wrapper in project.show_bible.format_wrappers] if project.show_bible else []
        for index, setting in enumerate(recurring_settings[:3], start=1):
            template = SceneTemplate(
                project_id=project.project_id,
                name=f"{project.name} Scene {index}",
                format_types=format_types,
                environment_type=setting,
                set_description=f"Reusable vertical-video scene template for {setting}.",
                camera_rules=["favor mobile-readable framing", "reserve wide views for reversals"],
                lighting_rules=["keep faces separated from background", "preserve clean subtitle contrast"],
                props=["reusable anchors", "mobile-friendly silhouette props"],
                reusable_character_count=max(len(project.show_bible.cast), 1) if project.show_bible else 1,
                asset_origin=AssetOrigin.GENERATED,
                quality_tier=AssetQualityTier.TEST,
                visual_styles=project.show_bible.allowed_visual_styles if project.show_bible else [VisualStyle.GLOSSY_STYLIZED],
                visual_pipelines=[project.default_visual_pipeline.pipeline_type],
                content_modes=[project.content_mode],
                tags=["bootstrap", "scene-template"],
                notes=["Cheap-stack reusable scene template for future Blender or compositing pipelines."],
                metadata={"provider_profile": project.default_visual_pipeline.provider_profile},
            )
            scene_templates.append(self.scene_repository.save(template))
        return scene_templates

    def _ensure_animation_presets(self, project: ContentProject) -> list[AnimationPreset]:
        existing = [asset for asset in self.animation_repository.list() if asset.project_id == project.project_id]
        if existing:
            return existing
        preset = AnimationPreset(
            project_id=project.project_id,
            name=f"{project.name} Starter Motion Pack",
            motion_style="cheap-but-readable social-performance beats",
            camera_moves=project.default_visual_pipeline.render_strategy,
            expression_rules=[
                "favor readable reaction poses",
                "hold the comedic turn for one extra beat",
                "optimize every motion for mobile clarity",
            ],
            reaction_beats=["confident start", "status slip", "awkward reaction", "cta hold"],
            transition_rules=["cut on status shift", "carry captions cleanly across segments"],
            lip_sync_mode="basic_visemes",
            duration_band="short_story",
            asset_origin=AssetOrigin.GENERATED,
            quality_tier=AssetQualityTier.TEST,
            supported_pipelines=[project.default_visual_pipeline.pipeline_type],
            supported_modes=[project.content_mode],
            tags=["bootstrap", "motion-pack"],
            notes=["Starter animation preset for the cheapest reusable stack."],
            metadata={"render_strategy": project.default_visual_pipeline.render_strategy},
        )
        return [self.animation_repository.save(preset)]

    def _ensure_asset_bundle(
        self,
        project: ContentProject,
        character_assets: list[CharacterAsset],
        scene_templates: list[SceneTemplate],
        animation_presets: list[AnimationPreset],
    ) -> AssetBundle:
        existing = next((asset for asset in self.bundle_repository.list() if asset.project_id == project.project_id), None)
        if existing:
            return existing
        bundle = AssetBundle(
            project_id=project.project_id,
            name=f"{project.name} Free Stack Starter Bundle",
            bundle_type=AssetBundleType.COMPLETE_PRESET,
            content_modes=[project.content_mode],
            visual_styles=[asset.visual_style for asset in character_assets if hasattr(asset, "visual_style")][:1],
            visual_pipelines=[project.default_visual_pipeline.pipeline_type],
            visual_modes=[VisualMode.CHEAP, VisualMode.BALANCED],
            character_asset_ids=[asset.character_asset_id for asset in character_assets],
            scene_template_ids=[asset.scene_template_id for asset in scene_templates],
            animation_preset_ids=[asset.animation_preset_id for asset in animation_presets],
            asset_origin=AssetOrigin.HYBRID,
            quality_tier=AssetQualityTier.TEST,
            notes=["Bootstrapped reusable asset bundle for the free production stack."],
            tags=["bootstrap", "starter-bundle"],
            metadata={"provider_profile": project.default_visual_pipeline.provider_profile},
        )
        return self.bundle_repository.save(bundle)
