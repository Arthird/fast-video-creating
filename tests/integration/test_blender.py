from __future__ import annotations

import shutil
from pathlib import Path

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.blender]


def test_blender_background_smoke(tmp_path: Path) -> None:
    blender = shutil.which("blender")
    if blender is None:
        pytest.skip("Blender is not installed")
    script = Path(__file__).with_name("blender_smoke.py")
    output = tmp_path / "frame_"
    import subprocess

    result = subprocess.run(
        [blender, "--background", "--factory-startup", "--python", str(script), "--", str(output)],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    frames = sorted(tmp_path.glob("frame_*.png"))
    assert frames
    assert frames[0].stat().st_size > 0
