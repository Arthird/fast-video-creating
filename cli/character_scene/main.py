"""Character Scene CLI: build Blender scene specs and render them."""

from __future__ import annotations

from pathlib import Path
from typing import NoReturn

import typer
from rich.console import Console
from rich.table import Table

from blueprint.models import Blueprint
from studio.blender.runner import render_scene
from studio.blender.spec import build_scene_spec
from studio.errors import StudioError
from studio.paths import ensure_within
from studio.project import ProjectPaths

app = typer.Typer(
    name="character-scene",
    help="Assemble and render character scenes with Blender.",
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


def _output(project: ProjectPaths, value: Path | None) -> Path | None:
    if value is None:
        return None
    candidate = value if value.is_absolute() else project.root / value
    try:
        return ensure_within(project.root, candidate, label="render output")
    except StudioError as exc:
        _fail(exc)


@app.command("list")
def list_scenes(
    project: Path = typer.Argument(Path("."), help="Project directory"),
) -> None:
    """List declared scenes (or the implicit main scene)."""

    _paths, blueprint = _load(project)
    if not blueprint.scenes:
        console.print("no declared scenes; the implicit 'main' scene covers start..end")
        return
    table = Table(title="Scenes")
    table.add_column("Scene")
    table.add_column("Characters")
    table.add_column("Environment")
    table.add_column("Camera")
    table.add_column("Start")
    table.add_column("End")
    for scene_id, scene in blueprint.scenes.items():
        table.add_row(
            scene_id,
            ", ".join(scene.characters) or "-",
            scene.environment or "-",
            scene.camera or "-",
            scene.start,
            scene.end,
        )
    console.print(table)


@app.command()
def spec(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    scene: str | None = typer.Option(None, "--scene", "-s", help="Scene ID"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Scene render output path"),
) -> None:
    """Build the Blender scene specification without rendering."""

    paths, blueprint = _load(project)
    try:
        built = build_scene_spec(
            paths,
            blueprint,
            scene_id=scene,
            output=_output(paths, out),
        )
    except StudioError as exc:
        _fail(exc)
    console.print(f"scene: {built.scene_id}")
    console.print(f"spec: {paths.scene_spec_path(built.scene_id)}")
    console.print(f"output: {built.output}")
    console.print(
        f"frames: {built.frame_start}..{built.frame_end} @ {built.fps}fps  "
        f"characters: {len(built.characters)}"
    )
    for warning in built.warnings:
        console.print(f"[yellow]warning:[/yellow] {warning}")


@app.command()
def render(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    scene: str | None = typer.Option(None, "--scene", "-s", help="Scene ID"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Scene render output path"),
) -> None:
    """Build the scene spec and render it with Blender."""

    paths, blueprint = _load(project)
    try:
        built, output = render_scene(
            paths,
            blueprint,
            scene_id=scene,
            output=_output(paths, out),
        )
    except StudioError as exc:
        _fail(exc)
    console.print(f"[green]rendered[/green] {built.scene_id} -> {output}")


@app.command("render-all")
def render_all(
    project: Path = typer.Argument(Path("."), help="Project directory"),
) -> None:
    """Render every declared scene (or the implicit main scene)."""

    paths, blueprint = _load(project)
    if blueprint.scenes:
        scene_ids: list[str | None] = list(blueprint.scenes)
    else:
        scene_ids = [None]
    rendered = []
    for scene_id in scene_ids:
        try:
            built, output = render_scene(paths, blueprint, scene_id=scene_id)
        except StudioError as exc:
            _fail(exc)
        rendered.append((built.scene_id, output))
    for scene_id, output in rendered:
        console.print(f"[green]rendered[/green] {scene_id} -> {output}")


def main() -> None:
    try:
        app()
    except StudioError as exc:
        _fail(exc)


if __name__ == "__main__":
    main()
