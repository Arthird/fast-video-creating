"""Build Remotion props and a public asset directory from Blueprint events."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from blueprint.models import (
    Blueprint,
    EffectAction,
    MusicAction,
    OverlayAction,
    Scene,
    SoundEffectAction,
    SpeechAction,
    VideoInsertAction,
)
from blueprint.timeline import resolve_timeline
from blueprint.validation import validate_blueprint
from studio.blender.spec import choose_scene
from studio.errors import ConfigurationError, MediaError
from studio.media import media_duration, video_info
from studio.paths import atomic_write_text, link_or_copy, safe_name
from studio.project import ProjectPaths
from studio.video.models import (
    AudioClip,
    EffectClip,
    FontAsset,
    MainProps,
    OverlayClip,
    SceneClip,
    VideoInsertClip,
)


@dataclass
class BuildResult:
    props: MainProps
    props_path: Path
    public_dir: Path
    workspace: Path
    warnings: list[str] = field(default_factory=list)


def build_montage(
    project: ProjectPaths,
    blueprint: Blueprint,
    *,
    run_id: str = "montage",
) -> BuildResult:
    result = validate_blueprint(blueprint, project_root=project.root, check_files=True)
    if not result.valid:
        raise ConfigurationError(
            "Blueprint is invalid:\n" + "\n".join(f"  {issue}" for issue in result.errors[:10])
        )
    durations = _intrinsic_durations(project, blueprint)
    timeline = resolve_timeline(blueprint, durations)
    fps = blueprint.project.output.fps
    workspace = project.render_workspace(run_id)
    public_dir = workspace / "public"
    if public_dir.exists():
        for child in public_dir.iterdir():
            if child.is_file():
                child.unlink()
    warnings: list[str] = []
    copied: dict[str, str] = {}

    def public_asset(asset_id: str, prefix: str) -> str:
        if asset_id in copied:
            return copied[asset_id]
        path = project.asset_path(blueprint, asset_id, must_exist=True)
        name = f"{prefix}_{safe_name(asset_id)}{path.suffix.lower()}"
        link_or_copy(path, public_dir / name)
        copied[asset_id] = name
        return name

    scenes: list[SceneClip] = []
    scene_pairs = _scenes(blueprint)
    for index, (scene_id, scene) in enumerate(scene_pairs):
        start = timeline.event_time(scene.start)
        end = timeline.event_time(scene.end)
        if end <= start:
            raise ConfigurationError(f"scene '{scene_id}' has an empty interval")
        render_path = _scene_render(project, scene_id)
        info = video_info(render_path)
        rendered_duration = float(info["duration"])
        planned = end - start
        if rendered_duration + 0.05 < planned:
            raise MediaError(
                f"scene render is shorter than its Blueprint interval: {render_path} "
                f"({rendered_duration:.2f}s < {planned:.2f}s); re-render the scene"
            )
        if rendered_duration > planned + 0.1:
            warnings.append(
                f"scene '{scene_id}' render is {rendered_duration:.2f}s but the "
                f"Blueprint interval is {planned:.2f}s; trimming"
            )
        duration = min(rendered_duration, planned)
        start_frame = round(start * fps)
        duration_frames = max(1, round(duration * fps))
        transition_frames = 0 if index == 0 else min(12, max(1, duration_frames // 4))
        scenes.append(
            SceneClip(
                id=scene_id,
                src=public_asset_from_path(render_path, public_dir, f"scene_{safe_name(scene_id)}"),
                start_frame=start_frame,
                duration_in_frames=duration_frames,
                transition="cut" if index == 0 else "fade",
                transition_frames=transition_frames,
            )
        )

    overlays: list[OverlayClip] = []
    fonts: list[FontAsset] = []
    for entity in blueprint.entities.values():
        for action in entity.actions:
            if not isinstance(action, OverlayAction):
                continue
            timing = timeline.timings[action.id]
            start_frame = round(timing.start * fps)
            duration_frames = max(1, round(timing.duration * fps))
            if action.data.asset is not None:
                overlays.append(
                    OverlayClip(
                        id=action.id,
                        kind="image",
                        src=public_asset(action.data.asset, "overlay"),
                        x=action.data.x,
                        y=action.data.y,
                        scale=action.data.scale,
                        opacity=action.data.opacity,
                        max_width=action.data.max_width,
                        animation=action.data.animation,
                        start_frame=start_frame,
                        duration_in_frames=duration_frames,
                    )
                )
            else:
                family = None
                if action.data.font is not None:
                    family = f"StudioFont_{safe_name(action.data.font)}"
                    if not any(font.family == family for font in fonts):
                        fonts.append(
                            FontAsset(
                                family=family,
                                src=public_asset(action.data.font, "font"),
                            )
                        )
                overlays.append(
                    OverlayClip(
                        id=action.id,
                        kind="text",
                        text=action.data.text,
                        font_family=family,
                        x=action.data.x,
                        y=action.data.y,
                        scale=action.data.scale,
                        opacity=action.data.opacity,
                        max_width=action.data.max_width,
                        font_size=action.data.font_size,
                        color=action.data.color,
                        animation=action.data.animation,
                        start_frame=start_frame,
                        duration_in_frames=duration_frames,
                    )
                )

    videos: list[VideoInsertClip] = []
    effects: list[EffectClip] = []
    audio: list[AudioClip] = []
    for entity in blueprint.entities.values():
        for action in entity.actions:
            timing = timeline.timings[action.id]
            if isinstance(action, VideoInsertAction):
                videos.append(
                    VideoInsertClip(
                        id=action.id,
                        src=public_asset(action.data.asset, "video"),
                        start_frame=round(timing.start * fps),
                        duration_in_frames=max(1, round(timing.duration * fps)),
                        fit=action.data.fit,
                        volume=action.data.volume,
                        loop=action.data.loop,
                    )
                )
            elif isinstance(action, SpeechAction):
                if action.data.audio is None:
                    raise ConfigurationError(
                        f"speech '{action.id}' has no audio; run the voice pipeline"
                    )
                audio.append(
                    AudioClip(
                        id=action.id,
                        src=public_asset(action.data.audio, "voice"),
                        start_frame=round(timing.start * fps),
                        duration_in_frames=max(1, round(timing.duration * fps)),
                        volume=1.0,
                    )
                )
            elif isinstance(action, EffectAction):
                effects.append(
                    EffectClip(
                        id=action.id,
                        effect=action.data.effect,
                        intensity=action.data.intensity,
                        start_frame=round(timing.start * fps),
                        duration_in_frames=max(1, round(timing.duration * fps)),
                    )
                )
            elif isinstance(action, MusicAction):
                duration_frames = max(1, round(timing.duration * fps))
                audio.append(
                    AudioClip(
                        id=action.id,
                        src=public_asset(action.data.asset, "music"),
                        start_frame=round(timing.start * fps),
                        duration_in_frames=duration_frames,
                        volume=action.data.volume,
                        fade_in_frames=min(duration_frames, round(action.data.fade_in * fps)),
                        fade_out_frames=min(duration_frames, round(action.data.fade_out * fps)),
                        loop=action.data.loop,
                    )
                )
            elif isinstance(action, SoundEffectAction):
                audio.append(
                    AudioClip(
                        id=action.id,
                        src=public_asset(action.data.asset, "sfx"),
                        start_frame=round(timing.start * fps),
                        duration_in_frames=max(1, round(timing.duration * fps)),
                        volume=action.data.volume,
                    )
                )

    total_frames = max(
        1,
        round(timeline.total_duration * fps),
        *(clip.start_frame + clip.duration_in_frames for clip in scenes),
        *(clip.start_frame + clip.duration_in_frames for clip in overlays),
        *(clip.start_frame + clip.duration_in_frames for clip in videos),
        *(clip.start_frame + clip.duration_in_frames for clip in effects),
        *(clip.start_frame + clip.duration_in_frames for clip in audio),
    )
    props = MainProps(
        width=blueprint.project.output.width,
        height=blueprint.project.output.height,
        fps=fps,
        duration_in_frames=total_frames,
        scenes=scenes,
        overlays=overlays,
        videos=videos,
        effects=effects,
        audio=audio,
        fonts=fonts,
    )
    props_path = workspace / "props.json"
    atomic_write_text(props_path, props.model_dump_json(indent=2) + "\n")
    return BuildResult(
        props=props,
        props_path=props_path,
        public_dir=public_dir,
        workspace=workspace,
        warnings=warnings,
    )


def _intrinsic_durations(project: ProjectPaths, blueprint: Blueprint) -> dict[str, float]:
    durations: dict[str, float] = {}
    for entity in blueprint.entities.values():
        for action in entity.actions:
            if isinstance(action, SpeechAction):
                if action.data.audio is None:
                    raise ConfigurationError(
                        f"speech '{action.id}' has no audio; run the voice pipeline"
                    )
                durations[action.id] = media_duration(
                    project.asset_path(blueprint, action.data.audio, must_exist=True)
                )
            elif (
                (isinstance(action, MusicAction) and not action.data.loop)
                or isinstance(action, SoundEffectAction)
                or (isinstance(action, VideoInsertAction) and not action.data.loop)
            ):
                durations[action.id] = media_duration(
                    project.asset_path(blueprint, action.data.asset, must_exist=True)
                )
    return durations


def _scenes(blueprint: Blueprint) -> list[tuple[str, Scene]]:
    if blueprint.scenes:
        return list(blueprint.scenes.items())
    scene_id, scene = choose_scene(blueprint, None)
    return [(scene_id, scene)]


def _scene_render(project: ProjectPaths, scene_id: str) -> Path:
    base = project.scene_render_path(scene_id)
    for candidate in (base, base.with_suffix(".mov"), base.with_suffix(".mkv")):
        if candidate.is_file():
            return candidate
    raise MediaError(
        f"scene render not found: {base}",
        hint="run 'character-scene render --scene " + scene_id + "'",
    )


def public_asset_from_path(source: Path, public_dir: Path, stem: str) -> str:
    name = f"{stem}{source.suffix.lower()}"
    link_or_copy(source, public_dir / name)
    return name
