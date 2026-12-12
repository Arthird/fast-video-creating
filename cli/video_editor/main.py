"""Video Editor CLI: Remotion composition and final FFmpeg encode."""

from __future__ import annotations

import json
from pathlib import Path
from typing import NoReturn

import typer
from rich.console import Console

from blueprint.models import Blueprint
from studio.errors import StudioError
from studio.media import video_info
from studio.paths import ensure_within
from studio.project import ProjectPaths
from studio.video.props import build_montage
from studio.video.renderer import encode_final, produce_montage, render_remotion

app = typer.Typer(
    name="video-editor",
    help="Build Remotion compositions and encode the final video with FFmpeg.",
    no_args_is_help=True,
)
console = Console()
err_console = Console(stderr=True)


def _fail(exc: StudioError) -> NoReturn:
    err_console.print(f"[bold red]error:[/bold red] {exc.render()}")
    raise typer.Exit(exc.exit_code)


def _load(path: Path) -> tuple[ProjectPaths, Blueprint]:
    try:
        project = ProjectPaths.from_path(path)
        return project, project.load_blueprint()
    except StudioError as exc:
        _fail(exc)


def _path(project: ProjectPaths, value: Path | None, default: Path) -> Path:
    candidate = value or default
    if not candidate.is_absolute():
        candidate = project.root / candidate
    try:
        return ensure_within(project.root, candidate, label="output path")
    except StudioError as exc:
        _fail(exc)


@app.command()
def build(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Resolve event timing and write Remotion props plus the public asset dir."""

    paths, blueprint = _load(project)
    try:
        result = build_montage(paths, blueprint)
    except StudioError as exc:
        _fail(exc)
    payload = {
        "props": str(result.props_path),
        "public_dir": str(result.public_dir),
        "fps": result.props.fps,
        "duration_frames": result.props.duration_in_frames,
        "scenes": len(result.props.scenes),
        "overlays": len(result.props.overlays),
        "videos": len(result.props.videos),
        "audio": len(result.props.audio),
        "warnings": result.warnings,
    }
    if as_json:
        console.print_json(json.dumps(payload))
        return
    console.print(f"props: {result.props_path}")
    console.print(f"public: {result.public_dir}")
    console.print(
        f"timeline: {result.props.duration_in_frames} frames @ {result.props.fps}fps  "
        f"scenes={payload['scenes']} overlays={payload['overlays']} "
        f"videos={payload['videos']} audio={payload['audio']}"
    )
    for warning in result.warnings:
        console.print(f"[yellow]warning:[/yellow] {warning}")


@app.command()
def render(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    intermediate: Path | None = typer.Option(
        None,
        "--intermediate",
        help="Intermediate Remotion output (default: renders/montage.mp4)",
    ),
) -> None:
    """Build props and render the composition with Remotion."""

    paths, blueprint = _load(project)
    output = _path(paths, intermediate, paths.renders_dir / "montage.mp4")
    try:
        result = build_montage(paths, blueprint)
        rendered = render_remotion(
            paths,
            result.props,
            result.props_path,
            result.public_dir,
            output,
        )
    except StudioError as exc:
        _fail(exc)
    console.print(f"[green]rendered[/green] {rendered}")


@app.command()
def encode(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    source: Path | None = typer.Option(
        None,
        "--input",
        "-i",
        help="Intermediate video (default: renders/montage.mp4)",
    ),
    out: Path | None = typer.Option(None, "--out", "-o", help="Final video path"),
) -> None:
    """Encode the final deliverable with FFmpeg."""

    paths, blueprint = _load(project)
    input_path = _path(paths, source, paths.renders_dir / "montage.mp4")
    output = _path(
        paths,
        out,
        paths.output_dir / f"{blueprint.project.id}.{blueprint.project.output.container}",
    )
    if not input_path.is_file():
        _fail(
            StudioError(
                f"intermediate video not found: {input_path}",
                hint="run 'video-editor render' first",
            )
        )
    try:
        final = encode_final(paths, input_path, output, blueprint.project.output)
    except StudioError as exc:
        _fail(exc)
    info = video_info(final)
    console.print(
        f"[green]encoded[/green] {final}  {info['width']}x{info['height']}  {info['duration']:.2f}s"
    )


@app.command()
def produce(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Final video path"),
    intermediate: Path | None = typer.Option(
        None,
        "--intermediate",
        help="Intermediate Remotion output (default: renders/montage.mp4)",
    ),
) -> None:
    """Build, render with Remotion, and encode the final video with FFmpeg."""

    paths, blueprint = _load(project)
    final_path = _path(
        paths,
        out,
        paths.output_dir / f"{blueprint.project.id}.{blueprint.project.output.container}",
    )
    intermediate_path = _path(paths, intermediate, paths.renders_dir / "montage.mp4")
    try:
        result = produce_montage(
            paths,
            blueprint,
            output=final_path,
            intermediate=intermediate_path,
        )
    except StudioError as exc:
        _fail(exc)
    info = video_info(result.final)
    console.print(f"props: {result.build.props_path}")
    console.print(f"intermediate: {result.intermediate}")
    console.print(
        f"[green]final[/green] {result.final}  "
        f"{info['width']}x{info['height']}  {info['duration']:.2f}s"
    )
    for warning in result.build.warnings:
        console.print(f"[yellow]warning:[/yellow] {warning}")


def main() -> None:
    try:
        app()
    except StudioError as exc:
        _fail(exc)


if __name__ == "__main__":
    main()
