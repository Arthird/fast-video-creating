from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from cli.blueprint.main import app as blueprint_app
from cli.character_scene.main import app as character_app
from cli.video_editor.main import app as video_app
from cli.voice_pipeline.main import app as voice_app

runner = CliRunner()


def test_blueprint_validate_valid(project) -> None:
    result = runner.invoke(blueprint_app, ["validate", str(project.root)])
    assert result.exit_code == 0, result.output
    assert "valid" in result.output


def test_blueprint_validate_invalid(project, blueprint_dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][0]["start"] = "missing.start"
    (project.root / "blueprint.json").write_text(json.dumps(blueprint_dict))
    result = runner.invoke(blueprint_app, ["validate", str(project.root)])
    assert result.exit_code == 1
    assert "unknown_event" in result.output


def test_blueprint_inspect_json(project) -> None:
    result = runner.invoke(blueprint_app, ["inspect", str(project.root), "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["project"]["id"] == "example_project"
    assert payload["actions"]["speech"] == 2


def test_blueprint_graph_json(project) -> None:
    result = runner.invoke(blueprint_app, ["graph", str(project.root), "--format", "json"])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert "speech_001" in payload["order"]
    assert payload["edges"]


def test_blueprint_resolve_writes_file(project, tmp_path: Path) -> None:
    output = project.root / "resolved.json"
    result = runner.invoke(
        blueprint_app,
        ["resolve", str(project.root), "--out", str(output)],
    )
    assert result.exit_code == 0
    payload = json.loads(output.read_text())
    assert payload["project_id"] == "example_project"


def test_blueprint_schema_check() -> None:
    result = runner.invoke(blueprint_app, ["schema", "--check"])
    assert result.exit_code == 0, result.output


def test_blueprint_init(tmp_path: Path) -> None:
    target = tmp_path / "new_project"
    result = runner.invoke(
        blueprint_app,
        ["init", str(target), "--language", "en-US", "--id", "new_project"],
    )
    assert result.exit_code == 0, result.output
    assert (target / "blueprint.json").is_file()
    assert (target / "PROJECT_BRIEF.md").is_file()
    validate = runner.invoke(blueprint_app, ["validate", str(target)])
    assert validate.exit_code == 0, validate.output


def test_blueprint_init_requires_language(tmp_path: Path) -> None:
    result = runner.invoke(blueprint_app, ["init", str(tmp_path / "p")])
    assert result.exit_code == 1
    assert "language" in result.output.lower()


def test_blueprint_init_rejects_voice_language_mismatch(tmp_path: Path) -> None:
    result = runner.invoke(
        blueprint_app,
        [
            "init",
            str(tmp_path / "p"),
            "--language",
            "en-US",
            "--voice",
            "fr-FR-DeniseNeural",
        ],
    )
    assert result.exit_code == 1
    assert "compatible" in result.output


def test_voice_check_without_tools(project) -> None:
    result = runner.invoke(
        voice_app,
        ["check", str(project.root), "--no-verify-tools"],
    )
    assert result.exit_code == 0, result.output
    assert "en-US" in result.output


def test_voice_plan(project) -> None:
    result = runner.invoke(voice_app, ["plan", str(project.root), "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert [row["action"] for row in payload["actions"]] == ["speech_001", "speech_002"]


def test_character_list(project) -> None:
    result = runner.invoke(character_app, ["list", str(project.root)])
    assert result.exit_code == 0
    assert "scene_01" in result.output


def test_character_spec(project, monkeypatch) -> None:
    from studio.blender import spec as spec_module

    monkeypatch.setattr(spec_module, "media_duration", lambda path: 2.0)
    for action_id in ("speech_001", "speech_002"):
        path = project.alignment_path(action_id)
        path.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "language": "en-US",
                    "audio": "a.wav",
                    "duration": 2.0,
                    "words": [],
                    "visemes": [{"viseme": "A", "start": 0.0, "end": 1.0}],
                }
            )
        )
    result = runner.invoke(character_app, ["spec", str(project.root)])
    assert result.exit_code == 0, result.output
    assert (project.root / "scenes" / "scene_01.json").is_file()


def test_video_build(project, monkeypatch) -> None:
    from studio.video import props as props_module

    scene = project.scene_render_path("scene_01")
    scene.parent.mkdir(parents=True, exist_ok=True)
    scene.write_bytes(b"scene")
    monkeypatch.setattr(
        props_module,
        "media_duration",
        lambda path: 1.5 if Path(path).name == "video_clip.mp4" else 2.0,
    )
    monkeypatch.setattr(
        props_module,
        "video_info",
        lambda path: {"duration": 4.0, "width": 1280, "height": 720},
    )
    result = runner.invoke(video_app, ["build", str(project.root)])
    assert result.exit_code == 0, result.output
    assert "props:" in result.output
