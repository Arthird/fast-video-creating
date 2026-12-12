from __future__ import annotations

import sys
from pathlib import Path

import pytest

from studio import config
from studio.errors import ConfigurationError, ToolNotFoundError


def test_tool_path_env_override(tmp_path: Path, monkeypatch) -> None:
    script = tmp_path / "tool"
    script.write_text(f"#!{sys.executable}\nprint('ok')\n")
    script.chmod(0o755)
    monkeypatch.setenv("STUDIO_FFMPEG_BIN", str(script))
    assert config.tool_path("ffmpeg") == str(script)


def test_require_tool_missing(monkeypatch) -> None:
    monkeypatch.setenv("STUDIO_BLENDER_BIN", "/definitely/missing/blender")
    with pytest.raises(ToolNotFoundError):
        config.require_tool("blender")


def test_timeout_override(monkeypatch) -> None:
    monkeypatch.setenv("STUDIO_TIMEOUT_FFMPEG", "12")
    assert config.timeout_for("ffmpeg") == 12
    monkeypatch.setenv("STUDIO_TIMEOUT_FFMPEG", "bad")
    with pytest.raises(ConfigurationError):
        config.timeout_for("ffmpeg")


def test_remotion_dir_override(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("STUDIO_REMOTION_DIR", str(tmp_path))
    assert config.remotion_dir() == tmp_path
    monkeypatch.setenv("STUDIO_REMOTION_DIR", str(tmp_path / "missing"))
    with pytest.raises(ConfigurationError):
        config.remotion_dir()


def test_piper_voices_dir(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("STUDIO_PIPER_VOICES_DIR", str(tmp_path))
    assert config.piper_voices_dir() == tmp_path
    monkeypatch.delenv("STUDIO_PIPER_VOICES_DIR")
    assert config.piper_voices_dir() is None


def test_tool_status_available(tmp_path: Path, monkeypatch) -> None:
    script = tmp_path / "tool"
    script.write_text(f"#!{sys.executable}\nprint('1.2.3')\n")
    script.chmod(0o755)
    monkeypatch.setenv("STUDIO_FFMPEG_BIN", str(script))
    status = config.tool_status("ffmpeg")
    assert status["available"] is True
    assert status["version"] == "1.2.3"


def test_tool_status_missing(monkeypatch) -> None:
    monkeypatch.setenv("STUDIO_BLENDER_BIN", "/missing/blender")
    status = config.tool_status("blender")
    assert status["available"] is False
