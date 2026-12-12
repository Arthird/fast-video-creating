---
name: blender
description: Micro-skill for invoking Blender 5.x in background mode to assemble and render character scenes. Use when a project has a rigged character and animation assets.
---

# Blender

## 1. What it does

Blender is the 3D application used for character scene assembly and rendering:
importing glTF/GLB/FBX characters, applying shape keys and animation actions,
cel shading, outlines, lighting, camera framing, backgrounds, and H.264 output.

The studio does not implement a renderer. It runs Blender's Python API through
the installed Blender executable.

## 2. Where it is installed

Blender 5.x is expected on `PATH`, or set:

```bash
export STUDIO_BLENDER_BIN=/opt/blender/blender
```

This repository does **not** vendor Blender.

## 3. How to check availability

```bash
blender --version
# or
"$STUDIO_BLENDER_BIN" --version
```

The Voice/Character CLIs report missing tools with an install hint.

## 4. How the CLI invokes it

`character-scene render` runs:

```bash
blender --background --factory-startup \
  --python cli/character_scene/blender_script.py \
  -- <project>/scenes/<scene>.json
```

The scene JSON is an execution artifact, not the creative Blueprint. It contains
absolute media paths, frame ranges, character actions, background, and camera
settings.

## 5. Important arguments

- `--background` — no UI; required for automation.
- `--factory-startup` — predictable startup state; avoids user add-on/config
  drift.
- `--python <file>` — execute the scene script.
- `-- <args>` — everything after `--` is passed to the script.

The Blender script uses only `bpy` and the standard library because Blender's
bundled Python is not the project's Python environment.

## 6. Input and output formats

Input:

- Character: `.glb`, `.gltf`, or `.fbx`.
- Animation: `.glb`, `.gltf`, `.fbx`, or `.blend` action library.
- Background: image file.
- Alignment: JSON with words and/or visemes.
- Scene spec: JSON from `character-scene spec`.

Output:

- H.264 MP4 at the project's `character_fps`, without audio.
- Blender logs captured in the project `logs/` directory.

Speech audio is mixed later by the Video Editor.

## 7. Compatibility restrictions

- Blender 5.x API is the target. Older versions may differ.
- glTF/GLB/FBX are supported. A `.blend` character file is not accepted directly;
  export the character as glTF or FBX.
- Animation clips must target a compatible rig. The script does not retarget
  mismatched skeletons; use Blender's retargeting tools first.
- Cel shading uses EEVEE's Shader-to-RGB. Cycles falls back to the imported
  materials.
- Outlines use an inverted-hull Solidify modifier.
- Camera movement is static in the MVP.
- EEVEE in background mode may require a working GPU/GL context. If it fails,
  use Cycles (CPU) or a Blender build with software GL.

## 8. Common failures

- **`blender: command not found`** — install Blender or set
  `STUDIO_BLENDER_BIN`.
- **Missing character/animation file** — check the Blueprint asset path and run
  `blueprint validate --check-files`.
- **No shape keys** — expressions/lip sync are skipped with a log message; verify
  the model and `character.visemes`.
- **No actions in animation asset** — verify the clip is exported with animation.
- **Rig mismatch** — the action applies incorrectly or not at all; retarget or
  use a matching rig.
- **Render produced no file** — inspect `logs/*_blender_*.log`; check output
  codec/path and disk space.
- **EEVEE/GL failure in headless mode** — try Cycles or a software-GL setup.

If Blender is unavailable, the integration boundary is tested with a fake
executable; do not claim a real Blender render was verified.
