from __future__ import annotations

import hashlib
from collections import defaultdict

from app.assets.service import AssetService
from app.models.common import VisualMode, VisualStyle
from app.models.assets import (
    AnimationPreset,
    AssetBundle,
    CharacterAsset,
    CharacterRenderBinding,
    EpisodeAssetAssembly,
    MotionRenderBinding,
    SceneRenderBinding,
    SceneTemplate,
    ShotRenderBinding,
)
from app.models.episode import Episode


TOY_COLORWAYS: list[dict[str, list[float] | str]] = [
    {
        "name": "sunset-pop",
        "skin": [0.98, 0.86, 0.73, 1.0],
        "outfit": [0.95, 0.34, 0.54, 1.0],
        "accent": [0.98, 0.76, 0.18, 1.0],
        "hair": [0.17, 0.80, 0.63, 1.0],
        "shoe": [0.98, 0.66, 0.17, 1.0],
        "line": [0.20, 0.11, 0.17, 1.0],
        "shadow": [0.14, 0.08, 0.11, 1.0],
        "highlight": [1.00, 0.95, 0.82, 1.0],
        "eye": [0.19, 0.48, 0.83, 1.0],
        "blush": [0.98, 0.58, 0.62, 1.0],
        "lip": [0.87, 0.33, 0.48, 1.0],
    },
    {
        "name": "mint-lux",
        "skin": [0.97, 0.90, 0.80, 1.0],
        "outfit": [0.22, 0.78, 0.66, 1.0],
        "accent": [1.00, 0.84, 0.26, 1.0],
        "hair": [0.16, 0.26, 0.47, 1.0],
        "shoe": [0.95, 0.52, 0.64, 1.0],
        "line": [0.15, 0.19, 0.24, 1.0],
        "shadow": [0.10, 0.14, 0.17, 1.0],
        "highlight": [0.98, 0.98, 0.86, 1.0],
        "eye": [0.22, 0.56, 0.49, 1.0],
        "blush": [0.96, 0.66, 0.58, 1.0],
        "lip": [0.81, 0.36, 0.46, 1.0],
    },
    {
        "name": "violet-gold",
        "skin": [0.92, 0.78, 0.66, 1.0],
        "outfit": [0.48, 0.35, 0.86, 1.0],
        "accent": [0.98, 0.80, 0.25, 1.0],
        "hair": [0.19, 0.18, 0.24, 1.0],
        "shoe": [0.93, 0.44, 0.43, 1.0],
        "line": [0.18, 0.12, 0.21, 1.0],
        "shadow": [0.12, 0.08, 0.15, 1.0],
        "highlight": [1.00, 0.94, 0.76, 1.0],
        "eye": [0.30, 0.34, 0.74, 1.0],
        "blush": [0.92, 0.56, 0.58, 1.0],
        "lip": [0.74, 0.31, 0.42, 1.0],
    },
    {
        "name": "candy-cyan",
        "skin": [0.96, 0.83, 0.74, 1.0],
        "outfit": [0.21, 0.71, 0.93, 1.0],
        "accent": [1.00, 0.41, 0.68, 1.0],
        "hair": [0.18, 0.77, 0.53, 1.0],
        "shoe": [0.96, 0.78, 0.23, 1.0],
        "line": [0.16, 0.17, 0.25, 1.0],
        "shadow": [0.11, 0.10, 0.17, 1.0],
        "highlight": [0.98, 0.98, 0.90, 1.0],
        "eye": [0.15, 0.63, 0.84, 1.0],
        "blush": [0.98, 0.63, 0.70, 1.0],
        "lip": [0.88, 0.29, 0.55, 1.0],
    },
]

SCENE_COLOR_STORIES: list[dict[str, list[float] | str]] = [
    {
        "name": "pearl-stage",
        "backdrop_top": [0.99, 0.72, 0.84, 1.0],
        "backdrop_bottom": [0.99, 0.90, 0.94, 1.0],
        "floor": [0.99, 0.88, 0.93, 1.0],
        "rim": [1.00, 0.73, 0.32, 1.0],
        "fill": [0.81, 0.90, 1.00, 1.0],
        "ambient": [0.97, 0.83, 0.91, 1.0],
        "shadow": [0.43, 0.28, 0.35, 1.0],
        "surface": [0.97, 0.94, 0.96, 1.0],
        "accent": [0.96, 0.50, 0.68, 1.0],
        "accent_soft": [1.00, 0.82, 0.88, 1.0],
    },
    {
        "name": "luxury-neutral",
        "backdrop_top": [0.95, 0.86, 0.78, 1.0],
        "backdrop_bottom": [0.98, 0.94, 0.90, 1.0],
        "floor": [0.96, 0.93, 0.88, 1.0],
        "rim": [0.98, 0.68, 0.26, 1.0],
        "fill": [0.88, 0.92, 0.98, 1.0],
        "ambient": [0.93, 0.89, 0.83, 1.0],
        "shadow": [0.44, 0.37, 0.30, 1.0],
        "surface": [0.95, 0.91, 0.86, 1.0],
        "accent": [0.82, 0.53, 0.42, 1.0],
        "accent_soft": [0.97, 0.79, 0.72, 1.0],
    },
    {
        "name": "candy-studio",
        "backdrop_top": [0.90, 0.80, 0.99, 1.0],
        "backdrop_bottom": [0.97, 0.92, 0.99, 1.0],
        "floor": [0.96, 0.92, 0.98, 1.0],
        "rim": [0.98, 0.62, 0.88, 1.0],
        "fill": [0.77, 0.90, 1.00, 1.0],
        "ambient": [0.90, 0.83, 0.97, 1.0],
        "shadow": [0.38, 0.28, 0.51, 1.0],
        "surface": [0.94, 0.92, 0.98, 1.0],
        "accent": [0.43, 0.72, 0.98, 1.0],
        "accent_soft": [0.96, 0.75, 0.84, 1.0],
    },
    {
        "name": "midnight-plush",
        "backdrop_top": [0.19, 0.24, 0.48, 1.0],
        "backdrop_bottom": [0.91, 0.85, 0.97, 1.0],
        "floor": [0.93, 0.88, 0.97, 1.0],
        "rim": [0.98, 0.76, 0.36, 1.0],
        "fill": [0.74, 0.85, 1.00, 1.0],
        "ambient": [0.58, 0.61, 0.82, 1.0],
        "shadow": [0.11, 0.13, 0.22, 1.0],
        "surface": [0.96, 0.94, 0.98, 1.0],
        "accent": [0.98, 0.53, 0.67, 1.0],
        "accent_soft": [0.81, 0.89, 1.00, 1.0],
    },
]

COLLECTIBLE_TOY_STYLE_DIRECTIVES = [
    "premium_collectible_toy_grade",
    "rounded_large_readable_shapes",
    "high_contrast_mobile_silhouette",
    "glossy_material_finish",
    "expressive_face_with_big_eyes",
    "clean_color_blocking_without_branding",
]

HAIR_STYLE_BY_ARCHETYPE = {
    "overconfident star": "swoop",
    "polished manipulator": "sleek_bob",
    "smug corporate climber": "executive_wave",
    "chaotic wildcard": "spikes",
    "anxious genius": "soft_puff",
    "try-hard people pleaser": "rounded_flip",
}

ACCESSORY_BY_ARCHETYPE = {
    "overconfident star": "chain",
    "polished manipulator": "hoops",
    "smug corporate climber": "visor",
    "chaotic wildcard": "earrings",
    "anxious genius": "glasses",
    "try-hard people pleaser": "headset",
}

EXPRESSION_BY_ARCHETYPE = {
    "overconfident star": "smirk",
    "polished manipulator": "side_smile",
    "smug corporate climber": "raised_brow",
    "chaotic wildcard": "wild_grin",
    "anxious genius": "wide_eyes",
    "try-hard people pleaser": "soft_smile",
}

OUTFIT_SHAPE_BY_ARCHETYPE = {
    "overconfident star": "tailored_jacket",
    "polished manipulator": "dress",
    "smug corporate climber": "blazer",
    "chaotic wildcard": "streetwear",
    "anxious genius": "hoodie",
    "try-hard people pleaser": "cardigan",
}

EYE_STYLE_BY_ARCHETYPE = {
    "overconfident star": "almond",
    "polished manipulator": "glam",
    "smug corporate climber": "narrow",
    "chaotic wildcard": "wide_round",
    "anxious genius": "round",
    "try-hard people pleaser": "soft_round",
}

NOSE_STYLE_BY_ARCHETYPE = {
    "overconfident star": "button",
    "polished manipulator": "petite",
    "smug corporate climber": "wedge",
    "chaotic wildcard": "bubble",
    "anxious genius": "button",
    "try-hard people pleaser": "petite",
}


def _visual_mode_factor(visual_mode: VisualMode) -> float:
    return {
        VisualMode.CHEAP: 0.94,
        VisualMode.BALANCED: 1.0,
        VisualMode.PREMIUM: 1.08,
    }[visual_mode]


def _visual_style_profile(visual_style: VisualStyle) -> dict[str, float]:
    if visual_style == VisualStyle.TOY_PLASTIC:
        return {"exaggeration": 1.08, "gloss": 1.14, "contrast": 1.08, "roughness": 0.88}
    if visual_style == VisualStyle.SURREAL_MEME:
        return {"exaggeration": 1.12, "gloss": 1.0, "contrast": 1.14, "roughness": 0.95}
    if visual_style == VisualStyle.CINEMATIC_SEMI_REAL:
        return {"exaggeration": 0.94, "gloss": 0.86, "contrast": 0.96, "roughness": 1.08}
    return {"exaggeration": 1.0, "gloss": 1.0, "contrast": 1.0, "roughness": 1.0}


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


class AssetAssemblyService:
    def __init__(self, asset_service: AssetService) -> None:
        self.asset_service = asset_service

    def assemble_episode_assets(self, episode: Episode) -> EpisodeAssetAssembly:
        project_assets = self.asset_service.list_project_assets(episode.project_id)
        character_assets = project_assets["character_assets"]
        scene_templates = project_assets["scene_templates"]
        animation_presets = project_assets["animation_presets"]
        asset_bundles = project_assets["asset_bundles"]

        bundle = self._select_bundle(
            asset_bundles=asset_bundles,
            visual_pipeline=episode.visual_pipeline.value,
            visual_mode=episode.visual_mode.value,
        )
        selected_characters = self._select_character_assets(
            episode=episode,
            character_assets=character_assets,
            bundle=bundle,
        )
        scene_template = self._select_scene_template(
            scene_templates=scene_templates,
            format_type=episode.format_type,
        )
        animation_preset = self._select_animation_preset(animation_presets)

        dialogue_line_ids: dict[str, list[str]] = defaultdict(list)
        beat_ids_by_character: dict[str, list[str]] = defaultdict(list)
        for line in episode.dialogue:
            dialogue_line_ids[line.character_id].append(line.line_id)
            if line.beat_id:
                beat_ids_by_character[line.character_id].append(line.beat_id)

        selected_character_ids = {binding.metadata["character_id"] for binding in selected_characters if binding.metadata.get("character_id")}
        shot_bindings: list[ShotRenderBinding] = []
        character_asset_by_character_id = {
            binding.metadata.get("character_id"): binding.character_asset_id
            for binding in selected_characters
            if binding.metadata.get("character_id")
        }
        dialogue_by_beat = {line.beat_id: line for line in episode.dialogue if line.beat_id}
        shot_ids_by_character: dict[str, list[str]] = defaultdict(list)
        for shot in episode.shot_plan:
            dialogue_line = dialogue_by_beat.get(shot.beat_id)
            speaker_character_id = dialogue_line.character_id if dialogue_line else None
            if speaker_character_id:
                shot_ids_by_character[speaker_character_id].append(shot.shot_id)
            shot_bindings.append(
                ShotRenderBinding(
                    shot_id=shot.shot_id,
                    order=shot.order,
                    beat_id=shot.beat_id,
                    camera=shot.camera,
                    setting=shot.setting,
                    duration_seconds=shot.estimated_duration_seconds,
                    caption=shot.subtitle_text,
                    speaker_character_id=speaker_character_id,
                    speaker_asset_id=character_asset_by_character_id.get(speaker_character_id),
                    animation_notes=shot.animation_notes,
                    metadata={"visual_style": shot.visual_style.value},
                )
            )

        character_bindings: list[CharacterRenderBinding] = []
        for asset in selected_characters:
            character_id = asset.metadata.get("character_id")
            role = "primary" if character_id in episode.character_ids[:1] else "supporting"
            visual_profile = self._build_visual_profile(asset, role, episode.visual_mode, episode.visual_style)
            character_bindings.append(
                CharacterRenderBinding(
                    character_asset_id=asset.character_asset_id,
                    character_id=character_id if isinstance(character_id, str) else None,
                    name=asset.name,
                    social_role=asset.social_role,
                    archetype=asset.archetype,
                    voice_style=asset.voice_style,
                    speech_style=asset.speech_style,
                    role_in_episode=role,
                    visual_design_rules=asset.visual_design_rules,
                    recurring_conflict_triggers=asset.recurring_conflict_triggers,
                    dialogue_line_ids=dialogue_line_ids.get(character_id, []),
                    beat_ids=beat_ids_by_character.get(character_id, []),
                    shot_ids=shot_ids_by_character.get(character_id, []),
                    lip_sync_mode=animation_preset.lip_sync_mode if animation_preset else "basic_visemes",
                    reference_paths=asset.reference_paths,
                    metadata={
                        **asset.metadata,
                        "selected_from_bundle": bool(bundle and asset.character_asset_id in bundle.character_asset_ids),
                        "visual_profile": visual_profile,
                    },
                )
            )

        return EpisodeAssetAssembly(
            project_id=episode.project_id,
            episode_id=episode.episode_id,
            visual_pipeline=episode.visual_pipeline,
            visual_mode=episode.visual_mode,
            visual_style=episode.visual_style,
            bundle_id=bundle.bundle_id if bundle else None,
            characters=character_bindings,
            scene=(
                SceneRenderBinding(
                    scene_template_id=scene_template.scene_template_id,
                    name=scene_template.name,
                    environment_type=scene_template.environment_type,
                    set_description=scene_template.set_description,
                    format_type=episode.format_type,
                    camera_rules=scene_template.camera_rules,
                    lighting_rules=scene_template.lighting_rules,
                    props=scene_template.props,
                    reusable_character_count=scene_template.reusable_character_count,
                    metadata={
                        **scene_template.metadata,
                        "visual_profile": self._build_scene_visual_profile(scene_template, episode.visual_mode, episode.visual_style),
                    },
                )
                if scene_template
                else None
            ),
            motion=(
                MotionRenderBinding(
                    animation_preset_id=animation_preset.animation_preset_id,
                    name=animation_preset.name,
                    motion_style=animation_preset.motion_style,
                    camera_moves=animation_preset.camera_moves,
                    expression_rules=animation_preset.expression_rules,
                    reaction_beats=animation_preset.reaction_beats,
                    transition_rules=animation_preset.transition_rules,
                    lip_sync_mode=animation_preset.lip_sync_mode,
                    duration_band=animation_preset.duration_band,
                    metadata={
                        **animation_preset.metadata,
                        "visual_profile": self._build_motion_visual_profile(animation_preset, episode.visual_mode, episode.visual_style),
                    },
                )
                if animation_preset
                else None
            ),
            shots=shot_bindings,
            notes=[
                f"Selected {len(character_bindings)} reusable character assets for this episode.",
                f"Scene template matched format type '{episode.format_type}'.",
                "Assembly package prepared for Blender and future premium render paths.",
            ],
            metadata={
                "selected_character_ids": sorted(selected_character_ids),
                "has_scene_template": scene_template is not None,
                "has_animation_preset": animation_preset is not None,
            },
        )

    def _select_bundle(
        self,
        *,
        asset_bundles: list[AssetBundle],
        visual_pipeline: str,
        visual_mode: str,
    ) -> AssetBundle | None:
        if not asset_bundles:
            return None
        for bundle in asset_bundles:
            pipelines = {pipeline.value for pipeline in bundle.visual_pipelines}
            modes = {mode.value for mode in bundle.visual_modes}
            if visual_pipeline in pipelines and visual_mode in modes:
                return bundle
        return asset_bundles[0]

    def _select_character_assets(
        self,
        *,
        episode: Episode,
        character_assets: list[CharacterAsset],
        bundle: AssetBundle | None,
    ) -> list[CharacterAsset]:
        if not character_assets:
            return []

        by_character_id = {
            str(asset.metadata.get("character_id")): asset
            for asset in character_assets
            if asset.metadata.get("character_id")
        }
        selected: list[CharacterAsset] = []
        for character_id in episode.character_ids:
            asset = by_character_id.get(character_id)
            if asset:
                selected.append(asset)

        if bundle:
            bundle_assets = [asset for asset in character_assets if asset.character_asset_id in bundle.character_asset_ids]
            for asset in bundle_assets:
                if asset not in selected:
                    selected.append(asset)

        if not selected:
            selected = character_assets[: max(len(episode.character_ids), 1)]
        return selected

    def _select_scene_template(
        self,
        *,
        scene_templates: list[SceneTemplate],
        format_type: str,
    ) -> SceneTemplate | None:
        if not scene_templates:
            return None
        for template in scene_templates:
            if format_type in template.format_types:
                return template
        return scene_templates[0]

    def _select_animation_preset(self, animation_presets: list[AnimationPreset]) -> AnimationPreset | None:
        if not animation_presets:
            return None
        return animation_presets[0]

    def _build_visual_profile(
        self,
        asset: CharacterAsset,
        role: str,
        visual_mode: VisualMode,
        visual_style: VisualStyle,
    ) -> dict[str, object]:
        seed = int(hashlib.sha256(f"{asset.name}:{asset.archetype}".encode("utf-8")).hexdigest()[:8], 16)
        colorway = TOY_COLORWAYS[seed % len(TOY_COLORWAYS)]
        archetype = asset.archetype.lower()
        style_profile = _visual_style_profile(visual_style)
        mode_factor = _visual_mode_factor(visual_mode)
        role_factor = 1.06 if role == "primary" else 0.96
        exaggeration = style_profile["exaggeration"] * mode_factor * role_factor

        body_height = round(_clamp((1.16 if role == "primary" else 1.06) * (0.98 + 0.02 * mode_factor), 0.94, 1.28), 3)
        body_width = round(_clamp((0.80 if "corporate" not in archetype else 0.74) * (0.98 if role == "supporting" else 1.0), 0.68, 0.88), 3)
        head_scale = round(_clamp((1.10 if role == "primary" else 1.02) * exaggeration, 0.92, 1.28), 3)
        shoulder_width = round(_clamp((0.88 if role == "primary" else 0.82) * exaggeration, 0.72, 1.04), 3)
        leg_length = round(_clamp((0.90 if "genius" in archetype else 0.96) * (0.98 + 0.02 * mode_factor), 0.76, 1.04), 3)
        hair_volume = round(_clamp((0.95 if "sleek" in archetype else 1.04) * exaggeration, 0.82, 1.18), 3)
        eye_scale = round(_clamp((1.28 if role == "primary" else 1.16) * exaggeration, 1.08, 1.42), 3)
        eye_spacing = round(_clamp((0.18 if role == "primary" else 0.16) * exaggeration, 0.12, 0.24), 3)
        smile_depth = round(_clamp((0.22 if "wild" in archetype else 0.17) * style_profile["gloss"], 0.11, 0.28), 3)
        brow_tilt = round(_clamp((0.28 if "smug" in archetype else 0.16) * style_profile["contrast"], 0.08, 0.36), 3)
        cheek_roundness = round(_clamp((0.24 if role == "primary" else 0.20) * exaggeration, 0.14, 0.34), 3)
        mouth_width = round(_clamp((0.28 if "star" in archetype else 0.24) * mode_factor, 0.18, 0.34), 3)
        skin_roughness = round(_clamp(0.33 * style_profile["roughness"] / mode_factor, 0.20, 0.44), 3)
        outfit_roughness = round(_clamp(0.14 * style_profile["roughness"] / mode_factor, 0.08, 0.24), 3)
        accent_roughness = round(_clamp(0.10 * style_profile["roughness"] / mode_factor, 0.05, 0.18), 3)
        shoe_roughness = round(_clamp(0.16 * style_profile["roughness"] / mode_factor, 0.08, 0.22), 3)

        return {
            "palette": {
                "skin": colorway["skin"],
                "outfit": colorway["outfit"],
                "accent": colorway["accent"],
                "hair": colorway["hair"],
                "shoe": colorway["shoe"],
                "line": colorway["line"],
                "shadow": colorway["shadow"],
                "highlight": colorway["highlight"],
                "eye": colorway["eye"],
                "blush": colorway["blush"],
                "lip": colorway["lip"],
            },
            "silhouette": {
                "body_height": body_height,
                "body_width": body_width,
                "head_scale": head_scale,
                "head_roundness": 1.18 if "wild" in archetype else 1.0,
                "shoulder_width": shoulder_width,
                "leg_length": leg_length,
                "arm_length": 0.94 if "corporate" in archetype else 1.05,
                "hair_style": HAIR_STYLE_BY_ARCHETYPE.get(archetype, "swoop"),
                "hair_volume": hair_volume,
                "accessory": ACCESSORY_BY_ARCHETYPE.get(archetype, "chain"),
                "outfit_shape": OUTFIT_SHAPE_BY_ARCHETYPE.get(archetype, "tailored_jacket"),
                "outline_bias": round(_clamp(0.16 * style_profile["contrast"], 0.10, 0.24), 3),
                "read_distance": "mobile_first",
            },
            "face": {
                "expression": EXPRESSION_BY_ARCHETYPE.get(archetype, "soft_smile"),
                "eye_scale": eye_scale,
                "eye_spacing": eye_spacing,
                "eye_style": EYE_STYLE_BY_ARCHETYPE.get(archetype, "soft_round"),
                "nose_style": NOSE_STYLE_BY_ARCHETYPE.get(archetype, "button"),
                "smile_depth": smile_depth,
                "brow_tilt": brow_tilt,
                "cheek_scale": 1.08 if role == "primary" else 1.0,
                "cheek_roundness": cheek_roundness,
                "mouth_width": mouth_width,
                "eyelid_weight": 0.16 if "anxious" in archetype else 0.12,
                "expression_read": "big-eyed toy-grade performance",
            },
            "pose": {
                "arm_spread": round(_clamp((0.46 if role == "primary" else 0.34) * mode_factor, 0.28, 0.58), 3),
                "stance_width": round(_clamp((0.72 if role == "primary" else 0.60) * (0.96 if "corporate" in archetype else 1.0), 0.46, 0.82), 3),
                "head_tilt": round(_clamp((0.13 if "chaotic" in archetype else 0.06) * style_profile["exaggeration"], 0.02, 0.16), 3),
                "lean": round(_clamp((0.08 if "star" in archetype else 0.03) * mode_factor, 0.0, 0.12), 3),
                "hip_shift": 0.08 if "manipulator" in archetype else 0.0,
                "chest_lift": 0.10 if role == "primary" else 0.06,
                "hand_energy": 0.78 if "wild" in archetype else 0.62,
            },
            "materials": {
                "skin_roughness": skin_roughness,
                "outfit_roughness": outfit_roughness,
                "accent_roughness": accent_roughness,
                "shoe_roughness": shoe_roughness,
                "coat_strength": 0.28,
                "skin_subsurface": round(_clamp(0.14 * style_profile["gloss"], 0.06, 0.20), 3),
                "clearcoat": round(_clamp(0.18 * style_profile["gloss"], 0.08, 0.26), 3),
                "specular": round(_clamp(0.62 * style_profile["gloss"], 0.48, 0.76), 3),
                "metallic": 0.04 if "corporate" not in archetype else 0.06,
                "edge_highlight": round(_clamp(0.36 * style_profile["contrast"], 0.24, 0.48), 3),
                "finish": "collectible_toy_grade_gloss",
            },
            "style_directives": COLLECTIBLE_TOY_STYLE_DIRECTIVES,
            "render_target": {
                "visual_mode": visual_mode.value,
                "visual_style": visual_style.value,
                "premium_intent": True,
                "status_read": "high",
            },
        }

    def _build_scene_visual_profile(
        self,
        scene_template: SceneTemplate,
        visual_mode: VisualMode,
        visual_style: VisualStyle,
    ) -> dict[str, object]:
        seed = int(hashlib.sha256(f"{scene_template.environment_type}:{scene_template.name}".encode("utf-8")).hexdigest()[:8], 16)
        scene_story = SCENE_COLOR_STORIES[seed % len(SCENE_COLOR_STORIES)]
        mode_factor = _visual_mode_factor(visual_mode)
        style_profile = _visual_style_profile(visual_style)
        return {
            "backdrop_color_top": scene_story["backdrop_top"],
            "backdrop_color_bottom": scene_story["backdrop_bottom"],
            "floor_color": scene_story["floor"],
            "rim_light_color": scene_story["rim"],
            "fill_light_color": scene_story["fill"],
            "ambient_color": scene_story["ambient"],
            "shadow_color": scene_story["shadow"],
            "surface_color": scene_story["surface"],
            "accent_color": scene_story["accent"],
            "accent_soft_color": scene_story["accent_soft"],
            "set_gloss": round(_clamp(0.18 * style_profile["gloss"] * mode_factor, 0.12, 0.26), 3),
            "panel_reflectance": round(_clamp(0.20 * style_profile["gloss"], 0.12, 0.30), 3),
            "shadow_softness": round(_clamp(0.55 if visual_style == VisualStyle.CINEMATIC_SEMI_REAL else 0.66, 0.40, 0.72), 3),
            "camera_distance": round(_clamp(5.9 if visual_mode != VisualMode.CHEAP else 5.4, 5.1, 6.4), 3),
            "focus_height": 2.25,
            "camera_lens": 64,
            "exposure": -0.55,
            "toy_grade_lighting": True,
            "environment_type": scene_template.environment_type,
            "style_directives": [
                "premium_collectible_toy_grade",
                "glossy_luxury_lighting",
                "warm_rim_with_soft_fill",
                "clean_stage_separation",
                "mobile_first_background_read",
            ],
            "render_target": {
                "visual_mode": visual_mode.value,
                "visual_style": visual_style.value,
                "surface_finish": "glossy_studio_plush",
            },
        }

    def _build_motion_visual_profile(
        self,
        animation_preset: AnimationPreset,
        visual_mode: VisualMode,
        visual_style: VisualStyle,
    ) -> dict[str, object]:
        mode_factor = _visual_mode_factor(visual_mode)
        style_profile = _visual_style_profile(visual_style)
        return {
            "camera_push_strength": round(_clamp(0.54 * mode_factor * style_profile["exaggeration"], 0.42, 0.72), 3),
            "speaker_pop": round(_clamp(0.18 * style_profile["exaggeration"], 0.12, 0.26), 3),
            "idle_bob": round(_clamp(0.04 * style_profile["contrast"], 0.02, 0.07), 3),
            "reaction_tilt": round(_clamp(0.11 * style_profile["exaggeration"], 0.07, 0.18), 3),
            "caption_safe_margin": 0.12,
            "hold_on_face_frames": 12 if visual_mode == VisualMode.PREMIUM else 10,
            "comedic_pause_frames": 8 if visual_mode != VisualMode.CHEAP else 6,
            "gesture_amplitude": round(_clamp(0.62 * mode_factor * style_profile["exaggeration"], 0.48, 0.82), 3),
            "cut_energy": round(_clamp(0.84 if visual_style != VisualStyle.CINEMATIC_SEMI_REAL else 0.76, 0.68, 0.90), 3),
            "eye_contact_bias": round(_clamp(0.82 if visual_mode != VisualMode.CHEAP else 0.76, 0.70, 0.90), 3),
            "motion_style": animation_preset.motion_style,
            "lip_sync_mode": animation_preset.lip_sync_mode,
            "duration_band": animation_preset.duration_band,
            "performance_notes": [
                "hold the reaction on the eyes before the joke lands",
                "prefer compact toy-like motion beats over broad realism",
                "cut on status shifts to preserve mobile readability",
            ],
            "style_directives": [
                "premium_collectible_toy_grade",
                "readable_reaction_first",
                "status_shift_before_cut",
                "animated_silhouette_over_realism",
            ],
            "render_target": {
                "visual_mode": visual_mode.value,
                "visual_style": visual_style.value,
                "motion_language": "snappy_status_comedy",
            },
        }
