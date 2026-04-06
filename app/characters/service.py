from __future__ import annotations

from pathlib import Path
from typing import Any

from app.models.assets import AssetOrigin, AssetQualityTier, CharacterAsset
from app.models.common import ContentMode, VisualMode, VisualStyle
from app.models.project import CanonCharacter, ContentProject
from app.models.show import Character
from app.projects.service import ProjectService
from app.providers.registry import ProviderRegistry
from app.storage.repositories import CharacterAssetRepository


class CharacterStudioService:
    def __init__(
        self,
        project_service: ProjectService,
        character_repository: CharacterAssetRepository,
        provider_registry: ProviderRegistry,
        output_dir: Path,
    ) -> None:
        self.project_service = project_service
        self.character_repository = character_repository
        self.provider_registry = provider_registry
        self.output_dir = output_dir

    def generate_character_set(
        self,
        project: ContentProject,
        *,
        count: int,
        style_note: str | None = None,
    ) -> dict[str, Any]:
        script_provider = self.provider_registry.get_script_provider()
        image_provider = self.provider_registry.get_image_provider(project.provider_preferences.image_provider_name)
        desired_count = max(2, min(count, 6))
        blueprints = script_provider.generate_character_blueprints(
            project,
            count=desired_count,
            context={
                "style_note": style_note,
                "existing_names": [character.name for character in project.active_characters],
                "recipe_family": project.recipe_family.value,
            },
        )
        if not blueprints:
            raise ValueError("No character blueprints were generated from the current brief.")

        characters = [self._build_character(index, blueprint) for index, blueprint in enumerate(blueprints, start=1)]
        project = self._apply_characters_to_project(project, characters, style_note=style_note)
        self.project_service.save_project(project)

        self._delete_existing_character_assets(project.project_id)
        visual_style = self._preferred_visual_style(project)
        render_dir = self.output_dir / "character_generation" / project.project_id
        render_dir.mkdir(parents=True, exist_ok=True)

        saved_assets: list[CharacterAsset] = []
        for character in characters:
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
                relationship_notes=[relationship.public_dynamic for relationship in character.relationships],
                asset_origin=AssetOrigin.GENERATED,
                quality_tier=AssetQualityTier.TEST,
                visual_style=visual_style,
                visual_mode=VisualMode.BALANCED,
                content_modes=[project.content_mode],
                tags=["generated-cast", "constant-character"],
                notes=["Generated from the project brief before plot ideation."],
                metadata={
                    "character_id": character.character_id,
                    "generator": image_provider.name,
                    "generation_step": "character_studio",
                },
            )
            generation = image_provider.generate_character_asset(character, visual_style.value, str(render_dir))
            generated_path = str(generation.get("path") or "").strip()
            if generated_path:
                asset.reference_paths = [generated_path]
                asset.metadata["generated_image_path"] = generated_path
            asset.metadata["generator_model"] = (
                getattr(getattr(image_provider, "profile", None), "image_model", None)
                or generation.get("model")
            )
            asset.metadata["generator_payload"] = generation.get("metadata") or generation
            saved_assets.append(self.character_repository.save(asset))

        return {
            "project_id": project.project_id,
            "project": project,
            "script_provider": script_provider.name,
            "image_provider": image_provider.name,
            "image_model": getattr(getattr(image_provider, "profile", None), "image_model", None),
            "character_assets": saved_assets,
        }

    def _delete_existing_character_assets(self, project_id: str) -> None:
        for asset in self.character_repository.list():
            if asset.project_id == project_id:
                self.character_repository.delete(asset.character_asset_id)

    def _build_character(self, index: int, blueprint: dict[str, Any]) -> Character:
        return Character(
            name=str(blueprint.get("name") or f"Character {index}").strip(),
            inspiration_source=str(blueprint.get("inspiration_source") or "brief-led original").strip(),
            social_role=str(blueprint.get("social_role") or "lead cast member").strip(),
            archetype=str(blueprint.get("archetype") or "social wildcard").strip(),
            flaws=[str(item).strip() for item in blueprint.get("flaws", []) if str(item).strip()],
            strengths=[str(item).strip() for item in blueprint.get("strengths", []) if str(item).strip()],
            insecurities=[str(item).strip() for item in blueprint.get("insecurities", []) if str(item).strip()],
            speech_style=str(blueprint.get("speech_style") or "clear, reactive short-form delivery").strip(),
            voice_style=str(blueprint.get("voice_style") or "distinct creator-friendly cadence").strip(),
            visual_design_rules=[str(item).strip() for item in blueprint.get("visual_design_rules", []) if str(item).strip()],
            recurring_conflict_triggers=[
                str(item).strip()
                for item in blueprint.get("recurring_conflict_triggers", [])
                if str(item).strip()
            ],
        )

    def _apply_characters_to_project(
        self,
        project: ContentProject,
        characters: list[Character],
        *,
        style_note: str | None,
    ) -> ContentProject:
        if project.show_bible:
            project.config.show_bible.cast = characters
            if style_note:
                project.config.show_bible.notes = list(dict.fromkeys([*project.config.show_bible.notes, style_note.strip()]))
        else:
            project.recipe_profile.model_defaults["generated_cast"] = [
                character.model_dump(mode="json", exclude_none=True) for character in characters
            ]
        project.canon_pack.characters = [
            CanonCharacter(
                character_id=character.character_id,
                character_name=character.name,
                silhouette_notes=character.visual_design_rules[:2],
                styling_notes=[character.archetype, character.social_role, *character.visual_design_rules[:2]],
                identity_reference_key=character.character_id,
                voice_key=f"{character.character_id}_voice",
            )
            for character in characters
        ]
        if style_note:
            project.recipe_profile.notes.append(f"Character direction: {style_note.strip()}")
        project.notes.append("Character set regenerated from the brief before plot ideation.")
        return project

    def _preferred_visual_style(self, project: ContentProject) -> VisualStyle:
        if project.show_bible and project.show_bible.allowed_visual_styles:
            return project.show_bible.allowed_visual_styles[0]
        if project.content_mode == ContentMode.MEME_SKETCH:
            return VisualStyle.SURREAL_MEME
        return VisualStyle.GLOSSY_STYLIZED
