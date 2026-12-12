"""Blender background-mode scene assembly and render.

This file is executed by Blender's bundled Python, not by the project's Python
environment.  It therefore uses only the standard library plus ``bpy``.
"""

from __future__ import annotations

import contextlib
import json
import math
import sys
import traceback
from pathlib import Path
from typing import Any


def log(message: str) -> None:
    print(f"[studio] {message}", flush=True)


def main() -> int:
    try:
        import bpy  # type: ignore[import-not-found]
    except ImportError:
        log("this script must be run by Blender's Python")
        return 1

    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if not args:
        log("missing scene spec path after --")
        return 2
    spec_path = Path(args[0])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    try:
        run(bpy, spec)
    except Exception:
        traceback.print_exc()
        return 1
    return 0


def run(bpy: Any, spec: dict[str, Any]) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_render(scene, spec)
    configure_world(bpy, scene)
    add_background(bpy, scene, spec)
    camera = add_camera(bpy, scene, spec)

    characters: list[dict[str, Any]] = []
    for index, character_spec in enumerate(spec.get("characters", [])):
        imported = import_model(bpy, character_spec["model"])
        offset_character(imported, index)
        for obj in imported:
            if obj.type == "MESH":
                if character_spec.get("cel_shading", True):
                    apply_cel_shading(bpy, scene, obj)
                if character_spec.get("outline", True):
                    add_outline(bpy, obj)
        characters.append(
            {
                "spec": character_spec,
                "objects": imported,
                "armature": next((obj for obj in imported if obj.type == "ARMATURE"), None),
                "meshes": [obj for obj in imported if obj.type == "MESH"],
            }
        )

    target = camera_target(bpy, characters)
    point_camera(camera, target, spec.get("camera", {}))
    add_lighting(bpy)

    for character in characters:
        apply_character_performance(bpy, scene, character, spec)

    scene.frame_set(scene.frame_start)
    output = Path(spec["output"])
    output.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(output)
    log(f"rendering {spec['scene_id']} frames {scene.frame_start}..{scene.frame_end} -> {output}")
    bpy.ops.render.render(animation=True)
    if not output.is_file():
        candidates = sorted(output.parent.glob(output.stem + "*"))
        if candidates:
            log(f"expected {output}, Blender wrote {candidates[0]}")
            candidates[0].replace(output)
    if not output.is_file():
        raise RuntimeError(f"Blender did not produce {output}")
    log("render complete")


def configure_render(scene: Any, spec: dict[str, Any]) -> None:
    scene.render.resolution_x = int(spec["width"])
    scene.render.resolution_y = int(spec["height"])
    scene.render.resolution_percentage = 100
    scene.render.fps = int(spec["fps"])
    scene.frame_start = int(spec.get("frame_start", 0))
    scene.frame_end = int(spec["frame_end"])
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = 32
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    with contextlib.suppress(TypeError):
        scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    with contextlib.suppress(TypeError):
        scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.use_file_extension = False
    scene.render.film_transparent = False


def configure_world(bpy: Any, scene: Any) -> None:
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background is not None:
        background.inputs["Color"].default_value = (0.015, 0.018, 0.025, 1.0)
        background.inputs["Strength"].default_value = 1.0


def add_background(bpy: Any, scene: Any, spec: dict[str, Any]) -> None:
    path = spec.get("background")
    if not path:
        return
    image_path = Path(path)
    if not image_path.is_file():
        log(f"background image missing: {image_path}")
        return
    image = bpy.data.images.load(str(image_path), check_existing=True)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 3.0, 1.2), rotation=(math.pi / 2, 0, 0))
    plane = bpy.context.object
    plane.name = "StudioBackground"
    plane.scale = (18.0, 10.0, 1.0)
    material = bpy.data.materials.new("StudioBackgroundMaterial")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Strength"].default_value = 1.0
    links.new(texture.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs["Emission"], output.inputs["Surface"])
    plane.data.materials.append(material)


def add_camera(bpy: Any, scene: Any, spec: dict[str, Any]) -> Any:
    framing = spec.get("camera", {}).get("framing", "medium")
    distance = {"wide": 7.5, "medium": 5.0, "close_up": 2.8}.get(framing, 5.0)
    bpy.ops.object.camera_add(location=(0, -distance, 1.8))
    camera = bpy.context.object
    camera.name = "StudioCamera"
    camera.data.angle = math.radians(float(spec.get("camera", {}).get("fov", 50.0)))
    scene.camera = camera
    return camera


def camera_target(bpy: Any, characters: list[dict[str, Any]]) -> Any:
    import mathutils  # type: ignore[import-not-found]

    target = bpy.data.objects.new("StudioCameraTarget", None)
    bpy.context.collection.objects.link(target)
    target.location = (0, 0, 1.2)
    if characters:
        points = []
        for character in characters:
            for obj in character["meshes"]:
                for corner in obj.bound_box:
                    points.append(obj.matrix_world @ mathutils.Vector(corner))
        if points:
            target.location = (
                sum(point.x for point in points) / len(points),
                sum(point.y for point in points) / len(points),
                sum(point.z for point in points) / len(points),
            )
    return target


def point_camera(camera: Any, target: Any, camera_spec: dict[str, Any] | None = None) -> None:
    constraint = camera.constraints.new("TRACK_TO")
    constraint.target = target
    constraint.track_axis = "TRACK_NEGATIVE_Z"
    constraint.up_axis = "UP_Y"


def add_lighting(bpy: Any) -> None:
    for name, location, energy, size in (
        ("Key", (3.5, -4.0, 5.0), 900.0, 4.0),
        ("Fill", (-4.0, -3.0, 3.0), 350.0, 5.0),
        ("Rim", (0.0, 3.0, 4.0), 600.0, 3.0),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = f"Studio{name}"
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size


def import_model(bpy: Any, path: str) -> list[Any]:
    model_path = Path(path)
    if not model_path.is_file():
        raise FileNotFoundError(f"character model not found: {model_path}")
    before = set(bpy.data.objects)
    suffix = model_path.suffix.lower()
    if suffix in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=str(model_path))
    elif suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(model_path))
    else:
        raise ValueError(
            f"unsupported character model format: {suffix}; export the character "
            "as .glb, .gltf, or .fbx"
        )
    after = set(bpy.data.objects)
    imported = [obj for obj in after - before if obj.name in bpy.data.objects]
    for obj in imported:
        obj.select_set(True)
    return imported


def offset_character(objects: list[Any], index: int) -> None:
    if index == 0:
        return
    offset = index * 1.6
    roots = [obj for obj in objects if obj.parent is None]
    for obj in roots:
        obj.location.x += offset


def apply_cel_shading(bpy: Any, scene: Any, obj: Any) -> None:
    if scene.render.engine == "CYCLES":
        return
    for slot in obj.material_slots:
        material = slot.material
        if material is None:
            continue
        base = (0.75, 0.75, 0.78, 1.0)
        if material.use_nodes:
            principled = next(
                (node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"),
                None,
            )
            if principled is not None:
                base = tuple(principled.inputs["Base Color"].default_value)
        material.use_nodes = True
        nodes = material.node_tree.nodes
        links = material.node_tree.links
        nodes.clear()
        output = nodes.new("ShaderNodeOutputMaterial")
        diffuse = nodes.new("ShaderNodeBsdfDiffuse")
        diffuse.inputs["Color"].default_value = base
        to_rgb = nodes.new("ShaderNodeShaderToRGB")
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (
            base[0] * 0.35,
            base[1] * 0.35,
            base[2] * 0.4,
            1.0,
        )
        ramp.color_ramp.elements[1].position = 0.55
        ramp.color_ramp.elements[1].color = base
        emission = nodes.new("ShaderNodeEmission")
        emission.inputs["Strength"].default_value = 1.0
        links.new(diffuse.outputs["BSDF"], to_rgb.inputs["Shader"])
        links.new(to_rgb.outputs["Color"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], emission.inputs["Color"])
        links.new(emission.outputs["Emission"], output.inputs["Surface"])


def add_outline(bpy: Any, obj: Any) -> None:
    outline = bpy.data.materials.new(f"Outline_{obj.name}")
    outline.use_nodes = True
    nodes = outline.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (0.01, 0.01, 0.012, 1.0)
    emission.inputs["Strength"].default_value = 1.0
    nodes.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    obj.data.materials.append(outline)
    modifier = obj.modifiers.new("StudioOutline", "SOLIDIFY")
    modifier.thickness = 0.012
    modifier.offset = 1.0
    modifier.use_flip_normals = True
    modifier.material_offset = len(obj.data.materials) - 1


def apply_character_performance(
    bpy: Any,
    scene: Any,
    character: dict[str, Any],
    spec: dict[str, Any],
) -> None:
    character_spec = character["spec"]
    shape_keys = collect_shape_keys(character["meshes"])
    for action in character_spec.get("actions", []):
        action_type = action["type"]
        if action_type == "expression":
            apply_expression(shape_keys, action)
        elif action_type == "speech":
            apply_lip_sync(shape_keys, action, character_spec, scene.render.fps)
        elif action_type in {"gesture", "body_animation"}:
            apply_animation(bpy, character, action)


def collect_shape_keys(meshes: list[Any]) -> dict[str, Any]:
    keys: dict[str, Any] = {}
    for obj in meshes:
        if obj.type != "MESH" or obj.data.shape_keys is None:
            continue
        for key in obj.data.shape_keys.key_blocks:
            keys[key.name] = key
            keys.setdefault(key.name.lower(), key)
    return keys


def resolve_key(keys: dict[str, Any], name: str | None) -> Any:
    if not name:
        return None
    for candidate in (name, name.lower(), name.replace(" ", "_"), f"mouth_{name}", f"Mouth_{name}"):
        if candidate in keys:
            return keys[candidate]
    return None


def apply_expression(keys: dict[str, Any], action: dict[str, Any]) -> None:
    key = resolve_key(keys, action.get("expression"))
    if key is None:
        log(f"expression shape key not found: {action.get('expression')}")
        return
    start = int(action["start_frame"])
    end = int(action["end_frame"])
    intensity = float(action.get("intensity", 1.0))
    key.value = 0.0
    key.keyframe_insert("value", frame=max(0, start - 1))
    key.value = intensity
    key.keyframe_insert("value", frame=start)
    key.keyframe_insert("value", frame=end)
    key.value = 0.0
    key.keyframe_insert("value", frame=end + 1)


def apply_lip_sync(
    keys: dict[str, Any],
    action: dict[str, Any],
    character_spec: dict[str, Any],
    fps: int,
) -> None:
    alignment_path = action.get("alignment")
    if not alignment_path or not Path(alignment_path).is_file():
        log(f"alignment missing for speech {action['id']}")
        return
    data = json.loads(Path(alignment_path).read_text(encoding="utf-8"))
    visemes = data.get("visemes", [])
    words = data.get("words", [])
    mapping = character_spec.get("visemes") or {}
    viseme_keys: dict[str, Any] = {}
    for viseme in "ABCDEFGHX":
        key = resolve_key(keys, mapping.get(viseme) or viseme)
        if key is not None:
            viseme_keys[viseme] = key
    if visemes and viseme_keys:
        start_frame = int(action["start_frame"])
        end_frame = int(action["end_frame"])
        for frame in range(start_frame, end_frame + 1):
            local = (frame - start_frame) / fps
            active = next(
                (cue["viseme"] for cue in visemes if cue["start"] <= local < cue["end"]),
                "X",
            )
            for viseme, key in viseme_keys.items():
                key.value = 1.0 if viseme == active else 0.0
                key.keyframe_insert("value", frame=frame)
        return
    jaw = resolve_key(keys, "jaw_open") or resolve_key(keys, "mouth_open")
    if words and jaw is not None:
        start_frame = int(action["start_frame"])
        for word in words:
            begin = start_frame + round(float(word["start"]) * fps)
            finish = start_frame + round(float(word["end"]) * fps)
            jaw.value = 0.0
            jaw.keyframe_insert("value", frame=max(0, begin - 1))
            jaw.value = min(1.0, max(0.25, (finish - begin) / max(1, fps)))
            jaw.keyframe_insert("value", frame=begin)
            jaw.value = 0.0
            jaw.keyframe_insert("value", frame=max(begin + 1, finish))
        return
    log(f"no usable visemes or mouth shape keys for speech {action['id']}")


def apply_animation(bpy: Any, character: dict[str, Any], action: dict[str, Any]) -> None:
    armature = character.get("armature")
    animation_path = action.get("animation")
    if armature is None or not animation_path:
        log(f"cannot apply animation {action['id']}: no armature or path")
        return
    actions = load_actions(bpy, Path(animation_path))
    if not actions:
        log(f"no actions found in {animation_path}")
        return
    action_data = actions[0]
    if armature.animation_data is None:
        armature.animation_data_create()
    track = armature.animation_data.nla_tracks.new()
    track.name = action["id"]
    start = int(action["start_frame"])
    end = max(start + 1, int(action["end_frame"]))
    strip = track.strips.new(action_data.name, start, action_data)
    strip.action_frame_start = action_data.frame_range[0]
    strip.action_frame_end = action_data.frame_range[1]
    strip.frame_start = start
    strip.frame_end = end
    strip.blend_type = "REPLACE"
    strip.extrapolation = "NOTHING"
    if action.get("loop"):
        strip.repeat = max(
            1.0, (end - start) / max(1.0, action_data.frame_range[1] - action_data.frame_range[0])
        )


def load_actions(bpy: Any, path: Path) -> list[Any]:
    if not path.is_file():
        return []
    suffix = path.suffix.lower()
    if suffix == ".blend":
        with bpy.data.libraries.load(str(path), link=False) as (source, target):
            target.actions = source.actions
        return [action for action in target.actions if action is not None]
    before_actions = set(bpy.data.actions)
    before_objects = set(bpy.data.objects)
    if suffix in {".glb", ".gltf"}:
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    else:
        return []
    new_actions = [action for action in bpy.data.actions if action not in before_actions]
    for obj in set(bpy.data.objects) - before_objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    return new_actions


if __name__ == "__main__":
    raise SystemExit(main())
