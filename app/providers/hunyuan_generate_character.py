from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


ANGLE_KEYWORDS = {
    "front": ("front",),
    "left": ("left",),
    "back": ("back", "rear"),
    "right": ("right",),
}


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a character GLB with Hunyuan3D.")
    parser.add_argument("--repo-path", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--prompt-file", required=True)
    parser.add_argument("--reference-image", action="append", default=[])
    parser.add_argument("--model-path", default="tencent/Hunyuan3D-2mini")
    parser.add_argument("--model-subfolder", default="hunyuan3d-dit-v2-mini")
    parser.add_argument("--multiview-model-path", default="tencent/Hunyuan3D-2mv")
    parser.add_argument("--multiview-model-subfolder", default="hunyuan3d-dit-v2-mv")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--octree-resolution", type=int, default=256)
    parser.add_argument("--num-inference-steps", type=int, default=20)
    parser.add_argument("--num-chunks", type=int, default=12000)
    parser.add_argument("--guidance-scale", type=float, default=5.0)
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument("--metadata-output")
    return parser.parse_args()


def _prepare_runtime_cache_dirs(workspace_root: Path) -> None:
    cache_root = workspace_root / ".cache" / "hunyuan_runtime"
    u2net_home = cache_root / "u2net"
    hf_home = cache_root / "huggingface"
    torch_home = cache_root / "torch"
    xdg_data_home = cache_root / "xdg"

    for path in (cache_root, u2net_home, hf_home, torch_home, xdg_data_home):
        path.mkdir(parents=True, exist_ok=True)

    os.environ.setdefault("U2NET_HOME", str(u2net_home))
    os.environ.setdefault("HF_HOME", str(hf_home))
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(hf_home / "hub"))
    os.environ.setdefault("TRANSFORMERS_CACHE", str(hf_home / "transformers"))
    os.environ.setdefault("TORCH_HOME", str(torch_home))
    os.environ.setdefault("XDG_DATA_HOME", str(xdg_data_home))


def _resolve_device(torch_module, requested: str) -> str:
    if requested != "auto":
        return requested
    if torch_module.backends.mps.is_available():
        return "mps"
    if torch_module.cuda.is_available():
        return "cuda"
    return "cpu"


def _classify_angle(path: Path) -> str | None:
    name = path.stem.lower()
    for angle, keywords in ANGLE_KEYWORDS.items():
        if any(keyword in name for keyword in keywords):
            return angle
    return None


def _should_remove_background(path: Path) -> bool:
    name = path.stem.lower()
    return not any(token in name for token in ("screenshot", "mood", "board", "style"))


def _load_reference_image(path: Path, background_remover_factory):
    from PIL import Image

    image = Image.open(path)
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    if _should_remove_background(path):
        image = background_remover_factory()(image)
    return image


def _prepare_input_images(reference_paths: list[Path], background_remover_factory):
    if not reference_paths:
        raise ValueError("At least one reference image is required for local Hunyuan generation.")

    multiview_images: dict[str, object] = {}
    for path in reference_paths:
        angle = _classify_angle(path)
        if angle is None or angle in multiview_images:
            continue
        multiview_images[angle] = _load_reference_image(path, background_remover_factory)

    if {"front", "left", "back"}.issubset(multiview_images):
        return "multiview", {key: multiview_images[key] for key in ("front", "left", "back")}

    prioritized = sorted(
        reference_paths,
        key=lambda path: (
            "full" not in path.stem.lower() and "body" not in path.stem.lower() and "pose" not in path.stem.lower(),
            "front" not in path.stem.lower(),
            path.name.lower(),
        ),
    )
    return "single", _load_reference_image(prioritized[0], background_remover_factory)


def main() -> int:
    args = _parse_args()
    repo_path = Path(args.repo_path).expanduser().resolve()
    if not repo_path.exists():
        raise FileNotFoundError(f"Hunyuan repo not found: {repo_path}")

    workspace_root = Path(__file__).resolve().parents[2]
    _prepare_runtime_cache_dirs(workspace_root)

    if str(repo_path) not in sys.path:
        sys.path.insert(0, str(repo_path))

    import torch

    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline

    prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    reference_paths = [Path(item).expanduser().resolve() for item in args.reference_image]
    device = _resolve_device(torch, args.device)
    dtype = torch.float16 if device in {"cuda", "mps"} else torch.float32
    variant = "fp16" if dtype == torch.float16 else None

    background_remover = None

    def background_remover_factory():
        nonlocal background_remover
        if background_remover is None:
            from hy3dgen.rembg import BackgroundRemover

            background_remover = BackgroundRemover()
        return background_remover

    input_mode, input_image = _prepare_input_images(reference_paths, background_remover_factory)

    if input_mode == "multiview":
        model_path = args.multiview_model_path
        subfolder = args.multiview_model_subfolder
    else:
        model_path = args.model_path
        subfolder = args.model_subfolder

    pipeline_kwargs = {
        "model_path": model_path,
        "subfolder": subfolder,
        "device": device,
        "dtype": dtype,
        "use_safetensors": True,
    }
    if variant is not None:
        pipeline_kwargs["variant"] = variant
    pipeline = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(**pipeline_kwargs)

    mesh = pipeline(
        image=input_image,
        num_inference_steps=args.num_inference_steps,
        octree_resolution=args.octree_resolution,
        num_chunks=args.num_chunks,
        guidance_scale=args.guidance_scale,
        generator=torch.manual_seed(args.seed),
        output_type="trimesh",
    )[0]

    output_path = Path(args.output).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(output_path)

    metadata = {
        "output_path": str(output_path),
        "prompt": prompt,
        "reference_image_paths": [str(path) for path in reference_paths],
        "input_mode": input_mode,
        "device": device,
        "model_path": model_path,
        "subfolder": subfolder,
        "num_inference_steps": args.num_inference_steps,
        "octree_resolution": args.octree_resolution,
        "num_chunks": args.num_chunks,
        "seed": args.seed,
    }
    metadata_path = Path(args.metadata_output).expanduser().resolve() if args.metadata_output else output_path.with_suffix(".json")
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(json.dumps({"status": "ok", "output_path": str(output_path), "metadata_path": str(metadata_path)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
