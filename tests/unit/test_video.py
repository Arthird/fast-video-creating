from __future__ import annotations

import sys
from pathlib import Path

import pytest

from studio.errors import MediaError
from studio.video import props as props_module
from studio.video import renderer as renderer_module
from studio.video.props import build_montage
from studio.video.renderer import encode_final, render_remotion


def _fake_duration(path: Path) -> float:
    name = Path(path).name
    return {
        "speech_001.wav": 2.0,
        "speech_002.wav": 2.0,
        "sfx_whoosh.wav": 0.5,
        "video_clip.mp4": 1.5,
        "music_theme.wav": 8.0,
    }.get(name, 1.0)


def _scene(project) -> Path:
    path = project.scene_render_path("scene_01")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"scene")
    return path


def test_build_montage_props(project, blueprint, monkeypatch) -> None:
    _scene(project)
    monkeypatch.setattr(props_module, "media_duration", _fake_duration)
    monkeypatch.setattr(
        props_module,
        "video_info",
        lambda path: {"duration": 4.0, "width": 1280, "height": 720},
    )
    result = build_montage(project, blueprint)
    assert result.props.fps == 30
    assert result.props.duration_in_frames == 120
    assert len(result.props.scenes) == 1
    assert result.props.scenes[0].src == "scene_scene_01.mp4"
    assert result.props.scenes[0].duration_in_frames == 120
    assert len(result.props.overlays) == 1
    assert result.props.overlays[0].kind == "text"
    assert result.props.overlays[0].font_family == "StudioFont_font_main"
    assert len(result.props.videos) == 1
    assert len(result.props.effects) == 1
    assert result.props.effects[0].effect == "vignette"
    assert len(result.props.audio) == 4
    music = next(clip for clip in result.props.audio if clip.id == "music_001")
    assert music.loop is True
    assert music.fade_in_frames == 15
    assert music.fade_out_frames == 30
    assert result.props.fonts[0].family == "StudioFont_font_main"
    assert (result.public_dir / "scene_scene_01.mp4").is_file()
    assert (result.public_dir / "font_font_main.ttf").is_file()
    assert result.props_path.is_file()


def test_missing_scene_render_is_an_error(project, blueprint, monkeypatch) -> None:
    monkeypatch.setattr(props_module, "media_duration", _fake_duration)
    with pytest.raises(MediaError):
        build_montage(project, blueprint)


def test_short_scene_render_is_an_error(project, blueprint, monkeypatch) -> None:
    _scene(project)
    monkeypatch.setattr(props_module, "media_duration", _fake_duration)
    monkeypatch.setattr(
        props_module,
        "video_info",
        lambda path: {"duration": 2.0, "width": 1280, "height": 720},
    )
    with pytest.raises(MediaError):
        build_montage(project, blueprint)


def test_encode_final_builds_ffmpeg_command(project, blueprint, monkeypatch, tmp_path) -> None:
    source = project.renders_dir / "montage.mp4"
    source.write_bytes(b"video")
    output = project.output_dir / "final.mp4"
    captured: dict = {}

    monkeypatch.setattr(
        renderer_module,
        "ffprobe_json",
        lambda path: {"streams": [{"codec_type": "audio"}, {"codec_type": "video"}]},
    )

    def fake_ffmpeg(args, log_path=None, timeout=None):
        captured["args"] = list(args)
        Path(args[-1]).write_bytes(b"final")

    monkeypatch.setattr(renderer_module, "run_ffmpeg", fake_ffmpeg)
    monkeypatch.setattr(
        renderer_module,
        "video_info",
        lambda path: {"width": 1280, "height": 720, "duration": 4.0},
    )
    final = encode_final(project, source, output, blueprint.project.output)
    args = captured["args"]
    assert "-c:v" in args
    assert "libx264" in args
    assert "-crf" in args
    assert "18" in args
    assert "-af" in args
    assert str(final) in args


def test_encode_final_without_audio(project, blueprint, monkeypatch) -> None:
    source = project.renders_dir / "montage.mp4"
    source.write_bytes(b"video")
    output = project.output_dir / "silent.mp4"
    captured: dict = {}
    monkeypatch.setattr(
        renderer_module,
        "ffprobe_json",
        lambda path: {"streams": [{"codec_type": "video"}]},
    )

    def fake_ffmpeg(args, log_path=None, timeout=None):
        captured.update(args=list(args))
        Path(args[-1]).write_bytes(b"final")

    monkeypatch.setattr(renderer_module, "run_ffmpeg", fake_ffmpeg)
    monkeypatch.setattr(
        renderer_module,
        "video_info",
        lambda path: {"width": 1280, "height": 720, "duration": 4.0},
    )
    encode_final(project, source, output, blueprint.project.output)
    assert "-an" in captured["args"]
    assert "-af" not in captured["args"]


def test_render_remotion_invokes_npx(project, blueprint, monkeypatch, tmp_path) -> None:
    remotion = tmp_path / "remotion"
    (remotion / "node_modules").mkdir(parents=True)
    (remotion / "src").mkdir()
    script = tmp_path / "npx"
    script.write_text(
        f"#!{sys.executable}\n"
        "import sys, pathlib\n"
        "args = sys.argv[1:]\n"
        "out = pathlib.Path(args[args.index('Main') + 1])\n"
        "out.parent.mkdir(parents=True, exist_ok=True)\n"
        "out.write_bytes(b'video')\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    monkeypatch.setenv("STUDIO_NPX_BIN", str(script))
    monkeypatch.setenv("STUDIO_REMOTION_DIR", str(remotion))
    from studio.video.models import MainProps

    main_props = MainProps(
        width=320,
        height=240,
        fps=24,
        duration_in_frames=24,
        scenes=[],
        overlays=[],
        videos=[],
        audio=[],
        fonts=[],
    )
    props_path = project.renders_dir / "props.json"
    props_path.write_text(main_props.model_dump_json())
    public = project.renders_dir / "public"
    public.mkdir()
    output = project.renders_dir / "out.mp4"
    result = render_remotion(project, main_props, props_path, public, output)
    assert result == output
    assert output.is_file()
