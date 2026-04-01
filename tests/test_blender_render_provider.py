from __future__ import annotations

from pathlib import Path

from app.providers.blender_render import (
    BlenderRenderProfile,
    BlenderRenderProvider,
    build_blender_command,
    build_blender_render_payload,
)
from app.rendering.blender_driver_template import build_blender_driver_script


def test_build_blender_render_payload_writes_script_and_payload(tmp_path: Path):
    payload = build_blender_render_payload(
        project_id="project_1",
        episode_id="ep_1",
        scene_name="AI Wars Pilot",
        output_dir=tmp_path,
        shot_sequence=[
            {"shot_id": "shot_1", "title": "Hook", "caption": "Start the fight", "duration_seconds": 3.5},
            {"shot_id": "shot_2", "title": "Escalation", "caption": "The room gets tense", "duration_seconds": 4.5},
        ],
        asset_bundle={"characters": [{"character_id": "rex"}], "scene_templates": ["apartment"]},
    )

    assert payload["provider"] == "blender_render"
    assert payload["status"] == "prepared"
    assert payload["render"]["resolution"]["width"] == 720
    assert payload["render"]["resolution"]["height"] == 1280
    assert payload["duration_seconds"] == 8.0
    assert Path(payload["payload_path"]).exists()
    assert Path(payload["script_path"]).exists()
    assert "--payload" in Path(payload["script_path"]).read_text(encoding="utf-8")
    assert "bpy.ops.render.render(animation=True)" in Path(payload["script_path"]).read_text(encoding="utf-8")


def test_blender_provider_falls_back_when_binary_is_missing(tmp_path: Path, monkeypatch):
    provider = BlenderRenderProvider(BlenderRenderProfile(binary_name="blender"))
    payload = provider.prepare_render_payload(
        project_id="project_1",
        episode_id="ep_1",
        scene_name="AI Wars Pilot",
        output_dir=tmp_path,
        shot_sequence=[{"shot_id": "shot_1", "title": "Hook", "caption": "Start the fight", "duration_seconds": 3.5}],
        asset_bundle={"characters": [{"character_id": "rex"}]},
    )
    monkeypatch.setattr("app.providers.blender_render.shutil.which", lambda _name: None)

    result = provider.render(payload, tmp_path)

    assert result["status"] == "unavailable"
    assert result["reason"] == "blender_binary_not_found"
    assert result["render_attempted"] is False
    assert result["command"] is None


def test_blender_provider_builds_headless_command_when_binary_exists(tmp_path: Path, monkeypatch):
    provider = BlenderRenderProvider(BlenderRenderProfile(binary_name="blender"))
    payload = provider.prepare_render_payload(
        project_id="project_1",
        episode_id="ep_1",
        scene_name="AI Wars Pilot",
        output_dir=tmp_path,
        shot_sequence=[{"shot_id": "shot_1", "title": "Hook", "caption": "Start the fight", "duration_seconds": 3.5}],
        asset_bundle={"characters": [{"character_id": "rex"}]},
    )
    monkeypatch.setattr("app.providers.blender_render.shutil.which", lambda _name: "/usr/bin/blender")

    captured: dict[str, object] = {}

    def fake_run(command, capture_output, text):
        captured["command"] = command
        Path(payload["output_video_path"]).write_text("fake-video", encoding="utf-8")
        return type("CompletedProcess", (), {"returncode": 0, "stdout": "ok", "stderr": ""})()

    monkeypatch.setattr("app.providers.blender_render.subprocess.run", fake_run)

    result = provider.render(payload, tmp_path)

    assert result["status"] == "succeeded"
    assert result["render_attempted"] is True
    assert captured["command"][0] == "/usr/bin/blender"
    assert "-b" in captured["command"]
    assert "-P" in captured["command"]
    assert "--payload" in captured["command"]


def test_blender_driver_script_mentions_payload_and_bpy():
    script = build_blender_driver_script("AI Wars Pilot")

    assert "AI Wars Pilot" in script
    assert "argparse" in script
    assert "sys.argv" in script
    assert "add_face_details" in script
    assert "face_fill" in script
    assert "bpy.ops.render.render(animation=True)" in script
