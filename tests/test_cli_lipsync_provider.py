from __future__ import annotations

from pathlib import Path

from app.providers.cli_lipsync import (
    CliLipSyncProfile,
    CliLipSyncProvider,
    build_lipsync_command,
    build_lipsync_payload,
    maybe_convert_audio_for_lipsync,
)


def test_build_lipsync_payload_writes_manifest_and_preview(tmp_path: Path):
    audio_path = tmp_path / "voice.wav"
    audio_path.write_bytes(b"fake-audio")

    payload = build_lipsync_payload(
        audio_path=str(audio_path),
        transcript_path="transcript.txt",
        output_dir=tmp_path,
        profile=CliLipSyncProfile(binary_name="rhubarb"),
    )

    assert payload["provider"] == "cli_lipsync"
    assert payload["status"] == "prepared"
    assert Path(payload["payload_path"]).exists()
    assert Path(payload["payload_path"]).read_text(encoding="utf-8")
    assert payload["command_preview"][0] == "rhubarb"
    assert payload["command_preview"][-1] == str(audio_path)


def test_cli_lipsync_provider_falls_back_when_binary_is_missing(tmp_path: Path, monkeypatch):
    audio_path = tmp_path / "voice.wav"
    audio_path.write_bytes(b"fake-audio")
    provider = CliLipSyncProvider(CliLipSyncProfile(binary_name="rhubarb"))
    monkeypatch.setattr("app.providers.cli_lipsync.shutil.which", lambda _name: None)

    result = provider.generate_lipsync({"path": str(audio_path), "transcript_path": "transcript.txt"}, tmp_path)

    assert result["status"] == "unavailable"
    assert result["reason"] == "lip_sync_binary_not_found"
    assert result["render_attempted"] is False
    assert result["command"] is None


def test_cli_lipsync_provider_builds_command_when_binary_exists(tmp_path: Path, monkeypatch):
    audio_path = tmp_path / "voice.wav"
    audio_path.write_bytes(b"fake-audio")
    provider = CliLipSyncProvider(CliLipSyncProfile(binary_name="rhubarb"))
    monkeypatch.setattr("app.providers.cli_lipsync.shutil.which", lambda _name: "/usr/local/bin/rhubarb")

    captured: dict[str, object] = {}

    def fake_run(command, capture_output, text):
        captured["command"] = command
        return type("CompletedProcess", (), {"returncode": 0, "stdout": "ok", "stderr": ""})()

    monkeypatch.setattr("app.providers.cli_lipsync.subprocess.run", fake_run)

    result = provider.generate_lipsync({"path": str(audio_path), "transcript_path": "transcript.txt"}, tmp_path)

    assert result["status"] == "succeeded"
    assert result["render_attempted"] is True
    assert captured["command"][0] == "/usr/local/bin/rhubarb"
    assert "-f" in captured["command"]
    assert "-o" in captured["command"]
    assert str(audio_path) in captured["command"]
    assert result["audio_conversion"]["converted"] is False


def test_audio_is_converted_for_non_wav_inputs(tmp_path: Path, monkeypatch):
    audio_path = tmp_path / "voice.aiff"
    audio_path.write_bytes(b"fake-audio")

    def fake_which(name: str):
        mapping = {
            "rhubarb": "/usr/local/bin/rhubarb",
            "afconvert": "/usr/bin/afconvert",
        }
        return mapping.get(name)

    captured_commands: list[list[str]] = []

    def fake_run(command, capture_output, text):
        captured_commands.append(command)
        if command[0] == "afconvert":
            Path(command[-1]).write_bytes(b"converted-wav")
        return type("CompletedProcess", (), {"returncode": 0, "stdout": "ok", "stderr": ""})()

    monkeypatch.setattr("app.providers.cli_lipsync.shutil.which", fake_which)
    monkeypatch.setattr("app.providers.cli_lipsync.subprocess.run", fake_run)

    provider = CliLipSyncProvider(CliLipSyncProfile(binary_name="rhubarb"))
    result = provider.generate_lipsync({"path": str(audio_path), "transcript_path": "transcript.txt"}, tmp_path)

    assert result["status"] == "succeeded"
    assert result["audio_conversion"]["converted"] is True
    assert result["audio_path"].endswith("_for_lipsync.wav")
    assert captured_commands[0][0] == "afconvert"
    assert captured_commands[1][0] == "/usr/local/bin/rhubarb"


def test_maybe_convert_audio_for_lipsync_keeps_wav_inputs(tmp_path: Path):
    audio_path = tmp_path / "voice.wav"
    audio_path.write_bytes(b"wav")

    result = maybe_convert_audio_for_lipsync(str(audio_path), tmp_path)

    assert result["converted"] is False
    assert result["audio_path"] == str(audio_path)


def test_build_lipsync_command_uses_payload_paths(tmp_path: Path):
    payload = {
        "output_format": "json",
        "output_cues_path": str(tmp_path / "mouth_cues.json"),
        "audio_path": str(tmp_path / "voice.wav"),
    }
    command = build_lipsync_command("/usr/bin/rhubarb", payload)

    assert command == [
        "/usr/bin/rhubarb",
        "-f",
        "json",
        "-o",
        str(tmp_path / "mouth_cues.json"),
        str(tmp_path / "voice.wav"),
    ]
