from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from blueprint.models import Blueprint
from studio.blender.runner import render_scene
from studio.media import video_info
from studio.video.renderer import produce_montage
from studio.voice.pipeline import run_voice_pipeline

pytestmark = [pytest.mark.e2e, pytest.mark.remotion]


def _ffmpeg(*args: str) -> None:
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-y", *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _real_assets(project) -> None:
    assets = project.assets_dir
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "color=c=0x203040:s=1280x720",
        "-frames:v",
        "1",
        str(assets / "bg.png"),
    )
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=220:duration=4",
        "-ar",
        "48000",
        "-ac",
        "1",
        str(assets / "music_theme.wav"),
    )
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=880:duration=0.5",
        "-ar",
        "48000",
        "-ac",
        "1",
        str(assets / "sfx_whoosh.wav"),
    )
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "color=c=0x884422:s=320x180:r=30:d=1.5",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        str(assets / "video_clip.mp4"),
    )
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "color=c=0x503020:s=640x360",
        "-frames:v",
        "1",
        str(assets / "overlay_title.png"),
    )
    font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    if font.is_file():
        shutil.copy2(font, assets / "font_main.ttf")


def _fake_blender(tmp_path: Path) -> Path:
    script = tmp_path / "fake_blender"
    script.write_text(
        """#!/usr/bin/env python3
import json
import subprocess
import sys
from pathlib import Path

args = sys.argv[1:]
spec_path = Path(args[args.index("--") + 1])
spec = json.loads(spec_path.read_text())
out = Path(spec["output"])
out.parent.mkdir(parents=True, exist_ok=True)
duration = (spec["frame_end"] - spec["frame_start"]) / spec["fps"]
subprocess.run(
    [
        "ffmpeg", "-hide_banner", "-y",
        "-f", "lavfi",
        "-i", f"color=c=0x334455:s={spec['width']}x{spec['height']}:r={spec['fps']}:d={duration}",
        "-pix_fmt", "yuv420p", "-c:v", "libx264", str(out),
    ],
    check=True,
)
""",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return script


def test_full_mocked_voice_and_blender_pipeline(project, blueprint_dict, monkeypatch, tmp_path):
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        pytest.skip("FFmpeg is not installed")
    if not (Path(__file__).resolve().parents[2] / "remotion" / "node_modules").is_dir():
        pytest.skip("Remotion dependencies are not installed")
    _real_assets(project)
    blueprint_dict["project"]["voice"]["tts"] = {"provider": "mock", "voice": "mock"}
    blueprint_dict["project"]["voice"]["alignment"] = {
        "word_provider": "mock",
        "viseme_provider": "mock",
    }
    blueprint = Blueprint.model_validate(blueprint_dict)
    run_voice_pipeline(project, blueprint)

    blueprint_dict["assets"]["speech_001_audio"]["path"] = "audio/speech_001/03_processed.wav"
    blueprint_dict["assets"]["speech_002_audio"]["path"] = "audio/speech_002/03_processed.wav"
    (project.root / "blueprint.json").write_text(json.dumps(blueprint_dict, indent=2))
    blueprint = Blueprint.model_validate(blueprint_dict)

    monkeypatch.setenv("STUDIO_BLENDER_BIN", str(_fake_blender(tmp_path)))
    spec, scene_render = render_scene(project, blueprint, scene_id="scene_01")
    assert scene_render.is_file()
    assert spec.frame_end > 0

    result = produce_montage(project, blueprint)
    info = video_info(result.final)
    assert info["width"] == 1280
    assert info["height"] == 720
    assert 3.5 <= info["duration"] <= 4.5
    assert info["has_audio"]
    assert result.build.props.scenes
    assert result.build.props.audio
    assert result.final.is_file()
