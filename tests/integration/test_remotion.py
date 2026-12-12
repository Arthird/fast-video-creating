from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from studio.media import video_info
from studio.project import ProjectPaths
from studio.video.models import MainProps
from studio.video.renderer import render_remotion

pytestmark = [pytest.mark.integration, pytest.mark.remotion]


def test_remotion_renders_a_short_video(tmp_path: Path) -> None:
    remotion = Path(__file__).resolve().parents[2] / "remotion"
    if not (remotion / "node_modules").is_dir():
        pytest.skip("Remotion dependencies are not installed")
    if shutil.which("npx") is None:
        pytest.skip("npx is not installed")
    root = tmp_path / "project"
    for name in ("renders", "output", "logs"):
        (root / name).mkdir(parents=True)
    project = ProjectPaths(root)
    props = MainProps(
        width=320,
        height=240,
        fps=24,
        duration_in_frames=10,
        background="#101820",
        scenes=[],
        overlays=[],
        videos=[],
        audio=[],
        fonts=[],
    )
    props_path = root / "renders" / "props.json"
    props_path.write_text(props.model_dump_json())
    public = root / "renders" / "public"
    public.mkdir()
    output = root / "renders" / "test.mp4"
    render_remotion(project, props, props_path, public, output)
    info = video_info(output)
    assert info["width"] == 320
    assert info["height"] == 240
    assert info["duration"] > 0
