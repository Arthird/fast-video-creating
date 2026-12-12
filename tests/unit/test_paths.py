from __future__ import annotations

from pathlib import Path

import pytest

from studio.errors import PathSafetyError
from studio.paths import (
    atomic_write_text,
    ensure_dir,
    ensure_within,
    link_or_copy,
    project_output_path,
    relative_to_project,
    safe_join,
    safe_name,
    same_file,
)


def test_safe_name() -> None:
    assert safe_name("speech 001/../x") == "speech_001_.._x"
    assert safe_name("!!!", fallback="fallback") == "fallback"


def test_ensure_dir(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b"
    assert ensure_dir(path) == path
    assert path.is_dir()


def test_ensure_within(tmp_path: Path) -> None:
    inside = tmp_path / "a" / "b"
    assert ensure_within(tmp_path, inside) == inside.resolve()
    with pytest.raises(PathSafetyError):
        ensure_within(tmp_path, tmp_path.parent / "outside")


def test_safe_join_rejects_bad_paths(tmp_path: Path) -> None:
    assert safe_join(tmp_path, "a/b") == (tmp_path / "a" / "b").resolve()
    for value in ("/abs", "..\\x", "a\\b", "a/../b"):
        with pytest.raises(PathSafetyError):
            safe_join(tmp_path, value)


def test_project_output_path_creates_parent(tmp_path: Path) -> None:
    path = project_output_path(tmp_path, "output/final.mp4")
    assert path.parent.is_dir()


def test_atomic_write_text(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b.txt"
    atomic_write_text(path, "hello")
    assert path.read_text() == "hello"


def test_link_or_copy(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(b"data")
    destination = tmp_path / "dest" / "copy.bin"
    link_or_copy(source, destination)
    assert destination.read_bytes() == b"data"
    link_or_copy(source, destination)
    assert destination.read_bytes() == b"data"


def test_relative_to_project(tmp_path: Path) -> None:
    path = tmp_path / "a" / "b.txt"
    assert relative_to_project(tmp_path, path) == "a/b.txt"
    with pytest.raises(PathSafetyError):
        relative_to_project(tmp_path, tmp_path.parent)


def test_same_file(tmp_path: Path) -> None:
    path = tmp_path / "a.txt"
    path.write_text("x")
    assert same_file(path, path)
    assert not same_file(path, tmp_path / "missing.txt")
