from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from cli.blueprint.main import app as blueprint_app
from cli.character_scene.main import app as character_app
from cli.video_editor.main import app as video_app
from cli.voice_pipeline.main import app as voice_app
from studio.blender.models import BlenderSceneSpec
from studio.video.models import MainProps
from studio.video.props import BuildResult
from studio.voice.models import AlignmentResult, VoiceManifest

runner = CliRunner()


def _manifest() -> VoiceManifest:
    return VoiceManifest(
        action_id="speech_001",
        text="hello",
        language="en-US",
        tts_provider="mock",
        tts_voice="mock",
        applio_enabled=False,
        alignment_word_provider="mock",
        alignment_viseme_provider="mock",
        raw_tts="a",
        tts_wav="b",
        converted_wav="c",
        processed_wav="d",
        alignment="e",
        duration=1.0,
    )


def _build(project) -> BuildResult:
    props = MainProps(
        width=320,
        height=240,
        fps=30,
        duration_in_frames=30,
        scenes=[],
        overlays=[],
        videos=[],
        audio=[],
        fonts=[],
    )
    return BuildResult(
        props=props,
        props_path=project.root / "props.json",
        public_dir=project.root / "public",
        workspace=project.root,
    )


def test_voice_check_json(project) -> None:
    result = runner.invoke(
        voice_app,
        ["check", str(project.root), "--no-verify-tools", "--json"],
    )
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["language"] == "en-US"


def test_voice_check_missing_tools(project, monkeypatch) -> None:
    monkeypatch.setenv("STUDIO_EDGE_TTS_BIN", "/missing/edge-tts")
    monkeypatch.setenv("STUDIO_WHISPERX_BIN", "/missing/whisperx")
    monkeypatch.setenv("STUDIO_RHUBARB_BIN", "/missing/rhubarb")
    result = runner.invoke(voice_app, ["check", str(project.root)])
    assert result.exit_code == 1


def test_voice_run(project, monkeypatch) -> None:
    import cli.voice_pipeline.main as voice_main

    monkeypatch.setattr(voice_main, "run_voice_pipeline", lambda *a, **k: [_manifest()])
    result = runner.invoke(voice_app, ["run", str(project.root), "--action", "speech_001"])
    assert result.exit_code == 0, result.output
    assert "speech_001" in result.output


def test_voice_tts_command(project, monkeypatch) -> None:
    import cli.voice_pipeline.main as voice_main
    from studio.voice.providers import TTSResult

    monkeypatch.setattr(voice_main, "check_tts_configuration", lambda *a, **k: ([], []))
    monkeypatch.setattr(
        voice_main,
        "synthesize_action",
        lambda *a, **k: TTSResult(project.root / "raw.wav", "mock", "mock", []),
    )
    result = runner.invoke(voice_app, ["tts", str(project.root), "--action", "speech_001"])
    assert result.exit_code == 0, result.output


def test_voice_convert_process_align(project, monkeypatch) -> None:
    import cli.voice_pipeline.main as voice_main

    monkeypatch.setattr(voice_main, "check_voice_configuration", lambda *a, **k: ([], []))
    monkeypatch.setattr(voice_main, "convert_action", lambda *a, **k: project.root / "c.wav")
    monkeypatch.setattr(voice_main, "process_action", lambda *a, **k: project.root / "p.wav")
    monkeypatch.setattr(
        voice_main,
        "align_action",
        lambda *a, **k: AlignmentResult(language="en-US", audio="a", duration=1.0),
    )
    for command in ("convert", "process", "align"):
        result = runner.invoke(voice_app, [command, str(project.root), "--action", "speech_001"])
        assert result.exit_code == 0, result.output


def test_character_render_and_render_all(project, monkeypatch) -> None:
    import cli.character_scene.main as character_main

    spec = BlenderSceneSpec(
        project_id="example_project",
        scene_id="scene_01",
        output=str(project.root / "renders/scenes/scene_01.mp4"),
        width=320,
        height=240,
        fps=24,
        frame_end=24,
    )
    monkeypatch.setattr(
        character_main,
        "render_scene",
        lambda *a, **k: (spec, project.root / "renders/scenes/scene_01.mp4"),
    )
    result = runner.invoke(character_app, ["render", str(project.root)])
    assert result.exit_code == 0, result.output
    result = runner.invoke(character_app, ["render-all", str(project.root)])
    assert result.exit_code == 0, result.output


def test_character_list_without_scenes(project, blueprint_dict) -> None:
    blueprint_dict["scenes"] = {}
    (project.root / "blueprint.json").write_text(json.dumps(blueprint_dict))
    result = runner.invoke(character_app, ["list", str(project.root)])
    assert result.exit_code == 0
    assert "implicit" in result.output


def test_video_build_json(project, monkeypatch) -> None:
    import cli.video_editor.main as video_main

    build = _build(project)
    monkeypatch.setattr(video_main, "build_montage", lambda *a, **k: build)
    result = runner.invoke(video_app, ["build", str(project.root), "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["fps"] == 30


def test_video_render_encode_produce(project, monkeypatch) -> None:
    import cli.video_editor.main as video_main

    build = _build(project)
    monkeypatch.setattr(video_main, "build_montage", lambda *a, **k: build)
    monkeypatch.setattr(
        video_main,
        "render_remotion",
        lambda *a, **k: project.root / "renders/montage.mp4",
    )
    result = runner.invoke(video_app, ["render", str(project.root)])
    assert result.exit_code == 0, result.output

    source = project.root / "renders/montage.mp4"
    source.write_bytes(b"video")
    monkeypatch.setattr(
        video_main,
        "encode_final",
        lambda *a, **k: project.root / "output/final.mp4",
    )
    monkeypatch.setattr(
        video_main,
        "video_info",
        lambda path: {"width": 1280, "height": 720, "duration": 1.0},
    )
    result = runner.invoke(
        video_app,
        ["encode", str(project.root), "--input", str(source)],
    )
    assert result.exit_code == 0, result.output

    from studio.video.renderer import ProduceResult

    monkeypatch.setattr(
        video_main,
        "produce_montage",
        lambda *a, **k: ProduceResult(
            build=build,
            intermediate=source,
            final=project.root / "output/final.mp4",
        ),
    )
    result = runner.invoke(video_app, ["produce", str(project.root)])
    assert result.exit_code == 0, result.output


def test_blueprint_validate_json(project) -> None:
    result = runner.invoke(blueprint_app, ["validate", str(project.root), "--json"])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["valid"] is True


def test_blueprint_inspect_plain(project) -> None:
    result = runner.invoke(blueprint_app, ["inspect", str(project.root)])
    assert result.exit_code == 0
    assert "Example Video" in result.output


def test_blueprint_graph_formats(project) -> None:
    mermaid = runner.invoke(blueprint_app, ["graph", str(project.root)])
    assert mermaid.exit_code == 0
    assert "flowchart" in mermaid.output
    dot = runner.invoke(blueprint_app, ["graph", str(project.root), "--format", "dot"])
    assert dot.exit_code == 0
    assert "digraph" in dot.output


def test_blueprint_resolve_stdout(project) -> None:
    result = runner.invoke(blueprint_app, ["resolve", str(project.root)])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["project_id"] == "example_project"


def test_blueprint_init_force(tmp_path: Path) -> None:
    target = tmp_path / "p"
    target.mkdir()
    (target / "x").write_text("x")
    result = runner.invoke(
        blueprint_app,
        ["init", str(target), "--language", "en-US", "--force"],
    )
    assert result.exit_code == 0, result.output


def test_blueprint_invalid_project(tmp_path: Path) -> None:
    result = runner.invoke(blueprint_app, ["validate", str(tmp_path / "missing")])
    assert result.exit_code == 1


def test_blueprint_graph_rejects_outside_project(project, tmp_path: Path) -> None:
    result = runner.invoke(
        blueprint_app,
        ["graph", str(project.root), "--out", str(tmp_path / "outside.json")],
    )
    assert result.exit_code == 1
    assert "outside" in result.output.lower()
