from __future__ import annotations

import json
from pathlib import Path

import pytest

from blueprint.models import Blueprint
from studio.errors import BlueprintLoadError, MediaError, PathSafetyError
from studio.project import ProjectPaths, load_project


def test_from_path_directory(project) -> None:
    assert ProjectPaths.from_path(project.root).root == project.root


def test_from_path_blueprint_file(project) -> None:
    assert ProjectPaths.from_path(project.blueprint_path).root == project.root


def test_from_path_accepts_named_blueprint_file(tmp_path: Path) -> None:
    path = tmp_path / "other.json"
    path.write_text("{}")
    project = ProjectPaths.from_path(path)
    assert project.blueprint_path == path
    assert project.root == tmp_path


def test_load_blueprint_missing(tmp_path: Path) -> None:
    with pytest.raises(BlueprintLoadError):
        ProjectPaths(tmp_path).load_blueprint()


def test_load_blueprint_invalid_json(project) -> None:
    project.blueprint_path.write_text("{bad")
    with pytest.raises(BlueprintLoadError):
        project.load_blueprint()


def test_load_blueprint_schema_error(project) -> None:
    project.blueprint_path.write_text(json.dumps({"schema_version": "1.0"}))
    with pytest.raises(BlueprintLoadError):
        project.load_blueprint()


def test_asset_path(project, blueprint: Blueprint) -> None:
    path = project.asset_path(blueprint, "bg_room", must_exist=True)
    assert path.is_file()
    with pytest.raises(MediaError):
        project.asset_path(blueprint, "missing")
    (project.root / "assets" / "bg.png").unlink()
    with pytest.raises(MediaError):
        project.asset_path(blueprint, "bg_room", must_exist=True)


def test_output_paths(project) -> None:
    assert project.scene_render_path("scene_01").name == "scene_01.mp4"
    assert project.audio_action_dir("speech_001").is_dir()
    assert project.alignment_path("speech_001").parent.is_dir()
    assert project.scene_spec_path("scene_01").parent.is_dir()
    assert project.log_path("test").parent.is_dir()
    assert project.render_workspace("run").is_dir()
    with pytest.raises(PathSafetyError):
        project.output_path("../outside")


def test_relative(project) -> None:
    assert project.relative(project.assets_dir / "bg.png") == "assets/bg.png"


def test_validate(project) -> None:
    result = project.validate(check_files=True)
    assert result.valid


def test_load_project(project) -> None:
    paths, blueprint = load_project(project.root)
    assert paths.root == project.root
    assert blueprint.project.id == "example_project"
