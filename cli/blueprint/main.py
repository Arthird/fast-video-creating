"""Blueprint CLI: validate, inspect, graph, resolve, schema, init."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, NoReturn, cast

import typer
from rich.console import Console
from rich.table import Table

from blueprint.graph import EventGraph, GraphError
from blueprint.models import Blueprint, TTSConfig
from blueprint.schema import check_schema, schema_text, write_schema
from blueprint.validation import validate_blueprint
from studio.errors import StudioError
from studio.paths import atomic_write_text, ensure_within, safe_name
from studio.project import ProjectPaths
from studio.templates import initialize_project
from studio.voice.providers import check_tts_configuration

app = typer.Typer(
    name="blueprint",
    help="Validate, inspect, and resolve the event-driven production Blueprint.",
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


@app.command()
def validate(
    path: Path = typer.Argument(Path("."), help="Project directory or blueprint.json"),
    check_files: bool = typer.Option(
        False,
        "--check-files/--no-check-files",
        help="Also require every asset path to exist inside the project.",
    ),
    as_json: bool = typer.Option(False, "--json", help="Print machine-readable results."),
) -> None:
    """Validate structure, references, events, assets, and cycles."""

    project, blueprint = _load(path)
    result = validate_blueprint(
        blueprint,
        project_root=project.root,
        check_files=check_files,
    )
    if as_json:
        console.print_json(json.dumps(result.to_dict()))
    else:
        if result.valid:
            console.print(
                f"[green]valid[/green] {project.blueprint_path} ({len(result.warnings)} warning(s))"
            )
        else:
            console.print(
                f"[bold red]invalid[/bold red] {project.blueprint_path} "
                f"({len(result.errors)} error(s), {len(result.warnings)} warning(s))"
            )
        if result.issues:
            table = Table(title="Validation issues", show_lines=True)
            table.add_column("Severity", style="bold")
            table.add_column("Code")
            table.add_column("Path")
            table.add_column("Message")
            for issue in result.issues:
                style = "red" if issue.severity == "error" else "yellow"
                table.add_row(
                    f"[{style}]{issue.severity}[/{style}]",
                    issue.code,
                    issue.path,
                    issue.message,
                )
            console.print(table)
    if not result.valid:
        raise typer.Exit(1)


@app.command()
def inspect(
    path: Path = typer.Argument(Path("."), help="Project directory or blueprint.json"),
    as_json: bool = typer.Option(False, "--json", help="Print machine-readable summary."),
) -> None:
    """Show a concise summary of the project and its production entities."""

    project, blueprint = _load(path)
    result = validate_blueprint(blueprint, project_root=project.root)
    action_counts: dict[str, int] = {}
    entity_counts: dict[str, int] = {}
    for entity in blueprint.entities.values():
        entity_counts[entity.kind] = entity_counts.get(entity.kind, 0) + 1
        for action in entity.actions:
            action_counts[action.type] = action_counts.get(action.type, 0) + 1
    asset_counts: dict[str, int] = {}
    for asset in blueprint.assets.values():
        asset_counts[asset.kind] = asset_counts.get(asset.kind, 0) + 1

    summary: dict[str, Any] = {
        "project": {
            "id": blueprint.project.id,
            "title": blueprint.project.title,
            "language": blueprint.project.language.narration,
            "resolution": (f"{blueprint.project.output.width}x{blueprint.project.output.height}"),
            "fps": blueprint.project.output.fps,
        },
        "voice": blueprint.project.voice.model_dump(mode="json"),
        "assets": asset_counts,
        "entities": entity_counts,
        "actions": action_counts,
        "scenes": list(blueprint.scenes),
        "valid": result.valid,
        "errors": len(result.errors),
        "warnings": len(result.warnings),
    }
    if as_json:
        console.print_json(json.dumps(summary))
        return

    console.print(f"[bold]{summary['project']['title']}[/bold]  ({summary['project']['id']})")
    console.print(
        f"language: {summary['project']['language']}  "
        f"resolution: {summary['project']['resolution']}  fps: {summary['project']['fps']}"
    )
    console.print(
        "voice: "
        f"{blueprint.project.voice.tts.provider}/{blueprint.project.voice.tts.voice}  "
        f"applio={'on' if blueprint.project.voice.applio.enabled else 'off'}  "
        f"words={blueprint.project.voice.alignment.word_provider}  "
        f"visemes={blueprint.project.voice.alignment.viseme_provider}"
    )
    if asset_counts:
        console.print("assets: " + ", ".join(f"{k}={v}" for k, v in sorted(asset_counts.items())))
    if entity_counts:
        console.print(
            "entities: " + ", ".join(f"{k}={v}" for k, v in sorted(entity_counts.items()))
        )
    if action_counts:
        console.print("actions: " + ", ".join(f"{k}={v}" for k, v in sorted(action_counts.items())))
    console.print(
        f"scenes: {', '.join(summary['scenes']) if summary['scenes'] else '(implicit main)'}"
    )
    if result.valid:
        console.print(f"[green]valid[/green] ({len(result.warnings)} warning(s))")
    else:
        console.print(f"[red]invalid[/red] ({len(result.errors)} error(s))")


@app.command()
def graph(
    path: Path = typer.Argument(Path("."), help="Project directory or blueprint.json"),
    format: str = typer.Option("mermaid", "--format", "-f", help="mermaid, dot, or json"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Write to a file"),
) -> None:
    """Display the event dependency graph."""

    project, blueprint = _load(path)
    result = validate_blueprint(blueprint, project_root=project.root)
    if not result.valid:
        for issue in result.errors:
            err_console.print(f"[red]{issue}[/red]")
        raise typer.Exit(1)
    try:
        event_graph = EventGraph.from_blueprint(blueprint)
        if format == "json":
            payload = event_graph.to_dict()
            payload["project_id"] = blueprint.project.id
            rendered = json.dumps(payload, indent=2) + "\n"
        elif format == "mermaid":
            rendered = event_graph.mermaid()
        elif format == "dot":
            rendered = event_graph.dot()
        else:
            raise typer.BadParameter("format must be mermaid, dot, or json")
    except GraphError as exc:
        _fail(StudioError(str(exc)))
    if out is not None:
        try:
            destination = ensure_within(project.root, out, label="graph output")
        except StudioError as exc:
            _fail(exc)
        atomic_write_text(destination, rendered)
        console.print(f"wrote {destination}")
    else:
        sys.stdout.write(rendered)


@app.command()
def resolve(
    path: Path = typer.Argument(Path("."), help="Project directory or blueprint.json"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Write JSON to a file"),
) -> None:
    """Resolve event dependencies into a deterministic execution graph.

    No absolute durations or timestamps are produced; those depend on real media
    and are resolved by the execution CLIs.
    """

    project, blueprint = _load(path)
    result = validate_blueprint(blueprint, project_root=project.root)
    if not result.valid:
        for issue in result.errors:
            err_console.print(f"[red]{issue}[/red]")
        raise typer.Exit(1)
    try:
        event_graph = EventGraph.from_blueprint(blueprint)
        payload = event_graph.to_dict()
        payload["project_id"] = blueprint.project.id
    except GraphError as exc:
        _fail(StudioError(str(exc)))
    rendered = json.dumps(payload, indent=2) + "\n"
    if out is not None:
        try:
            destination = ensure_within(project.root, out, label="resolve output")
        except StudioError as exc:
            _fail(exc)
        atomic_write_text(destination, rendered)
        console.print(f"wrote {destination}")
    else:
        sys.stdout.write(rendered)


@app.command()
def schema(
    write: bool = typer.Option(False, "--write", help="Regenerate blueprint/schema.json"),
    check: bool = typer.Option(False, "--check", help="Fail if schema.json is stale"),
) -> None:
    """Print, write, or check the generated JSON Schema."""

    if write and check:
        raise typer.BadParameter("use either --write or --check")
    if write:
        path = write_schema()
        console.print(f"wrote {path}")
        return
    if check:
        if check_schema():
            console.print("[green]schema is current[/green]")
            return
        err_console.print("[red]schema.json is stale[/red]; run 'blueprint schema --write'")
        raise typer.Exit(1)
    sys.stdout.write(schema_text())


@app.command()
def init(
    directory: Path = typer.Argument(..., help="Project directory to create"),
    project_id: str | None = typer.Option(None, "--id", help="Project identifier"),
    title: str | None = typer.Option(None, "--title", help="Human-readable title"),
    language: str | None = typer.Option(
        None,
        "--language",
        help="Narration language, e.g. en-US, fr-FR, ja-JP",
    ),
    voice: str | None = typer.Option(
        None,
        "--voice",
        help="TTS voice name; required unless the language has a safe default",
    ),
    tts_provider: str = typer.Option("edge-tts", "--tts-provider"),
    force: bool = typer.Option(False, "--force", help="Allow a non-empty directory"),
) -> None:
    """Create a minimal project with a valid Blueprint and state files."""

    if not language:
        _fail(
            StudioError(
                "the narration language is required",
                hint="pass --language en-US (or the language of the production)",
            )
        )
    resolved_id = project_id or safe_name(directory.name, fallback="project")
    resolved_title = title or resolved_id
    resolved_voice = voice or ("en-US-AriaNeural" if language.lower().startswith("en") else None)
    if resolved_voice is None:
        _fail(
            StudioError(
                f"a voice is required for narration language '{language}'",
                hint="pass --voice with a voice that supports that language",
            )
        )
    errors, warnings = check_tts_configuration(
        # Constructing through the model keeps validation in one place.
        TTSConfig(provider=cast(Any, tts_provider), voice=resolved_voice),
        language,
    )
    if errors:
        _fail(StudioError("\n".join(errors)))
    try:
        blueprint = initialize_project(
            directory,
            project_id=resolved_id,
            title=resolved_title,
            language=language,
            voice=resolved_voice,
            tts_provider=tts_provider,
            force=force,
        )
    except FileExistsError as exc:
        _fail(StudioError(str(exc), hint="use --force to initialize anyway"))
    console.print(f"[green]created[/green] {directory.resolve()}")
    console.print(f"blueprint: {directory.resolve() / 'blueprint.json'}")
    console.print(
        f"language: {blueprint.project.language.narration}  voice: "
        f"{blueprint.project.voice.tts.provider}/{blueprint.project.voice.tts.voice}"
    )
    for warning in warnings:
        console.print(f"[yellow]warning:[/yellow] {warning}")


def main() -> None:
    try:
        app()
    except StudioError as exc:
        _fail(exc)


if __name__ == "__main__":
    main()
