"""Thin FFmpeg/ffprobe integration."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from studio.config import require_tool, timeout_for
from studio.errors import MediaError
from studio.process import run_process


def ffprobe_json(path: Path, *, log_path: Path | None = None) -> dict[str, Any]:
    if not path.is_file():
        raise MediaError(f"media file does not exist: {path}")
    result = run_process(
        [
            require_tool("ffprobe"),
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        timeout=timeout_for("ffprobe"),
        log_path=log_path,
    )
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise MediaError(f"ffprobe returned invalid JSON for {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise MediaError(f"ffprobe returned an unexpected result for {path}")
    return data


def media_duration(path: Path, *, log_path: Path | None = None) -> float:
    data = ffprobe_json(path, log_path=log_path)
    duration = _float_or_none(data.get("format", {}).get("duration"))
    if duration is not None and duration > 0:
        return duration
    for stream in data.get("streams", []):
        duration = _float_or_none(stream.get("duration"))
        if duration is not None and duration > 0:
            return duration
    raise MediaError(f"cannot determine duration of {path}")


def audio_duration(path: Path, *, log_path: Path | None = None) -> float:
    data = ffprobe_json(path, log_path=log_path)
    streams = [stream for stream in data.get("streams", []) if stream.get("codec_type") == "audio"]
    if not streams:
        raise MediaError(f"file has no audio stream: {path}")
    return media_duration(path, log_path=log_path)


def video_info(path: Path, *, log_path: Path | None = None) -> dict[str, Any]:
    data = ffprobe_json(path, log_path=log_path)
    streams = [stream for stream in data.get("streams", []) if stream.get("codec_type") == "video"]
    if not streams:
        raise MediaError(f"file has no video stream: {path}")
    stream = streams[0]
    return {
        "path": str(path),
        "duration": media_duration(path, log_path=log_path),
        "width": int(stream.get("width", 0)),
        "height": int(stream.get("height", 0)),
        "codec": stream.get("codec_name"),
        "fps": _parse_fps(stream.get("avg_frame_rate") or stream.get("r_frame_rate")),
        "has_audio": any(
            candidate.get("codec_type") == "audio" for candidate in data.get("streams", [])
        ),
    }


def run_ffmpeg(
    args: Sequence[str],
    *,
    log_path: Path | None = None,
    timeout: float | None = None,
) -> None:
    run_process(
        [require_tool("ffmpeg"), "-hide_banner", "-y", *args],
        timeout=timeout if timeout is not None else timeout_for("ffmpeg"),
        log_path=log_path,
    )


def _float_or_none(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_fps(value: Any) -> float | None:
    if not isinstance(value, str) or "/" not in value:
        return _float_or_none(value)
    numerator, denominator = value.split("/", 1)
    try:
        num = float(numerator)
        den = float(denominator)
    except ValueError:
        return None
    if den == 0:
        return None
    return num / den
