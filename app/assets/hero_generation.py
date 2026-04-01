from __future__ import annotations

from dataclasses import replace
import shutil
from pathlib import Path

from app.assets.mesh_postprocess import postprocess_mesh
from app.assets.mesh_preview import render_mesh_preview
from app.assets.service import AssetService
from app.config.settings import Settings
from app.models.assets import (
    HeroCastGenerationRun,
    HeroCastGenerationPlan,
    HeroGenerationResult,
    HeroGenerationSpec,
    HeroReferenceImageKind,
    ImportedReferenceImage,
)
from app.models.project import ContentProject
from app.providers.hunyuan_character import (
    HunyuanCharacterProfile,
    HunyuanCharacterProvider,
    build_hunyuan_api_server_command,
    build_hunyuan_character_payload,
)
from app.providers.registry import ProviderRegistry


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
DIRECT_REFERENCE_KINDS = {
    HeroReferenceImageKind.FACE_CLOSEUP,
    HeroReferenceImageKind.FULL_BODY,
}
GENERATION_REFERENCE_HINTS = (
    "front",
    "left",
    "right",
    "back",
    "side",
    "threequarter",
    "3q",
    "34",
    "full",
    "body",
    "pose",
    "face",
    "head",
    "portrait",
    "closeup",
)


def _guess_reference_kind(path: Path) -> HeroReferenceImageKind:
    name = path.stem.lower()
    if any(token in name for token in ("face", "head", "portrait", "closeup")):
        return HeroReferenceImageKind.FACE_CLOSEUP
    if any(token in name for token in ("full", "body", "pose")):
        return HeroReferenceImageKind.FULL_BODY
    if any(token in name for token in ("group", "ensemble", "cast")):
        return HeroReferenceImageKind.GROUP_SHOT
    if any(token in name for token in ("env", "room", "scene", "set", "background")):
        return HeroReferenceImageKind.ENVIRONMENT
    if any(token in name for token in ("material", "shader", "surface")):
        return HeroReferenceImageKind.MATERIAL
    return HeroReferenceImageKind.MOOD_BOARD


def _default_style_summary(style_notes: str | None) -> str:
    base = (
        "Premium stylized 3D characters built for animation: exaggerated but clean anatomy, sculpted readable forms, "
        "strong silhouette language, simplified yet expressive faces, controllable joints, clean surface transitions, "
        "studio-quality materials, and mesh shapes that can support reusable rigging across multiple shows and series."
    )
    if style_notes:
        return f"{base} Extra notes: {style_notes.strip()}"
    return base


def _is_generation_reference(reference: ImportedReferenceImage) -> bool:
    if reference.kind in DIRECT_REFERENCE_KINDS:
        return True
    name = Path(reference.imported_path).stem.lower()
    return any(token in name for token in GENERATION_REFERENCE_HINTS)


def _select_generation_reference_paths(reference_images: list[ImportedReferenceImage]) -> list[str]:
    direct = [item.imported_path for item in reference_images if _is_generation_reference(item)]
    return list(dict.fromkeys(direct))


def _select_inspiration_reference_paths(
    reference_images: list[ImportedReferenceImage],
    generation_reference_paths: list[str],
) -> list[str]:
    generation_set = set(generation_reference_paths)
    inspiration = [item.imported_path for item in reference_images if item.imported_path not in generation_set]
    return list(dict.fromkeys(inspiration))


class HeroAssetPlanningService:
    def __init__(
        self,
        asset_service: AssetService,
        provider_registry: ProviderRegistry,
        settings: Settings,
    ) -> None:
        self.asset_service = asset_service
        self.provider_registry = provider_registry
        self.settings = settings

    def import_reference_images(
        self,
        *,
        project_id: str,
        raw_paths: list[str],
        target_label: str | None = None,
    ) -> list[ImportedReferenceImage]:
        imported: list[ImportedReferenceImage] = []
        reference_dir = self.settings.data_dir / "assets" / "references" / project_id
        if target_label:
            reference_dir = reference_dir / target_label
        reference_dir.mkdir(parents=True, exist_ok=True)

        for index, raw_path in enumerate(raw_paths, start=1):
            source = Path(raw_path).expanduser()
            if not source.exists() or source.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            target = reference_dir / f"{index:02d}_{source.name}"
            shutil.copy2(source, target)
            imported.append(
                ImportedReferenceImage(
                    source_path=str(source),
                    imported_path=str(target),
                    kind=_guess_reference_kind(source),
                    label=source.stem,
                    metadata={
                        "filename": source.name,
                        **({"target_label": target_label} if target_label else {}),
                    },
                )
            )
        return imported

    def import_character_reference_images(
        self,
        *,
        project_id: str,
        character_reference_image_paths: dict[str, list[str]],
    ) -> dict[str, list[ImportedReferenceImage]]:
        imported: dict[str, list[ImportedReferenceImage]] = {}
        for character_key, raw_paths in character_reference_image_paths.items():
            if not raw_paths:
                continue
            imported[character_key] = self.import_reference_images(
                project_id=project_id,
                raw_paths=raw_paths,
                target_label=character_key,
            )
        return imported

    def plan_hero_cast(
        self,
        *,
        project: ContentProject,
        reference_image_paths: list[str],
        character_reference_image_paths: dict[str, list[str]] | None = None,
        style_notes: str | None = None,
        provider_name: str | None = None,
        assign_references: bool = True,
    ) -> HeroCastGenerationPlan:
        imported_references = self.import_reference_images(
            project_id=project.project_id,
            raw_paths=reference_image_paths,
        )
        character_reference_imports = self.import_character_reference_images(
            project_id=project.project_id,
            character_reference_image_paths=character_reference_image_paths or {},
        )
        character_imported_references = [
            item
            for items in character_reference_imports.values()
            for item in items
        ]
        all_imported_references = [*imported_references, *character_imported_references]
        imported_paths = [item.imported_path for item in imported_references]
        generation_reference_paths = _select_generation_reference_paths(imported_references)
        inspiration_reference_paths = _select_inspiration_reference_paths(imported_references, generation_reference_paths)

        if assign_references:
            assets = self.asset_service.list_project_assets(project.project_id)["character_assets"]
            for asset in assets:
                character_specific_imports = character_reference_imports.get(asset.metadata.get("character_id"), [])
                character_specific_paths = [item.imported_path for item in character_specific_imports]
                merged = list(dict.fromkeys([*asset.reference_paths, *imported_paths, *character_specific_paths]))
                asset_generation_reference_paths = _select_generation_reference_paths(character_specific_imports) or generation_reference_paths
                asset_inspiration_reference_paths = list(
                    dict.fromkeys(
                        [
                            *inspiration_reference_paths,
                            *_select_inspiration_reference_paths(character_specific_imports, asset_generation_reference_paths),
                        ]
                    )
                )
                asset.reference_paths = merged
                asset.metadata["hero_style_summary"] = _default_style_summary(style_notes)
                asset.metadata["hero_reference_count"] = len(merged)
                asset.metadata["hero_generation_reference_paths"] = asset_generation_reference_paths
                asset.metadata["hero_inspiration_reference_paths"] = asset_inspiration_reference_paths
                asset.notes = list(
                    dict.fromkeys(
                        [
                            *asset.notes,
                            "Reference images assigned for guided hero-cast generation.",
                        ]
                    )
                )
                self.asset_service.character_repository.save(asset)

        specs: list[HeroGenerationSpec] = []
        provider_name = provider_name or HunyuanCharacterProvider.name
        image_provider = self.provider_registry.get_image_provider(provider_name)
        output_dir = self.settings.output_dir / "hero_generation" / project.project_id
        output_dir.mkdir(parents=True, exist_ok=True)

        if project.show_bible:
            characters = project.show_bible.cast
        else:
            characters = []

        for character in characters:
            character_specific_imports = character_reference_imports.get(character.character_id, [])
            character_generation_reference_paths = _select_generation_reference_paths(character_specific_imports) or generation_reference_paths
            character_inspiration_reference_paths = list(
                dict.fromkeys(
                    [
                        *inspiration_reference_paths,
                        *_select_inspiration_reference_paths(character_specific_imports, character_generation_reference_paths),
                    ]
                )
            )
            character_asset = next(
                (
                    asset
                    for asset in self.asset_service.list_project_assets(project.project_id)["character_assets"]
                    if asset.metadata.get("character_id") == character.character_id
                ),
                None,
            )
            prompt = ""
            payload_path = None
            output_asset_path = None
            status = "planned"
            notes: list[str] = []
            metadata: dict[str, object] = {
                "style_summary": _default_style_summary(style_notes),
                "reference_count": len(imported_paths),
            }

            if isinstance(image_provider, HunyuanCharacterProvider):
                profile = replace(
                    image_provider.profile,
                    reference_image_paths=tuple(character_generation_reference_paths),
                )
                if not character_generation_reference_paths:
                    status = "needs_direct_refs"
                    notes.append("Mood boards and style boards were imported, but no direct face/body references were found for mesh generation.")
                    notes.append("Add per-hero face and full-body references with filenames like front, body, pose, face, or portrait.")
                    metadata["generation_reference_paths"] = []
                    metadata["inspiration_reference_paths"] = character_inspiration_reference_paths
                else:
                    payload = build_hunyuan_character_payload(
                        character=character,
                        visual_style="glossy_stylized_humanoid_reference_driven",
                        output_dir=output_dir,
                        profile=profile,
                    )
                    prompt = payload["prompt"]
                    payload_path = payload["payload_path"]
                    output_asset_path = payload["output_asset_path"]
                    metadata["command_preview"] = payload["command_preview"]
                    metadata["reference_image_paths"] = payload["reference_image_paths"]
                    metadata["provider_payload"] = payload
                    metadata["generation_reference_paths"] = character_generation_reference_paths
                    metadata["inspiration_reference_paths"] = character_inspiration_reference_paths

                    binary_path = image_provider.resolve_binary()
                    repo_root = image_provider.resolve_repo_root()
                    entrypoint = Path(payload["entrypoint_path"]) if payload.get("entrypoint_path") else None
                    if not binary_path:
                        status = "unavailable"
                        notes.append("Python binary for the open-source generator was not found.")
                    elif repo_root is None:
                        status = "unavailable"
                        notes.append("The local Hunyuan-style repo path is not configured or not installed yet.")
                    elif entrypoint is None or not entrypoint.exists():
                        api_server_path = repo_root / "api_server.py"
                        if api_server_path.exists():
                            status = "setup_required"
                            notes.append("The open-source repo is present, but this project still needs a working generation wrapper or a running local API server.")
                            metadata["api_server_command"] = build_hunyuan_api_server_command(image_provider.profile)
                        else:
                            status = "unavailable"
                            notes.append("The configured generation entrypoint does not exist yet.")
                    else:
                        status = "prepared"
                        notes.append("Open-source generation payload is ready for execution once the model runtime is configured.")
            else:
                notes.append("No specialized character-3D provider is configured; returning a planning-only spec.")

            specs.append(
                HeroGenerationSpec(
                    character_asset_id=character_asset.character_asset_id if character_asset else "",
                    character_id=character.character_id,
                    name=character.name,
                    archetype=character.archetype,
                    provider_name=provider_name,
                    prompt=prompt,
                    reference_image_paths=[
                        *imported_paths,
                        *[item.imported_path for item in character_specific_imports],
                    ],
                    generation_reference_paths=character_generation_reference_paths,
                    inspiration_reference_paths=character_inspiration_reference_paths,
                    payload_path=payload_path,
                    output_asset_path=output_asset_path,
                    status=status,
                    notes=notes,
                    metadata=metadata,
                )
            )

        return HeroCastGenerationPlan(
            project_id=project.project_id,
            provider_name=provider_name,
            style_summary=_default_style_summary(style_notes),
            imported_reference_images=all_imported_references,
            generation_specs=specs,
            setup_steps=[
                "Lock 3 to 5 hero references that show face, silhouette, and material finish clearly.",
                "Generate one reusable base mesh per hero with the open-source character provider.",
                "Clean up topology and proportions before rigging.",
                "Rig humanoid meshes, then import them into Blender for lookdev and animation.",
            ],
            notes=[
                "This plan is reference-driven because pure procedural Blender primitives are not enough for hero-quality characters.",
                "The free-first path keeps Blender as the runtime while moving hero acquisition into a guided external generation stage.",
            ],
            metadata={
                "reference_image_count": len(all_imported_references),
                "generation_reference_count": len(generation_reference_paths),
                "inspiration_reference_count": len(inspiration_reference_paths),
                "character_reference_targets": sorted(character_reference_imports.keys()),
                "project_name": project.name,
                "content_mode": project.content_mode.value,
            },
        )

    def generate_hero_cast(
        self,
        *,
        project: ContentProject,
        reference_image_paths: list[str],
        character_reference_image_paths: dict[str, list[str]] | None = None,
        style_notes: str | None = None,
        provider_name: str | None = None,
        assign_references: bool = True,
    ) -> HeroCastGenerationRun:
        plan = self.plan_hero_cast(
            project=project,
            reference_image_paths=reference_image_paths,
            character_reference_image_paths=character_reference_image_paths,
            style_notes=style_notes,
            provider_name=provider_name,
            assign_references=assign_references,
        )
        imported_paths = [item.imported_path for item in plan.imported_reference_images]
        image_provider = self.provider_registry.get_image_provider(plan.provider_name)
        output_dir = self.settings.output_dir / "hero_generation" / project.project_id
        output_dir.mkdir(parents=True, exist_ok=True)

        if project.show_bible:
            characters = project.show_bible.cast
        else:
            characters = []

        results: list[HeroGenerationResult] = []
        successful = 0
        for character in characters:
            spec = next((item for item in plan.generation_specs if item.character_id == character.character_id), None)
            character_generation_reference_paths = spec.generation_reference_paths if spec else []
            character_inspiration_reference_paths = spec.inspiration_reference_paths if spec else []
            character_reference_paths = spec.reference_image_paths if spec else imported_paths
            if isinstance(image_provider, HunyuanCharacterProvider):
                scoped_provider = image_provider.with_reference_images(character_generation_reference_paths)
            else:
                scoped_provider = image_provider
            if not character_generation_reference_paths:
                results.append(
                    HeroGenerationResult(
                        character_asset_id=next(
                            (
                                asset.character_asset_id
                                for asset in self.asset_service.list_project_assets(project.project_id)["character_assets"]
                                if asset.metadata.get("character_id") == character.character_id
                            ),
                            "",
                        ),
                        character_id=character.character_id,
                        name=character.name,
                        provider_name=plan.provider_name,
                        status="needs_direct_refs",
                        reason="missing_direct_generation_references",
                        reference_image_paths=character_reference_paths,
                        generation_reference_paths=[],
                        inspiration_reference_paths=character_inspiration_reference_paths,
                        notes=[
                            "Generation skipped because only inspiration boards were provided.",
                            "Add direct face and full-body references for the hero you want to generate.",
                        ],
                        metadata={},
                    )
                )
                continue
            result = scoped_provider.generate_character_asset(
                character=character,
                visual_style="glossy_stylized_humanoid_reference_driven",
                output_dir=str(output_dir),
            )
            cleaned = {}
            preview = {}
            if result.get("status") == "succeeded" and result.get("path"):
                cleaned_path = output_dir / f"{character.character_id}_clean.glb"
                cleaned = postprocess_mesh(
                    mesh_path=str(result["path"]),
                    cleaned_output_path=str(cleaned_path),
                )
                preview_source = cleaned.get("cleaned_mesh_path") if cleaned.get("status") == "succeeded" else str(result["path"])
                preview_path = output_dir / f"{character.character_id}_preview.png"
                preview = render_mesh_preview(
                    blender_binary=self.settings.blender_path,
                    mesh_path=str(preview_source),
                    preview_output_path=str(preview_path),
                )
            results.append(
                HeroGenerationResult(
                    character_asset_id=next(
                        (
                            asset.character_asset_id
                            for asset in self.asset_service.list_project_assets(project.project_id)["character_assets"]
                            if asset.metadata.get("character_id") == character.character_id
                        ),
                        "",
                    ),
                    character_id=character.character_id,
                    name=character.name,
                    provider_name=plan.provider_name,
                    status=str(result.get("status", "unknown")),
                    reason=result.get("reason"),
                    asset_path=result.get("path"),
                    cleaned_asset_path=cleaned.get("cleaned_mesh_path") if isinstance(cleaned, dict) else None,
                    preview_path=preview.get("preview_path") if isinstance(preview, dict) else None,
                    payload_path=result.get("payload_path"),
                    reference_image_paths=character_reference_paths,
                    generation_reference_paths=character_generation_reference_paths,
                    inspiration_reference_paths=character_inspiration_reference_paths,
                    notes=result.get("notes", []) if isinstance(result.get("notes"), list) else [],
                    metadata={
                        "command": result.get("command"),
                        "stdout": result.get("stdout"),
                        "stderr": result.get("stderr"),
                        "returncode": result.get("returncode"),
                        "cleanup": cleaned,
                        "preview": preview,
                    },
                )
            )
            if result.get("status") == "succeeded":
                successful += 1
                for asset in self.asset_service.list_project_assets(project.project_id)["character_assets"]:
                    if asset.metadata.get("character_id") != character.character_id:
                        continue
                    asset.metadata["generated_mesh_path"] = result.get("path")
                    asset.metadata["generated_clean_mesh_path"] = cleaned.get("cleaned_mesh_path") if isinstance(cleaned, dict) else None
                    asset.metadata["generated_preview_path"] = preview.get("preview_path") if isinstance(preview, dict) else None
                    asset.metadata["hero_generation_provider"] = plan.provider_name
                    asset.metadata["hero_generation_status"] = result.get("status")
                    asset.metadata["hero_generation_reference_paths"] = character_generation_reference_paths
                    asset.metadata["hero_inspiration_reference_paths"] = character_inspiration_reference_paths
                    asset.notes = list(
                        dict.fromkeys(
                            [
                                *asset.notes,
                                "Generated hero mesh artifact is available for Blender import.",
                            ]
                        )
                    )
                    self.asset_service.character_repository.save(asset)
                    break

        return HeroCastGenerationRun(
            project_id=project.project_id,
            provider_name=plan.provider_name,
            style_summary=plan.style_summary,
            imported_reference_images=plan.imported_reference_images,
            generation_results=results,
            notes=[
                "This run uses the free-first open-source hero path and keeps Blender as the downstream animation runtime.",
                "Style boards are stored as inspiration, but direct generation only runs when face/body references are available.",
            ],
            metadata={
                "hero_plan_id": plan.hero_plan_id,
                "project_name": project.name,
                "requested_count": len(characters),
                "successful_count": successful,
                "failed_count": len(characters) - successful,
                "generation_reference_count": sum(len(spec.generation_reference_paths) for spec in plan.generation_specs),
                "inspiration_reference_count": sum(len(spec.inspiration_reference_paths) for spec in plan.generation_specs),
            },
        )
