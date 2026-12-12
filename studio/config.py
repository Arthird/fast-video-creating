"""External tool discovery and environment configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from studio.errors import ConfigurationError, ToolNotFoundError
from studio.process import which

REPO_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    env_var: str
    executable: str
    install_hint: str
    version_args: tuple[str, ...] = ("--version",)
    timeout: float = 600.0


TOOL_SPECS: dict[str, ToolSpec] = {
    "ffmpeg": ToolSpec(
        "ffmpeg",
        "STUDIO_FFMPEG_BIN",
        "ffmpeg",
        "install FFmpeg with your package manager (apt install ffmpeg)",
        ("-version",),
        600.0,
    ),
    "ffprobe": ToolSpec(
        "ffprobe",
        "STUDIO_FFPROBE_BIN",
        "ffprobe",
        "install FFmpeg/ffprobe with your package manager (apt install ffmpeg)",
        ("-version",),
        120.0,
    ),
    "blender": ToolSpec(
        "blender",
        "STUDIO_BLENDER_BIN",
        "blender",
        "install Blender 5.x and put 'blender' on PATH, or set STUDIO_BLENDER_BIN",
        ("--version",),
        3600.0,
    ),
    "edge-tts": ToolSpec(
        "edge-tts",
        "STUDIO_EDGE_TTS_BIN",
        "edge-tts",
        "install with: uv tool install edge-tts (requires internet)",
        ("--version",),
        300.0,
    ),
    "piper": ToolSpec(
        "piper",
        "STUDIO_PIPER_BIN",
        "piper",
        "install Piper and a voice model; set STUDIO_PIPER_BIN and STUDIO_PIPER_VOICES_DIR",
        ("--version",),
        300.0,
    ),
    "espeak-ng": ToolSpec(
        "espeak-ng",
        "STUDIO_ESPEAK_BIN",
        "espeak-ng",
        "install eSpeak NG (apt install espeak-ng)",
        ("--version",),
        300.0,
    ),
    "applio": ToolSpec(
        "applio",
        "STUDIO_APPLIO_BIN",
        "applio",
        "install Applio and expose its CLI as 'applio' (or a wrapper around python core.py)",
        ("--help",),
        1800.0,
    ),
    "whisperx": ToolSpec(
        "whisperx",
        "STUDIO_WHISPERX_BIN",
        "whisperx",
        "install with: uv tool install whisperx (downloads models on first use)",
        ("--help",),
        1800.0,
    ),
    "rhubarb": ToolSpec(
        "rhubarb",
        "STUDIO_RHUBARB_BIN",
        "rhubarb",
        "download Rhubarb Lip Sync and put 'rhubarb' on PATH",
        ("--version",),
        600.0,
    ),
    "npx": ToolSpec(
        "npx",
        "STUDIO_NPX_BIN",
        "npx",
        "install Node.js 24 LTS and npm",
        ("--version",),
        3600.0,
    ),
    "node": ToolSpec(
        "node",
        "STUDIO_NODE_BIN",
        "node",
        "install Node.js 24 LTS",
        ("--version",),
        120.0,
    ),
}


def tool_path(name: str) -> str | None:
    spec = TOOL_SPECS.get(name)
    if spec is None:
        raise KeyError(f"unknown tool '{name}'")
    override = os.environ.get(spec.env_var)
    if override:
        return which(override)
    return which(spec.executable)


def require_tool(name: str) -> str:
    spec = TOOL_SPECS.get(name)
    if spec is None:
        raise KeyError(f"unknown tool '{name}'")
    resolved = tool_path(name)
    if resolved is None:
        override = os.environ.get(spec.env_var)
        label = override if override else f"{spec.executable} (or {spec.env_var})"
        raise ToolNotFoundError(label, hint=spec.install_hint)
    return resolved


def timeout_for(name: str) -> float:
    spec = TOOL_SPECS.get(name)
    default = spec.timeout if spec else 600.0
    env_name = f"STUDIO_TIMEOUT_{name.upper().replace('-', '_')}"
    raw = os.environ.get(env_name) or os.environ.get("STUDIO_TIMEOUT")
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{env_name} must be a number, got {raw!r}") from exc
    if value <= 0:
        raise ConfigurationError(f"{env_name} must be positive")
    return value


def remotion_dir() -> Path:
    override = os.environ.get("STUDIO_REMOTION_DIR")
    path = Path(override).expanduser() if override else REPO_ROOT / "remotion"
    if not path.is_dir():
        raise ConfigurationError(
            f"Remotion project directory not found: {path}",
            hint="set STUDIO_REMOTION_DIR to the repository's remotion/ directory",
        )
    return path


def piper_voices_dir() -> Path | None:
    raw = os.environ.get("STUDIO_PIPER_VOICES_DIR")
    return Path(raw).expanduser() if raw else None


def tool_status(name: str) -> dict[str, object]:
    """Return a non-fatal availability record for a tool."""

    spec = TOOL_SPECS[name]
    path = tool_path(name)
    status: dict[str, object] = {
        "name": name,
        "env": spec.env_var,
        "available": path is not None,
        "path": path,
        "install_hint": spec.install_hint,
        "version": None,
    }
    if path is None:
        return status
    try:
        from studio.process import run_process

        result = run_process(
            [path, *spec.version_args],
            timeout=15,
            check=False,
            tool_hint=spec.install_hint,
        )
        output = (result.stdout or result.stderr).strip().splitlines()
        status["version"] = output[0] if output else None
    except Exception as exc:
        status["version_error"] = str(exc)
    return status
