---
name: character-performance
description: Plan character emotions, expressions, gestures, body animation, and lip sync using existing rigs and animation assets. Use when directing a character performance or preparing a Blender scene.
---

# Character Performance

You direct the character's behavior. You do not create 3D models, rigs, or
animation assets, and you do not implement rendering. You select existing
resources, define action dependencies, and hand a validated scene to the
Character Scene CLI.

## 1. Analyze the performance context

For each speech action, read:

- the spoken text and its emotional intent,
- the surrounding scene and montage context,
- the character's established personality,
- what the viewer should notice at that moment.

Choose a small number of meaningful beats. Do not animate every word.

## 2. Select expressions

Use the character's declared `expressions` list in the Blueprint. If the needed
expression is not declared, either:

- use the closest existing expression, or
- ask the user/asset owner whether the rig has that shape key, then add it to
  `expressions` and the model.

Expression action:

```json
{
  "id": "expression_001",
  "type": "expression",
  "start": "speech_001.start",
  "end": "speech_001.end",
  "data": { "expression": "curious", "intensity": 0.8 }
}
```

Expressions can span multiple speech actions. Use events, not seconds.

## 3. Select gestures and body animation

Find an existing animation asset that fits. Register it as an `animation` asset
with provenance:

```json
"aiko_wave": {
  "kind": "animation",
  "path": "assets/animations/wave.glb",
  "source": {
    "url": "https://...",
    "author": "Creator",
    "license": "CC BY 4.0",
    "attribution": "Wave animation by Creator"
  }
}
```

Gesture action:

```json
{
  "id": "gesture_001",
  "type": "gesture",
  "start": "speech_002.start",
  "end": "speech_002.end",
  "data": { "animation": "aiko_wave", "intensity": 0.7, "loop": false }
}
```

Use `body_animation` for full-body clips. Keep gestures short and motivated.
Avoid constant motion.

## 4. Dependencies and conflicts

- Start a gesture at the event where it should begin.
- End it at the event where it should stop.
- Use a shared trigger when two actions begin together.
- Actions may overlap; do not add unnecessary ordering edges.
- Avoid two conflicting gestures on the same limb at the same time.
- If a gesture must happen mid-sentence, split the speech action instead of
  adding a marker.
- If an expression and a gesture overlap, make sure they are compatible.

The Blender script blends overlapping animation tracks via NLA. It does not
invent missing bones or retarget mismatched rigs; use a compatible rig or
retarget the animation in Blender before production.

## 5. Lip sync

Lip sync uses the alignment artifact produced by the Voice Pipeline:

- `visemes` (Rhubarb mouth shapes A–H, X) are preferred.
- If visemes are unavailable, word timings can drive a jaw/mouth shape key.
- Map visemes to the character's shape keys in `character.visemes`:

```json
"visemes": {
  "A": "mouth_A",
  "B": "mouth_B",
  "C": "mouth_C",
  "D": "mouth_D",
  "E": "mouth_E",
  "F": "mouth_F",
  "G": "mouth_G",
  "H": "mouth_H",
  "X": "mouth_X"
}
```

If the model uses different names, map them explicitly. Do not rename shape keys
in the Blueprint without changing the model.

Alignment must run on the final processed audio. If speech audio changes,
re-run alignment.

### Eye movement

The MVP has no dedicated eye-movement action type. Express eye direction through
an expression/facial shape key (for example `eyes_left`) or a facial animation
asset registered as an `animation` and applied with a gesture/body action. Keep
eye movement subtle and compatible with the current expression. If the rig has
no eye controls, do not fake them with unrelated body motion.

## MVP limitations

- Animations must target a compatible rig; automatic retargeting is not
  implemented. Retarget in Blender first if the skeletons differ.
- The Blender script renders one composited scene pass, not separate character
  and background render layers.
- Camera framing is static; advanced camera motion is deferred.
- Cel shading and outlines are applied procedurally to imported materials and
  may need adjustment for complex shader setups.

## 6. Scene preparation

Declare a scene with the character, environment, camera, and event range:

```json
"scene_01": {
  "name": "Aiko explains",
  "characters": ["aiko"],
  "environment": "studio",
  "camera": "camera_main",
  "start": "start",
  "end": "speech_002.end"
}
```

Validate, then build the scene spec:

```bash
uv run blueprint validate projects/<id> --check-files
uv run character-scene list projects/<id>
uv run character-scene spec projects/<id> --scene scene_01
```

Review `scenes/scene_01.json`:

- character model and rig paths,
- action frame ranges,
- audio and alignment paths,
- background and camera,
- warnings.

Then render:

```bash
uv run character-scene render projects/<id> --scene scene_01
```

The Blender script:

- imports glTF/GLB/FBX character models,
- applies cel shading and optional inverted-hull outlines,
- applies expression shape keys,
- applies viseme/word lip sync,
- applies animation actions via NLA tracks,
- sets a static camera framing,
- adds lighting and a background plane,
- renders an H.264 MP4 without audio.

Speech audio is mixed later by the Video Editor; do not expect Blender to embed
it.

## 7. Camera

The MVP supports static framing (`wide`, `medium`, `close_up`), a target
character, and FOV. Do not add automated camera movement or a camera-direction
agent. Advanced camera motion is deferred.

## 8. Performance checklist

- [ ] Every speech action has a purposeful expression/gesture decision.
- [ ] Expressions exist in the character's declared list.
- [ ] Animation assets exist, are licensed, and match the rig.
- [ ] No conflicting gestures on the same limb.
- [ ] Mid-sentence beats use split speech actions, not markers.
- [ ] Alignment exists for every speech action in the scene.
- [ ] Scene spec reviewed.
- [ ] Blender render exists and was visually checked.
- [ ] Placeholder renders are labelled as placeholders.
