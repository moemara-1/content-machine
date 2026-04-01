from __future__ import annotations

import json
from pathlib import Path

from app.models.show import Character
from app.providers.hunyuan_character import (
    HunyuanCharacterProfile,
    HunyuanCharacterProvider,
    build_hunyuan_character_payload,
)


def _build_character() -> Character:
    return Character(
        name="Rex Nova",
        inspiration_source="original social archetype",
        social_role="overconfident star",
        archetype="overconfident star",
        flaws=["talks too much"],
        strengths=["instant charisma"],
        insecurities=["being ignored"],
        speech_style="sharp and punchy",
        voice_style="bright and direct",
        visual_design_rules=["rounded silhouette", "big eyes", "clean color blocking"],
        recurring_conflict_triggers=["status challenge", "public correction"],
    )


def test_build_hunyuan_character_payload_includes_repo_and_reference_images(tmp_path: Path):
    repo = tmp_path / "hunyuan"
    repo.mkdir()
    (repo / "generate_character.py").write_text("# stub entrypoint", encoding="utf-8")

    explicit_reference = tmp_path / "explicit_reference.png"
    explicit_reference.write_bytes(b"ref")

    reference_dir = tmp_path / "reference_images"
    reference_dir.mkdir()
    for name in ("turnaround_a.png", "turnaround_b.jpg"):
        (reference_dir / name).write_bytes(b"ref")

    payload = build_hunyuan_character_payload(
        character=_build_character(),
        visual_style="toy_plastic",
        output_dir=tmp_path,
        profile=HunyuanCharacterProfile(
            binary_name="python3",
            repo_path=str(repo),
            entrypoint="generate_character.py",
            reference_images_dir=str(reference_dir),
            reference_image_paths=(str(explicit_reference),),
        ),
    )

    assert payload["provider"] == "hunyuan_character"
    assert payload["status"] == "prepared"
    assert payload["reference_image_count"] == 3
    assert payload["command_preview"][0] == "python3"
    assert payload["command_preview"][1].endswith("generate_character.py")
    assert payload["command_preview"].count("--reference-image") == 3
    assert Path(payload["payload_path"]).exists()
    assert Path(payload["prompt_path"]).exists()


def test_hunyuan_provider_falls_back_when_repo_is_missing(tmp_path: Path, monkeypatch):
    provider = HunyuanCharacterProvider(
        HunyuanCharacterProfile(
            binary_name="python3",
            repo_path=str(tmp_path / "missing_hunyuan_repo"),
        )
    )
    monkeypatch.setattr("app.providers.hunyuan_character.shutil.which", lambda _name: "/usr/bin/python3")

    result = provider.generate_character_asset(_build_character(), "glossy_stylized", tmp_path)

    assert result["status"] == "unavailable"
    assert result["reason"] == "hunyuan_repo_not_found"
    assert result["render_attempted"] is False
    assert result["command"] is None
    assert Path(result["output_asset_path"]).exists()


def test_hunyuan_provider_builds_command_when_repo_and_binary_exist(tmp_path: Path, monkeypatch):
    repo = tmp_path / "hunyuan"
    repo.mkdir()
    entrypoint = repo / "generate_character.py"
    entrypoint.write_text("# stub entrypoint", encoding="utf-8")
    reference_dir = tmp_path / "reference_images"
    reference_dir.mkdir()
    (reference_dir / "turnaround.png").write_bytes(b"ref")

    provider = HunyuanCharacterProvider(
        HunyuanCharacterProfile(
            binary_name="python3",
            repo_path=str(repo),
            entrypoint="generate_character.py",
            reference_images_dir=str(reference_dir),
        )
    )
    monkeypatch.setattr("app.providers.hunyuan_character.shutil.which", lambda _name: "/usr/bin/python3")

    captured: dict[str, object] = {}

    def fake_run(command, capture_output, text):
        captured["command"] = command
        return type("CompletedProcess", (), {"returncode": 0, "stdout": "ok", "stderr": ""})()

    monkeypatch.setattr("app.providers.hunyuan_character.subprocess.run", fake_run)

    result = provider.generate_character_asset(_build_character(), "glossy_stylized", tmp_path)

    assert result["status"] == "succeeded"
    assert result["render_attempted"] is True
    assert captured["command"][0] == "/usr/bin/python3"
    assert str(entrypoint) in captured["command"]
    assert "--reference-image" in captured["command"]
    assert "--output" in captured["command"]
    assert "--metadata-output" in captured["command"]
    assert Path(result["output_asset_path"]).exists()


def test_hunyuan_provider_accepts_absolute_workspace_entrypoint(tmp_path: Path, monkeypatch):
    repo = tmp_path / "hunyuan"
    repo.mkdir()
    entrypoint = tmp_path / "wrapper.py"
    entrypoint.write_text("# stub wrapper", encoding="utf-8")

    provider = HunyuanCharacterProvider(
        HunyuanCharacterProfile(
            binary_name="python3",
            repo_path=str(repo),
            entrypoint=str(entrypoint),
        )
    )
    monkeypatch.setattr("app.providers.hunyuan_character.shutil.which", lambda _name: "/usr/bin/python3")

    captured: dict[str, object] = {}

    def fake_run(command, capture_output, text):
        captured["command"] = command
        return type("CompletedProcess", (), {"returncode": 0, "stdout": "ok", "stderr": ""})()

    monkeypatch.setattr("app.providers.hunyuan_character.subprocess.run", fake_run)

    result = provider.generate_character_asset(_build_character(), "glossy_stylized", tmp_path)

    assert result["status"] == "succeeded"
    assert captured["command"][1] == str(entrypoint)


def test_hunyuan_provider_returns_setup_required_when_api_server_is_unreachable(tmp_path: Path, monkeypatch):
    repo = tmp_path / "hunyuan"
    repo.mkdir()
    (repo / "api_server.py").write_text("# stub api server", encoding="utf-8")
    reference_dir = tmp_path / "reference_images"
    reference_dir.mkdir()
    (reference_dir / "turnaround.png").write_bytes(b"ref")

    provider = HunyuanCharacterProvider(
        HunyuanCharacterProfile(
            binary_name="python3",
            repo_path=str(repo),
            reference_images_dir=str(reference_dir),
            api_base_url="http://127.0.0.1:8080",
            prefer_api_server=True,
        )
    )
    monkeypatch.setattr("app.providers.hunyuan_character.shutil.which", lambda _name: "/usr/bin/python3")

    class FakeConnectionError(Exception):
        pass

    def fake_post(*args, **kwargs):
        raise __import__("requests").ConnectionError("connection refused")

    monkeypatch.setattr("app.providers.hunyuan_character.requests.post", fake_post)

    result = provider.generate_character_asset(_build_character(), "glossy_stylized", tmp_path)

    assert result["status"] == "setup_required"
    assert result["reason"] == "hunyuan_api_server_unreachable"
    assert result["render_attempted"] is False
    assert result["command"][1].endswith("api_server.py")
    manifest = json.loads(Path(result["output_asset_path"]).read_text(encoding="utf-8"))
    assert manifest["reason"] == "hunyuan_api_server_unreachable"


def test_hunyuan_provider_uses_api_server_when_available(tmp_path: Path, monkeypatch):
    repo = tmp_path / "hunyuan"
    repo.mkdir()
    (repo / "api_server.py").write_text("# stub api server", encoding="utf-8")
    reference_dir = tmp_path / "reference_images"
    reference_dir.mkdir()
    (reference_dir / "turnaround.png").write_bytes(b"ref")

    provider = HunyuanCharacterProvider(
        HunyuanCharacterProfile(
            binary_name="python3",
            repo_path=str(repo),
            reference_images_dir=str(reference_dir),
            api_base_url="http://127.0.0.1:8080",
            prefer_api_server=True,
        )
    )
    monkeypatch.setattr("app.providers.hunyuan_character.shutil.which", lambda _name: "/usr/bin/python3")

    captured: dict[str, object] = {}

    class FakeResponse:
        status_code = 200
        content = b"glb-bytes"
        text = "ok"

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("app.providers.hunyuan_character.requests.post", fake_post)

    result = provider.generate_character_asset(_build_character(), "glossy_stylized", tmp_path)

    assert result["status"] == "succeeded"
    assert result["path"].endswith(".glb")
    assert Path(result["path"]).read_bytes() == b"glb-bytes"
    assert captured["url"] == "http://127.0.0.1:8080/generate"
    assert captured["json"]["texture"] is False
    assert "image" in captured["json"]
    assert captured["timeout"] == (5, provider.profile.request_timeout_seconds)


def test_hunyuan_scene_asset_creates_manifest(tmp_path: Path):
    provider = HunyuanCharacterProvider()

    result = provider.generate_scene_asset("shared office showdown", tmp_path)

    assert result["provider"] == "hunyuan_character"
    assert result["kind"] == "scene_reference_package"
    assert result["path"].endswith("_scene_reference_package.json")
    assert Path(result["path"]).exists()
