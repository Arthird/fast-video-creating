"""Semantic validation for Blueprints.

Pydantic handles structure and field types.  This module handles everything
that needs the whole document: unique action IDs, event references, asset and
entity references, action/entity compatibility, scenes, and cycles.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from blueprint.graph import EventGraph, GraphError
from blueprint.models import (
    Action,
    Asset,
    BackgroundAction,
    Blueprint,
    BodyAnimationAction,
    CameraAction,
    CharacterEntity,
    EffectAction,
    Entity,
    EnvironmentEntity,
    ExpressionAction,
    GestureAction,
    MusicAction,
    OverlayAction,
    SoundEffectAction,
    SpeechAction,
    VideoInsertAction,
    primary_language,
)

Severity = Literal["error", "warning"]

ALLOWED_ACTION_TYPES: dict[str, set[str]] = {
    "character": {"speech", "gesture", "expression", "body_animation"},
    "camera": {"camera"},
    "environment": {"background"},
    "audio": {"music", "sound_effect"},
    "overlay": {"overlay", "video_insert", "effect"},
}

ASSET_KIND_LABELS: dict[str, str] = {
    "model": "3D model",
    "image": "image",
    "video": "video",
    "audio": "audio",
    "music": "music",
    "sfx": "sound effect",
    "animation": "animation",
    "font": "font",
    "other": "file",
}


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    path: str = ""
    severity: Severity = "error"

    def to_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "code": self.code,
            "path": self.path,
            "message": self.message,
        }

    def __str__(self) -> str:
        location = f" [{self.path}]" if self.path else ""
        return f"{self.severity}: {self.code}{location}: {self.message}"


@dataclass
class ValidationResult:
    issues: list[Issue] = field(default_factory=list)

    @property
    def errors(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def valid(self) -> bool:
        return not self.errors

    def add(
        self,
        code: str,
        message: str,
        path: str = "",
        severity: Severity = "error",
    ) -> None:
        self.issues.append(Issue(code, message, path, severity))

    def extend(self, issues: list[Issue]) -> None:
        self.issues.extend(issues)

    def raise_if_invalid(self) -> None:
        if not self.valid:
            raise BlueprintValidationError(self)

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": [issue.to_dict() for issue in self.errors],
            "warnings": [issue.to_dict() for issue in self.warnings],
        }


class BlueprintValidationError(ValueError):
    def __init__(self, result: ValidationResult) -> None:
        self.result = result
        summary = "; ".join(issue.message for issue in result.errors[:3])
        if len(result.errors) > 3:
            summary += f" (+{len(result.errors) - 3} more)"
        super().__init__(f"Blueprint validation failed: {summary}")


def validate_blueprint(
    blueprint: Blueprint,
    *,
    project_root: Path | None = None,
    check_files: bool = False,
) -> ValidationResult:
    result = ValidationResult()
    action_index: dict[str, tuple[str, Action]] = {}
    duplicate_ids: set[str] = set()

    for entity_id, entity in blueprint.entities.items():
        for index, action in enumerate(entity.actions):
            path = f"entities.{entity_id}.actions[{index}]"
            if action.id in action_index:
                duplicate_ids.add(action.id)
                previous_entity = action_index[action.id][0]
                result.add(
                    "duplicate_action_id",
                    f"action id '{action.id}' is already used by entity '{previous_entity}'",
                    f"{path}.id",
                )
            else:
                action_index[action.id] = (entity_id, action)

    known_events = {"start", "end"}
    for action_id in action_index:
        known_events.add(f"{action_id}.start")
        known_events.add(f"{action_id}.end")

    for entity_id, entity in blueprint.entities.items():
        allowed = ALLOWED_ACTION_TYPES[entity.kind]
        for index, action in enumerate(entity.actions):
            path = f"entities.{entity_id}.actions[{index}]"
            if action.type not in allowed:
                result.add(
                    "action_not_allowed_on_entity",
                    f"action type '{action.type}' is not valid on a "
                    f"'{entity.kind}' entity; allowed: {sorted(allowed)}",
                    path,
                )
            _validate_event_refs(action, path, known_events, result)

    _validate_assets(blueprint, result, project_root, check_files)
    _validate_entity_assets(blueprint, result)
    _validate_action_data(blueprint, result)
    _validate_scenes(blueprint, result, known_events)
    _validate_voice_language(blueprint, result)

    if not duplicate_ids and not any(
        issue.code in {"unknown_event", "self_event_reference", "empty_action_interval"}
        for issue in result.errors
    ):
        try:
            graph = EventGraph.from_blueprint(blueprint)
        except GraphError as exc:
            result.add("event_graph", str(exc))
        else:
            cycle = graph.find_cycle()
            if cycle is not None:
                result.add(
                    "event_cycle",
                    "actions form an impossible event cycle: " + " -> ".join(cycle),
                    "events",
                )

    if not blueprint.scenes:
        result.add(
            "no_scenes",
            "no scenes are declared; the character scene CLI will use an implicit "
            "'main' scene covering start..end",
            "scenes",
            severity="warning",
        )

    return result


def _validate_event_refs(
    action: Action,
    path: str,
    known_events: set[str],
    result: ValidationResult,
) -> None:
    for field_name in ("start", "end"):
        ref = getattr(action, field_name)
        if ref not in known_events:
            result.add(
                "unknown_event",
                f"{field_name} references unknown event '{ref}'",
                f"{path}.{field_name}",
            )
    if action.start == action.end:
        result.add(
            "empty_action_interval",
            f"start and end both reference '{action.start}', so the action has no interval",
            path,
        )
    if action.start == f"{action.id}.start" or action.end == f"{action.id}.end":
        result.add(
            "self_event_reference",
            f"action '{action.id}' cannot use its own {action.start.rsplit('.', 1)[-1]} "
            "event as a boundary",
            path,
        )
    if action.start == f"{action.id}.end":
        result.add(
            "self_event_reference",
            f"action '{action.id}' cannot start at its own end event",
            f"{path}.start",
        )
    if action.end == f"{action.id}.start":
        result.add(
            "self_event_reference",
            f"action '{action.id}' cannot end at its own start event",
            f"{path}.end",
        )
    if action.start == "end":
        result.add(
            "impossible_start",
            "an action cannot start at the reserved project 'end' event",
            f"{path}.start",
        )
    if action.end == "start":
        result.add(
            "impossible_end",
            "an action cannot end at the reserved project 'start' event",
            f"{path}.end",
        )


def _validate_assets(
    blueprint: Blueprint,
    result: ValidationResult,
    project_root: Path | None,
    check_files: bool,
) -> None:
    root = project_root.resolve() if project_root is not None else None
    for asset_id, asset in blueprint.assets.items():
        path = f"assets.{asset_id}"
        if asset.source.url and not asset.source.license:
            result.add(
                "missing_license",
                f"external asset '{asset_id}' has a source URL but no license",
                f"{path}.source.license",
                severity="warning",
            )
        if asset.source.url and not asset.source.author:
            result.add(
                "missing_author",
                f"external asset '{asset_id}' has a source URL but no author/creator",
                f"{path}.source.author",
                severity="warning",
            )
        if check_files:
            if root is None:
                result.add(
                    "missing_project_root",
                    "--check-files requires a project directory",
                    path,
                )
                continue
            try:
                candidate = (root / asset.path).resolve()
            except OSError as exc:
                result.add(
                    "invalid_asset_path", f"cannot resolve asset path: {exc}", f"{path}.path"
                )
                continue
            if not candidate.is_relative_to(root):
                result.add(
                    "asset_outside_project",
                    "asset path resolves outside the project directory",
                    f"{path}.path",
                )
            elif not candidate.is_file():
                result.add(
                    "missing_asset_file",
                    f"asset file does not exist: {asset.path}",
                    f"{path}.path",
                )


def _validate_entity_assets(blueprint: Blueprint, result: ValidationResult) -> None:
    for entity_id, entity in blueprint.entities.items():
        path = f"entities.{entity_id}"
        if isinstance(entity, CharacterEntity):
            _require_asset(blueprint, entity.model, {"model"}, f"{path}.model", result)
            if entity.rig is not None:
                _require_asset(
                    blueprint,
                    entity.rig,
                    {"model", "animation"},
                    f"{path}.rig",
                    result,
                )
            if len(set(entity.expressions)) != len(entity.expressions):
                result.add(
                    "duplicate_expression",
                    "character expression names must be unique",
                    f"{path}.expressions",
                )
            for viseme, shape_key in entity.visemes.items():
                if not viseme:
                    result.add("empty_viseme", "viseme keys must not be empty", f"{path}.visemes")
                if not shape_key:
                    result.add(
                        "empty_shape_key",
                        f"viseme '{viseme}' maps to an empty shape key",
                        f"{path}.visemes.{viseme}",
                    )
                if viseme not in {"A", "B", "C", "D", "E", "F", "G", "H", "X"}:
                    result.add(
                        "unknown_viseme",
                        f"viseme '{viseme}' is not a standard Rhubarb shape; "
                        "custom keys are allowed but must exist in the model",
                        f"{path}.visemes.{viseme}",
                        severity="warning",
                    )
        elif isinstance(entity, EnvironmentEntity) and entity.background is not None:
            _require_asset(
                blueprint,
                entity.background,
                {"image"},
                f"{path}.background",
                result,
            )


def _validate_action_data(blueprint: Blueprint, result: ValidationResult) -> None:
    for entity_id, entity in blueprint.entities.items():
        for index, action in enumerate(entity.actions):
            path = f"entities.{entity_id}.actions[{index}]"
            if isinstance(action, SpeechAction):
                if action.data.audio is None:
                    result.add(
                        "speech_audio_missing",
                        f"speech '{action.id}' has no audio yet; run the voice pipeline",
                        f"{path}.data.audio",
                        severity="warning",
                    )
                else:
                    _require_asset(
                        blueprint,
                        action.data.audio,
                        {"audio"},
                        f"{path}.data.audio",
                        result,
                    )
            elif isinstance(action, (GestureAction, BodyAnimationAction)):
                _require_asset(
                    blueprint,
                    action.data.animation,
                    {"animation"},
                    f"{path}.data.animation",
                    result,
                )
            elif isinstance(action, ExpressionAction):
                if (
                    isinstance(entity, CharacterEntity)
                    and entity.expressions
                    and action.data.expression not in entity.expressions
                ):
                    result.add(
                        "unknown_expression",
                        f"expression '{action.data.expression}' is not declared by "
                        f"character '{entity_id}'; declared: {entity.expressions}",
                        f"{path}.data.expression",
                    )
            elif isinstance(action, CameraAction):
                if action.data.target is not None:
                    target = blueprint.entities.get(action.data.target)
                    if target is None:
                        result.add(
                            "unknown_entity",
                            f"camera target '{action.data.target}' does not exist",
                            f"{path}.data.target",
                        )
                    elif target.kind != "character":
                        result.add(
                            "invalid_camera_target",
                            f"camera target '{action.data.target}' is a "
                            f"'{target.kind}', not a character",
                            f"{path}.data.target",
                        )
            elif isinstance(action, OverlayAction):
                if action.data.asset is not None:
                    _require_asset(
                        blueprint,
                        action.data.asset,
                        {"image"},
                        f"{path}.data.asset",
                        result,
                    )
                if action.data.font is not None:
                    _require_asset(
                        blueprint,
                        action.data.font,
                        {"font"},
                        f"{path}.data.font",
                        result,
                    )
            elif isinstance(action, VideoInsertAction):
                _require_asset(
                    blueprint,
                    action.data.asset,
                    {"video"},
                    f"{path}.data.asset",
                    result,
                )
            elif isinstance(action, SoundEffectAction):
                _require_asset(
                    blueprint,
                    action.data.asset,
                    {"sfx"},
                    f"{path}.data.asset",
                    result,
                )
            elif isinstance(action, MusicAction):
                _require_asset(
                    blueprint,
                    action.data.asset,
                    {"music"},
                    f"{path}.data.asset",
                    result,
                )
            elif isinstance(action, BackgroundAction):
                _require_asset(
                    blueprint,
                    action.data.asset,
                    {"image"},
                    f"{path}.data.asset",
                    result,
                )
            elif isinstance(action, EffectAction):
                # Visual effects have no external asset reference.
                pass


def _require_asset(
    blueprint: Blueprint,
    asset_id: str,
    allowed_kinds: set[str],
    path: str,
    result: ValidationResult,
) -> None:
    asset = blueprint.assets.get(asset_id)
    if asset is None:
        result.add("unknown_asset", f"asset '{asset_id}' does not exist", path)
        return
    if asset.kind not in allowed_kinds:
        expected = ", ".join(sorted(ASSET_KIND_LABELS[k] for k in allowed_kinds))
        result.add(
            "wrong_asset_kind",
            f"asset '{asset_id}' has kind '{asset.kind}', expected {expected}",
            path,
        )


def _validate_scenes(
    blueprint: Blueprint,
    result: ValidationResult,
    known_events: set[str],
) -> None:
    for scene_id, scene in blueprint.scenes.items():
        path = f"scenes.{scene_id}"
        seen: set[str] = set()
        for character_id in scene.characters:
            if character_id in seen:
                result.add(
                    "duplicate_scene_character",
                    f"character '{character_id}' is listed twice in scene '{scene_id}'",
                    f"{path}.characters",
                )
            seen.add(character_id)
            entity = blueprint.entities.get(character_id)
            if entity is None:
                result.add(
                    "unknown_entity",
                    f"scene character '{character_id}' does not exist",
                    f"{path}.characters",
                )
            elif entity.kind != "character":
                result.add(
                    "invalid_scene_character",
                    f"scene character '{character_id}' is a '{entity.kind}', not a character",
                    f"{path}.characters",
                )
        if scene.environment is not None:
            environment = blueprint.entities.get(scene.environment)
            if environment is None:
                result.add(
                    "unknown_entity",
                    f"scene environment '{scene.environment}' does not exist",
                    f"{path}.environment",
                )
            elif environment.kind != "environment":
                result.add(
                    "invalid_scene_environment",
                    f"scene environment '{scene.environment}' is a "
                    f"'{environment.kind}', not an environment",
                    f"{path}.environment",
                )
        if scene.camera is not None:
            camera = blueprint.entities.get(scene.camera)
            if camera is None:
                result.add(
                    "unknown_entity",
                    f"scene camera '{scene.camera}' does not exist",
                    f"{path}.camera",
                )
            elif camera.kind != "camera":
                result.add(
                    "invalid_scene_camera",
                    f"scene camera '{scene.camera}' is a '{camera.kind}', not a camera",
                    f"{path}.camera",
                )
        for field_name in ("start", "end"):
            ref = getattr(scene, field_name)
            if ref not in known_events:
                result.add(
                    "unknown_event",
                    f"scene {field_name} references unknown event '{ref}'",
                    f"{path}.{field_name}",
                )
        if scene.start == scene.end:
            result.add(
                "empty_scene_interval",
                f"scene start and end both reference '{scene.start}'",
                path,
            )


def _validate_voice_language(blueprint: Blueprint, result: ValidationResult) -> None:
    narration = primary_language(blueprint.project.language.narration)
    applio = blueprint.project.voice.applio
    if applio.enabled:
        verified = {primary_language(code) for code in applio.verified_languages}
        if narration not in verified:
            result.add(
                "applio_language_unverified",
                f"Applio voice conversion is enabled but language '{narration}' is not "
                "in applio.verified_languages; confirm the RVC model supports the "
                "narration language and record that verification",
                "project.voice.applio.verified_languages",
            )


def asset_or_none(blueprint: Blueprint, asset_id: str | None) -> Asset | None:
    if asset_id is None:
        return None
    return blueprint.assets.get(asset_id)


def entity_kind(entity: Entity) -> str:
    return entity.kind
