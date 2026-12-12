"""Invoke Blender in background mode with a generated scene spec."""

from __future__ import annotations

from pathlib import Path

from blueprint.models import Blueprint
from studio.blender.models import BlenderSceneSpec
from studio.blender.spec import build_scene_spec
from studio.config import REPO_ROOT, require_tool, timeout_for
from studio.errors import ConfigurationError
from studio.process import run_process
from studio.project import ProjectPaths

BLENDER_SCRIPT = REPO_ROOT / "cli" / "character_scene" / "blender_script.py"


def render_scene(
    project: ProjectPaths,
    blueprint: Blueprint,
    *,
    scene_id: str | None = None,
    output: Path | None = None,
) -> tuple[BlenderSceneSpec, Path]:
    if not BLENDER_SCRIPT.is_file():
        raise ConfigurationError(f"Blender script not found: {BLENDER_SCRIPT}")
    spec = build_scene_spec(project, blueprint, scene_id=scene_id, output=output)
    output_path = Path(spec.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()
    run_process(
        [
            require_tool("blender"),
            "--background",
            "--factory-startup",
            "--python",
            str(BLENDER_SCRIPT),
            "--",
            str(project.scene_spec_path(spec.scene_id)),
        ],
        cwd=project.root,
        timeout=timeout_for("blender"),
        log_path=project.log_path(f"blender_{spec.scene_id}"),
    )
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise ConfigurationError(
            f"Blender reported success but did not create the scene render: {output_path}"
        )
    return spec, output_path
