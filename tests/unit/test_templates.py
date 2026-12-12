from __future__ import annotations

from pathlib import Path

import pytest

from studio.templates import initial_blueprint, initialize_project, write_blueprint


def test_initial_blueprint_is_valid() -> None:
    blueprint = initial_blueprint(
        "demo",
        "Demo",
        "en-US",
        "en-US-AriaNeural",
    )
    assert blueprint.project.id == "demo"
    assert blueprint.project.language.narration == "en-US"


def test_initialize_project(tmp_path: Path) -> None:
    root = tmp_path / "project"
    blueprint = initialize_project(
        root,
        project_id="demo",
        title="Demo",
        language="en-US",
        voice="en-US-AriaNeural",
    )
    assert blueprint.project.id == "demo"
    for name in (
        "blueprint.json",
        "PROJECT_BRIEF.md",
        "PRODUCTION_PLAN.md",
        "TODO.md",
    ):
        assert (root / name).is_file()
    assert "Language of narration: en-US" in (root / "PROJECT_BRIEF.md").read_text()


def test_initialize_project_rejects_nonempty_without_force(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / "x").write_text("x")
    with pytest.raises(FileExistsError):
        initialize_project(
            root,
            project_id="demo",
            title="Demo",
            language="en-US",
            voice="en-US-AriaNeural",
        )
    initialize_project(
        root,
        project_id="demo",
        title="Demo",
        language="en-US",
        voice="en-US-AriaNeural",
        force=True,
    )


def test_write_blueprint(tmp_path: Path) -> None:
    blueprint = initial_blueprint("demo", "Demo", "en-US", "en-US-AriaNeural")
    path = write_blueprint(tmp_path, blueprint)
    assert path.is_file()
