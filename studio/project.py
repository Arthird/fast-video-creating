"""Project directory conventions and Blueprint loading."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from blueprint.models import Asset, Blueprint
from blueprint.validation import ValidationResult, validate_blueprint
from studio.errors import BlueprintLoadError, MediaError
from studio.paths import ensure_dir, safe_join, safe_name

PROJECT_DIRS = ("assets", "audio", "animation", "scenes", "renders", "output", "logs")


@dataclass
class ProjectPaths:
    root: Path
    blueprint_file: Path | None = None

    def __post_init__(self) -> None:
        self.root = self.root.expanduser().resolve()
        if self.blueprint_file is not None:
            self.blueprint_file = self.blueprint_file.expanduser().resolve()

    @classmethod
    def from_path(cls, path: Path) -> ProjectPaths:
        path = path.expanduser()
        if path.is_file():
            return cls(path.parent, path)
        return cls(path)

    @property
    def blueprint_path(self) -> Path:
        return self.blueprint_file or self.root / "blueprint.json"

    @property
    def brief_path(self) -> Path:
        return self.root / "PROJECT_BRIEF.md"

    @property
    def plan_path(self) -> Path:
        return self.root / "PRODUCTION_PLAN.md"

    @property
    def todo_path(self) -> Path:
        return self.root / "TODO.md"

    @property
    def assets_dir(self) -> Path:
        return self.root / "assets"

    @property
    def audio_dir(self) -> Path:
        return self.root / "audio"

    @property
    def animation_dir(self) -> Path:
        return self.root / "animation"

    @property
    def scenes_dir(self) -> Path:
        return self.root / "scenes"

    @property
    def renders_dir(self) -> Path:
        return self.root / "renders"

    @property
    def output_dir(self) -> Path:
        return self.root / "output"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    def ensure_layout(self) -> None:
        ensure_dir(self.root)
        for name in PROJECT_DIRS:
            ensure_dir(self.root / name)

    def load_blueprint(self) -> Blueprint:
        if not self.blueprint_path.is_file():
            raise BlueprintLoadError(
                f"Blueprint not found: {self.blueprint_path}",
                hint="run 'blueprint init <project-dir>' or pass the correct project path",
            )
        try:
            raw = json.loads(self.blueprint_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise BlueprintLoadError(
                f"invalid JSON in {self.blueprint_path}: {exc.msg} "
                f"(line {exc.lineno}, column {exc.colno})"
            ) from exc
        except OSError as exc:
            raise BlueprintLoadError(f"cannot read {self.blueprint_path}: {exc}") from exc
        try:
            return Blueprint.model_validate(raw)
        except ValidationError as exc:
            lines = []
            for error in exc.errors():
                location = ".".join(str(part) for part in error["loc"])
                lines.append(f"  {location or '<root>'}: {error['msg']}")
            raise BlueprintLoadError(
                f"Blueprint does not match the schema ({len(lines)} problem(s)):\n"
                + "\n".join(lines[:20])
            ) from exc

    def validate(self, *, check_files: bool = True) -> ValidationResult:
        blueprint = self.load_blueprint()
        return validate_blueprint(
            blueprint,
            project_root=self.root,
            check_files=check_files,
        )

    def asset_path(self, blueprint: Blueprint, asset_id: str, *, must_exist: bool = False) -> Path:
        asset: Asset | None = blueprint.assets.get(asset_id)
        if asset is None:
            raise MediaError(f"unknown asset '{asset_id}'")
        path = safe_join(self.root, asset.path, label=f"asset '{asset_id}'")
        if must_exist and not path.is_file():
            raise MediaError(
                f"asset file is missing for '{asset_id}': {path}",
                hint="download or copy the asset, then update the Blueprint path",
            )
        return path

    def output_path(self, relative: str) -> Path:
        return safe_join(self.root, relative, label="output path")

    def scene_render_path(self, scene_id: str) -> Path:
        return safe_join(
            self.root,
            f"renders/scenes/{safe_name(scene_id)}.mp4",
            label="scene render path",
        )

    def audio_action_dir(self, action_id: str) -> Path:
        path = safe_join(
            self.root,
            f"audio/{safe_name(action_id)}",
            label="audio action directory",
        )
        return ensure_dir(path)

    def alignment_path(self, action_id: str) -> Path:
        path = safe_join(
            self.root,
            f"animation/alignment/{safe_name(action_id)}.json",
            label="alignment path",
        )
        ensure_dir(path.parent)
        return path

    def scene_spec_path(self, scene_id: str) -> Path:
        path = safe_join(
            self.root,
            f"scenes/{safe_name(scene_id)}.json",
            label="scene spec path",
        )
        ensure_dir(path.parent)
        return path

    def log_path(self, operation: str) -> Path:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        name = f"{stamp}_{safe_name(operation, fallback='tool')}.log"
        ensure_dir(self.logs_dir)
        return self.logs_dir / name

    def render_workspace(self, run_id: str = "latest") -> Path:
        path = safe_join(
            self.root,
            f"renders/remotion/{safe_name(run_id)}",
            label="render workspace",
        )
        ensure_dir(path / "public")
        return path

    def relative(self, path: Path) -> str:
        resolved = path.resolve()
        return resolved.relative_to(self.root).as_posix()


def load_project(path: Path) -> tuple[ProjectPaths, Blueprint]:
    project = ProjectPaths.from_path(path)
    return project, project.load_blueprint()
