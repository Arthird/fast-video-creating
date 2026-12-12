"""Remotion render and final FFmpeg encoding."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from blueprint.models import Blueprint, OutputSettings
from studio.config import remotion_dir, require_tool, timeout_for
from studio.errors import ConfigurationError
from studio.media import ffprobe_json, run_ffmpeg, video_info
from studio.paths import ensure_within
from studio.process import run_process
from studio.project import ProjectPaths
from studio.video.models import MainProps
from studio.video.props import BuildResult, build_montage


@dataclass
class ProduceResult:
    build: BuildResult
    intermediate: Path
    final: Path


def render_remotion(
    project: ProjectPaths,
    props: MainProps,
    props_path: Path,
    public_dir: Path,
    output: Path,
    *,
    log_path: Path | None = None,
) -> Path:
    remotion = remotion_dir()
    if not (remotion / "node_modules").is_dir():
        raise ConfigurationError(
            f"Remotion dependencies are not installed in {remotion}",
            hint="run 'npm install' in the remotion/ directory",
        )
    output = ensure_within(project.root, output, label="Remotion output")
    output.parent.mkdir(parents=True, exist_ok=True)
    concurrency = os.environ.get("STUDIO_REMOTION_CONCURRENCY", "2")
    args = [
        require_tool("npx"),
        "--no-install",
        "remotion",
        "render",
        "src/index.ts",
        "Main",
        str(output),
        "--props",
        str(props_path),
        "--public-dir",
        str(public_dir),
        "--codec",
        "h264",
        "--audio-codec",
        "aac",
        "--pixel-format",
        "yuv420p",
        "--crf",
        "12",
        "--x264-preset",
        "medium",
        "--concurrency",
        concurrency,
        "--log",
        "info",
        "--overwrite",
    ]
    run_process(
        args,
        cwd=remotion,
        timeout=timeout_for("npx"),
        log_path=log_path or project.log_path("remotion_render"),
    )
    if not output.is_file() or output.stat().st_size == 0:
        raise ConfigurationError(f"Remotion did not produce a video: {output}")
    return output


def encode_final(
    project: ProjectPaths,
    source: Path,
    output: Path,
    settings: OutputSettings,
    *,
    log_path: Path | None = None,
) -> Path:
    output = ensure_within(project.root, output, label="final output")
    output.parent.mkdir(parents=True, exist_ok=True)
    probe = ffprobe_json(source)
    has_audio = any(stream.get("codec_type") == "audio" for stream in probe.get("streams", []))
    args = [
        "-i",
        str(source),
        "-c:v",
        settings.video_codec,
        "-pix_fmt",
        settings.pixel_format,
    ]
    if settings.video_codec in {"libx264", "libx265"}:
        args.extend(["-preset", "medium", "-crf", str(settings.crf)])
    if has_audio:
        args.extend(
            [
                "-c:a",
                settings.audio_codec,
                "-b:a",
                settings.audio_bitrate,
                "-ar",
                str(settings.audio_sample_rate),
                "-af",
                "loudnorm=I=-16:TP=-1.5:LRA=11",
            ]
        )
    else:
        args.append("-an")
    if settings.container in {"mp4", "mov"}:
        args.extend(["-movflags", "+faststart"])
    args.append(str(output))
    run_ffmpeg(args, log_path=log_path or project.log_path("ffmpeg_final"))
    if not output.is_file() or output.stat().st_size == 0:
        raise ConfigurationError(f"FFmpeg did not produce the final video: {output}")
    video_info(output)
    return output


def produce_montage(
    project: ProjectPaths,
    blueprint: Blueprint,
    *,
    output: Path | None = None,
    intermediate: Path | None = None,
    run_id: str = "montage",
) -> ProduceResult:
    build = build_montage(project, blueprint, run_id=run_id)
    intermediate = intermediate or project.renders_dir / "montage.mp4"
    intermediate = render_remotion(
        project,
        build.props,
        build.props_path,
        build.public_dir,
        intermediate,
    )
    final = output or project.output_dir / (
        f"{blueprint.project.id}.{blueprint.project.output.container}"
    )
    final = encode_final(project, intermediate, final, blueprint.project.output)
    return ProduceResult(build=build, intermediate=intermediate, final=final)
