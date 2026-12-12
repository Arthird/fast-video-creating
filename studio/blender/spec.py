"""Build a deterministic Blender scene specification from the Blueprint."""

from __future__ import annotations

from pathlib import Path

from blueprint.models import (
    BackgroundAction,
    Blueprint,
    BodyAnimationAction,
    CameraAction,
    CharacterEntity,
    EnvironmentEntity,
    ExpressionAction,
    GestureAction,
    Scene,
    SpeechAction,
)
from blueprint.timeline import resolve_timeline
from blueprint.validation import validate_blueprint
from studio.blender.models import (
    BlenderActionSpec,
    BlenderCameraSpec,
    BlenderCharacterSpec,
    BlenderSceneSpec,
)
from studio.errors import ConfigurationError, VoicePipelineError
from studio.media import media_duration
from studio.paths import atomic_write_text
from studio.project import ProjectPaths


def choose_scene(blueprint: Blueprint, scene_id: str | None) -> tuple[str, Scene]:
    if scene_id is not None:
        scene = blueprint.scenes.get(scene_id)
        if scene is None:
            raise ConfigurationError(
                f"scene '{scene_id}' does not exist",
                hint="run 'character-scene list' to see scene IDs",
            )
        return scene_id, scene
    if len(blueprint.scenes) == 1:
        only_id, only_scene = next(iter(blueprint.scenes.items()))
        return only_id, only_scene
    if not blueprint.scenes:
        characters = [
            entity_id
            for entity_id, entity in blueprint.entities.items()
            if entity.kind == "character"
        ]
        environment = next(
            (
                entity_id
                for entity_id, entity in blueprint.entities.items()
                if entity.kind == "environment"
            ),
            None,
        )
        camera = next(
            (
                entity_id
                for entity_id, entity in blueprint.entities.items()
                if entity.kind == "camera"
            ),
            None,
        )
        return "main", Scene(
            name="Main",
            characters=characters,
            environment=environment,
            camera=camera,
        )
    raise ConfigurationError(
        "multiple scenes exist; choose one with --scene",
        hint="run 'character-scene list' to see scene IDs",
    )


def speech_durations(project: ProjectPaths, blueprint: Blueprint) -> dict[str, float]:
    durations: dict[str, float] = {}
    for entity in blueprint.entities.values():
        for action in entity.actions:
            if not isinstance(action, SpeechAction):
                continue
            if action.data.audio is None:
                raise VoicePipelineError(
                    f"speech '{action.id}' has no audio; run the voice pipeline and "
                    "register the audio asset in the Blueprint"
                )
            audio = project.asset_path(blueprint, action.data.audio, must_exist=True)
            durations[action.id] = media_duration(audio)
    return durations


def build_scene_spec(
    project: ProjectPaths,
    blueprint: Blueprint,
    *,
    scene_id: str | None = None,
    output: Path | None = None,
) -> BlenderSceneSpec:
    result = validate_blueprint(blueprint, project_root=project.root, check_files=True)
    if not result.valid:
        raise ConfigurationError(
            "Blueprint is invalid:\n" + "\n".join(f"  {issue}" for issue in result.errors[:10])
        )

    chosen_id, scene = choose_scene(blueprint, scene_id)
    timeline = resolve_timeline(blueprint, speech_durations(project, blueprint))
    scene_start = timeline.event_time(scene.start)
    scene_end = timeline.event_time(scene.end)
    if scene_end <= scene_start:
        raise ConfigurationError(
            f"scene '{chosen_id}' has a zero or negative interval "
            f"({scene_start:.3f}s -> {scene_end:.3f}s)"
        )
    fps = blueprint.project.output.character_fps
    frame_start = 0
    frame_end = max(1, round((scene_end - scene_start) * fps))

    characters: list[BlenderCharacterSpec] = []
    warnings: list[str] = []
    for character_id in scene.characters:
        entity = blueprint.entities[character_id]
        if not isinstance(entity, CharacterEntity):
            raise ConfigurationError(f"'{character_id}' is not a character entity")
        model_path = project.asset_path(blueprint, entity.model, must_exist=True)
        rig_path = (
            project.asset_path(blueprint, entity.rig, must_exist=True) if entity.rig else None
        )
        actions: list[BlenderActionSpec] = []
        for action in entity.actions:
            timing = timeline.timings[action.id]
            if timing.end <= scene_start or timing.start >= scene_end:
                continue
            start_frame = max(
                0,
                round((timing.start - scene_start) * fps),
            )
            end_frame = min(
                frame_end,
                max(start_frame + 1, round((timing.end - scene_start) * fps)),
            )
            if isinstance(action, SpeechAction):
                if action.data.audio is None:
                    raise VoicePipelineError(f"speech '{action.id}' has no audio")
                audio_path = project.asset_path(blueprint, action.data.audio, must_exist=True)
                alignment_path = project.alignment_path(action.id)
                if not alignment_path.is_file():
                    raise VoicePipelineError(
                        f"alignment is missing for speech '{action.id}': {alignment_path}",
                        hint="run 'voice-pipeline align' or the full voice pipeline",
                    )
                actions.append(
                    BlenderActionSpec(
                        id=action.id,
                        type=action.type,
                        start_frame=start_frame,
                        end_frame=end_frame,
                        text=action.data.text,
                        audio=str(audio_path),
                        alignment=str(alignment_path),
                    )
                )
            elif isinstance(action, (GestureAction, BodyAnimationAction)):
                animation_path = project.asset_path(
                    blueprint, action.data.animation, must_exist=True
                )
                actions.append(
                    BlenderActionSpec(
                        id=action.id,
                        type=action.type,
                        start_frame=start_frame,
                        end_frame=end_frame,
                        animation=str(animation_path),
                        intensity=action.data.intensity,
                        loop=action.data.loop,
                    )
                )
            elif isinstance(action, ExpressionAction):
                actions.append(
                    BlenderActionSpec(
                        id=action.id,
                        type=action.type,
                        start_frame=start_frame,
                        end_frame=end_frame,
                        expression=action.data.expression,
                        intensity=action.data.intensity,
                    )
                )
        characters.append(
            BlenderCharacterSpec(
                id=character_id,
                model=str(model_path),
                rig=str(rig_path) if rig_path else None,
                expressions=entity.expressions,
                visemes=entity.visemes,
                cel_shading=entity.cel_shading,
                outline=entity.outline,
                actions=actions,
            )
        )

    background_path: Path | None = None
    environment_id = scene.environment
    if environment_id is not None:
        environment = blueprint.entities.get(environment_id)
        if isinstance(environment, EnvironmentEntity):
            if environment.background is not None:
                background_path = project.asset_path(
                    blueprint, environment.background, must_exist=True
                )
            else:
                for action in environment.actions:
                    if isinstance(action, BackgroundAction):
                        background_path = project.asset_path(
                            blueprint, action.data.asset, must_exist=True
                        )
                        break
    if background_path is None:
        warnings.append("no background asset is configured for this scene")

    camera_spec = BlenderCameraSpec()
    if scene.camera is not None:
        camera_entity = blueprint.entities.get(scene.camera)
        if camera_entity is not None:
            for action in camera_entity.actions:
                if isinstance(action, CameraAction):
                    camera_spec = BlenderCameraSpec(
                        framing=action.data.framing,
                        target=action.data.target,
                        fov=action.data.fov,
                    )
                    break
    else:
        warnings.append("no camera entity is configured; using the default medium shot")

    output_path = output or project.scene_render_path(chosen_id)
    spec = BlenderSceneSpec(
        project_id=blueprint.project.id,
        scene_id=chosen_id,
        output=str(output_path.resolve()),
        width=blueprint.project.output.width,
        height=blueprint.project.output.height,
        fps=fps,
        frame_start=frame_start,
        frame_end=frame_end,
        background=str(background_path) if background_path else None,
        characters=characters,
        camera=camera_spec,
        warnings=warnings,
    )
    atomic_write_text(
        project.scene_spec_path(chosen_id),
        spec.model_dump_json(indent=2) + "\n",
    )
    return spec
