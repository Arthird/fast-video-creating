"""Voice Pipeline CLI: language-aware TTS, conversion, processing, alignment."""

from __future__ import annotations

import json
from pathlib import Path
from typing import NoReturn

import typer
from rich.console import Console
from rich.table import Table

from blueprint.models import Blueprint
from studio.config import require_tool, tool_status
from studio.errors import StudioError
from studio.project import ProjectPaths
from studio.text import prepare_speech_text
from studio.voice.pipeline import (
    SpeechTarget,
    align_action,
    check_voice_configuration,
    convert_action,
    find_speech_targets,
    process_action,
    run_voice_pipeline,
    synthesize_action,
)
from studio.voice.providers import check_tts_configuration

app = typer.Typer(
    name="voice-pipeline",
    help="Generate, convert, process, and align speech using external tools.",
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


def _targets(
    blueprint: Blueprint,
    action_ids: list[str] | None,
) -> list[SpeechTarget]:
    try:
        return find_speech_targets(blueprint, action_ids)
    except StudioError as exc:
        _fail(exc)


@app.command()
def check(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    verify_tools: bool = typer.Option(
        True,
        "--verify-tools/--no-verify-tools",
        help="Require the configured executables to be installed.",
    ),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Check narration language, provider compatibility, and tool availability."""

    paths, blueprint = _load(project)
    errors, warnings = check_voice_configuration(
        blueprint,
        project_root=paths.root,
        verify_tools=verify_tools,
    )
    if verify_tools:
        try:
            require_tool("ffmpeg")
        except StudioError as exc:
            errors.append(exc.message)

    tools = ["ffmpeg", blueprint.project.voice.tts.provider]
    if blueprint.project.voice.alignment.word_provider == "whisperx":
        tools.append("whisperx")
    if blueprint.project.voice.alignment.viseme_provider == "rhubarb":
        tools.append("rhubarb")
    if blueprint.project.voice.applio.enabled:
        tools.append("applio")
    statuses = [tool_status(name) for name in dict.fromkeys(tools)]

    payload = {
        "project": str(paths.root),
        "language": blueprint.project.language.narration,
        "tts": blueprint.project.voice.tts.model_dump(mode="json"),
        "applio": blueprint.project.voice.applio.model_dump(mode="json"),
        "alignment": blueprint.project.voice.alignment.model_dump(mode="json"),
        "tools": statuses,
        "errors": errors,
        "warnings": warnings,
        "ok": not errors,
    }
    if as_json:
        console.print_json(json.dumps(payload))
    else:
        console.print(
            f"[bold]{blueprint.project.title}[/bold]  narration: "
            f"[cyan]{blueprint.project.language.narration}[/cyan]"
        )
        table = Table(title="Voice tools")
        table.add_column("Tool")
        table.add_column("Available")
        table.add_column("Path")
        table.add_column("Version")
        for status in statuses:
            table.add_row(
                str(status["name"]),
                "yes" if status["available"] else "[red]no[/red]",
                str(status.get("path") or "-"),
                str(status.get("version") or "-"),
            )
        console.print(table)
        for warning in warnings:
            console.print(f"[yellow]warning:[/yellow] {warning}")
        for error in errors:
            console.print(f"[red]error:[/red] {error}")
        if not errors:
            console.print("[green]voice configuration is usable[/green]")
    if errors:
        raise typer.Exit(1)


@app.command()
def plan(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    action: list[str] | None = typer.Option(None, "--action", "-a", help="Speech action ID"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Show the speech actions and their predictable output paths."""

    paths, blueprint = _load(project)
    targets = _targets(blueprint, action)
    errors, warnings = check_voice_configuration(blueprint, project_root=paths.root)
    if errors:
        _fail(StudioError("\n".join(errors)))
    rows = []
    for target in targets:
        directory = paths.audio_action_dir(target.action.id)
        rows.append(
            {
                "action": target.action.id,
                "entity": target.entity_id,
                "text": prepare_speech_text(target.action.data.text),
                "tts_raw": str(directory / "01_tts_raw"),
                "tts_wav": str(directory / "01_tts.wav"),
                "converted_wav": str(directory / "02_converted.wav"),
                "processed_wav": str(directory / "03_processed.wav"),
                "alignment": str(paths.alignment_path(target.action.id)),
            }
        )
    payload = {
        "language": blueprint.project.language.narration,
        "tts": blueprint.project.voice.tts.model_dump(mode="json"),
        "applio": blueprint.project.voice.applio.model_dump(mode="json"),
        "alignment": blueprint.project.voice.alignment.model_dump(mode="json"),
        "actions": rows,
        "warnings": warnings,
    }
    if as_json:
        console.print_json(json.dumps(payload))
        return
    console.print(f"language: {payload['language']}")
    console.print(
        f"tts: {blueprint.project.voice.tts.provider}/{blueprint.project.voice.tts.voice}  "
        f"applio: {'on' if blueprint.project.voice.applio.enabled else 'off'}  "
        f"words: {blueprint.project.voice.alignment.word_provider}  "
        f"visemes: {blueprint.project.voice.alignment.viseme_provider}"
    )
    for row in rows:
        console.print(f"\n[bold]{row['action']}[/bold] ({row['entity']})")
        console.print(f"  text: {row['text']}")
        console.print(f"  output: {row['processed_wav']}")
        console.print(f"  alignment: {row['alignment']}")
    for warning in warnings:
        console.print(f"[yellow]warning:[/yellow] {warning}")


@app.command()
def run(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    action: list[str] | None = typer.Option(None, "--action", "-a", help="Speech action ID"),
) -> None:
    """Run TTS, Applio, fixed processing, and alignment for speech actions."""

    paths, blueprint = _load(project)
    targets = _targets(blueprint, action)
    try:
        manifests = run_voice_pipeline(
            paths,
            blueprint,
            [target.action.id for target in targets],
        )
    except StudioError as exc:
        _fail(exc)
    table = Table(title="Voice pipeline output")
    table.add_column("Action")
    table.add_column("Duration")
    table.add_column("Audio")
    table.add_column("Alignment")
    for manifest in manifests:
        table.add_row(
            manifest.action_id,
            f"{manifest.duration:.2f}s",
            manifest.processed_wav,
            manifest.alignment,
        )
    console.print(table)


@app.command("tts")
def tts_command(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    action: str = typer.Option(..., "--action", "-a", help="Speech action ID"),
) -> None:
    """Generate raw TTS and convert it to a canonical WAV."""

    paths, blueprint = _load(project)
    targets = _targets(blueprint, [action])
    errors, _ = check_tts_configuration(
        blueprint.project.voice.tts,
        blueprint.project.language.narration,
        project_root=paths.root,
        verify_tools=True,
    )
    if errors:
        _fail(StudioError("\n".join(errors)))
    try:
        result = synthesize_action(paths, blueprint, targets[0])
    except StudioError as exc:
        _fail(exc)
    console.print(f"raw: {result.path}")
    console.print(f"wav: {paths.audio_action_dir(action) / '01_tts.wav'}")


@app.command()
def convert(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    action: str = typer.Option(..., "--action", "-a", help="Speech action ID"),
    source: Path | None = typer.Option(None, "--source", help="Override input WAV"),
) -> None:
    """Apply Applio voice conversion (or copy when conversion is disabled)."""

    paths, blueprint = _load(project)
    targets = _targets(blueprint, [action])
    errors, _ = check_voice_configuration(blueprint, project_root=paths.root, verify_tools=True)
    if errors:
        _fail(StudioError("\n".join(errors)))
    try:
        output = convert_action(paths, blueprint, targets[0], source=source)
    except StudioError as exc:
        _fail(exc)
    console.print(output)


@app.command()
def process(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    action: str = typer.Option(..., "--action", "-a", help="Speech action ID"),
    source: Path | None = typer.Option(None, "--source", help="Override input WAV"),
) -> None:
    """Apply the fixed FFmpeg audio-processing chain."""

    paths, blueprint = _load(project)
    targets = _targets(blueprint, [action])
    try:
        output = process_action(paths, targets[0], source=source)
    except StudioError as exc:
        _fail(exc)
    console.print(output)


@app.command()
def align(
    project: Path = typer.Argument(Path("."), help="Project directory"),
    action: str = typer.Option(..., "--action", "-a", help="Speech action ID"),
    audio: Path | None = typer.Option(None, "--audio", help="Override input WAV"),
) -> None:
    """Align the final audio and export word timings and visemes."""

    paths, blueprint = _load(project)
    targets = _targets(blueprint, [action])
    try:
        result = align_action(paths, blueprint, targets[0], audio=audio)
    except StudioError as exc:
        _fail(exc)
    console.print(
        f"alignment: {paths.alignment_path(action)}  "
        f"words={len(result.words)} visemes={len(result.visemes)}"
    )


def main() -> None:
    try:
        app()
    except StudioError as exc:
        _fail(exc)


if __name__ == "__main__":
    main()
