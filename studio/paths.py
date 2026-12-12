"""Path handling that keeps generated files inside a project directory."""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import tempfile
from pathlib import Path

from studio.errors import PathSafetyError

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def safe_name(value: str, *, fallback: str = "item") -> str:
    """Turn an arbitrary ID into a safe single path component."""

    cleaned = _SAFE_NAME.sub("_", value).strip("._-")
    return cleaned or fallback


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_within(root: Path, candidate: Path, *, label: str = "path") -> Path:
    """Resolve *candidate* and require it to be inside *root*."""

    root_resolved = root.resolve()
    candidate_resolved = candidate.resolve(strict=False)
    if candidate_resolved != root_resolved and not candidate_resolved.is_relative_to(root_resolved):
        raise PathSafetyError(
            f"{label} resolves outside the project directory: {candidate}",
            hint=f"project root: {root_resolved}",
        )
    return candidate_resolved


def safe_join(root: Path, relative: str, *, label: str = "path") -> Path:
    """Join a relative POSIX path to *root*, rejecting traversal and absolutes."""

    if not relative:
        raise PathSafetyError(f"{label} must not be empty")
    if relative.startswith(("/", "\\")) or "\\" in relative:
        raise PathSafetyError(
            f"{label} must be a relative POSIX path: {relative!r}",
            hint="use forward slashes and a path inside the project",
        )
    if any(part in {"", ".", ".."} for part in relative.split("/")):
        raise PathSafetyError(
            f"{label} must not contain empty, '.' or '..' components: {relative!r}",
            hint="use a clean relative path inside the project",
        )
    candidate = root / relative
    return ensure_within(root, candidate, label=label)


def project_output_path(root: Path, relative: str) -> Path:
    """Validate and create the parent directory for a generated artifact."""

    path = safe_join(root, relative, label="output path")
    ensure_dir(path.parent)
    return path


def link_or_copy(source: Path, destination: Path) -> None:
    """Hard-link when possible, otherwise copy.  Never modifies the source."""

    ensure_dir(destination.parent)
    if destination.exists():
        destination.unlink()
    try:
        destination.hardlink_to(source)
    except OSError:
        shutil.copy2(source, destination)


def atomic_write_text(path: Path, text: str) -> None:
    ensure_dir(path.parent)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary)
        raise


def relative_to_project(root: Path, path: Path) -> str:
    resolved = ensure_within(root, path, label="path")
    return resolved.relative_to(root.resolve()).as_posix()


def same_file(left: Path, right: Path) -> bool:
    try:
        return left.resolve() == right.resolve()
    except OSError:
        return False
