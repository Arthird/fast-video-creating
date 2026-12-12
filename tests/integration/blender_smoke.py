"""Minimal Blender smoke scene.  Run by Blender's Python, not pytest."""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> None:
    import bpy

    args = sys.argv[sys.argv.index("--") + 1 :]
    output = Path(args[0])
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    cube.shape_key_add(name="Basis")
    key = cube.shape_key_add(name="Smile")
    key.value = 0.0
    key.keyframe_insert("value", frame=1)
    key.value = 1.0
    key.keyframe_insert("value", frame=5)
    bpy.ops.object.camera_add(location=(4, -4, 3))
    camera = bpy.context.object
    camera.rotation_euler = (1.1, 0.0, 0.8)
    bpy.context.scene.camera = camera
    bpy.ops.object.light_add(type="AREA", location=(3, -3, 5))
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 5
    scene.render.resolution_x = 160
    scene.render.resolution_y = 120
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(output)
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
