# Blueprint Specification

`blueprint.json` is the project's single source of truth. The Pydantic models in
`blueprint/models.py` are authoritative; `blueprint/schema.json` is generated from
them with JSON Schema Draft 2020-12.

```bash
uv run blueprint schema --write
uv run blueprint schema --check
```

Never hand-edit the schema or add undocumented JSON fields.

## Top-level structure

```json
{
  "schema_version": "1.0",
  "project": { "...": "..." },
  "assets": { "...": "..." },
  "entities": { "...": "..." },
  "scenes": { "...": "..." }
}
```

- `schema_version`: currently `"1.0"`.
- `project`: identity, language, voice configuration, output settings.
- `assets`: asset ID -> local path + provenance.
- `entities`: entity ID -> typed entity with actions.
- `scenes`: optional scene ID -> scene definition.

Unknown fields are rejected at every level (`extra="forbid"`).

## Project

```json
"project": {
  "id": "example_project",
  "title": "Example Video",
  "language": {
    "narration": "en-US",
    "on_screen_text": "en-US",
    "subtitles": null
  },
  "voice": {
    "tts": {
      "provider": "edge-tts",
      "voice": "en-US-AriaNeural",
      "model": null,
      "rate": null,
      "pitch": null
    },
    "applio": {
      "enabled": false,
      "model": null,
      "index": null,
      "pitch": 0,
      "f0_method": "rmvpe",
      "index_rate": 0.5,
      "embedder_model": "contentvec",
      "verified_languages": []
    },
    "alignment": {
      "word_provider": "whisperx",
      "viseme_provider": "rhubarb",
      "model": "small",
      "align_model": null,
      "device": "auto",
      "compute_type": "int8"
    }
  },
  "output": {
    "width": 1920,
    "height": 1080,
    "fps": 30,
    "character_fps": 24,
    "container": "mp4",
    "video_codec": "libx264",
    "audio_codec": "aac",
    "audio_sample_rate": 48000,
    "audio_bitrate": "192k",
    "pixel_format": "yuv420p",
    "crf": 18
  }
}
```

`language.narration` is required. Do not default to English silently. Voice
providers must support that language. If Applio is enabled,
`applio.verified_languages` must include the narration language after human
verification.

## Assets

```json
"assets": {
  "room": {
    "kind": "image",
    "path": "assets/backgrounds/room.png",
    "source": {
      "url": "https://example.com/room",
      "author": "Creator",
      "license": "CC BY 4.0",
      "attribution": "Room by Creator, CC BY 4.0",
      "notes": "Downloaded 2026-01-01"
    }
  }
}
```

Kinds: `model`, `image`, `video`, `audio`, `music`, `sfx`, `animation`, `font`,
`other`.

Rules:

- Paths are relative POSIX paths inside the project.
- Absolute paths, `..`, empty components, and backslashes are rejected.
- Asset IDs are unique by dictionary key.
- External assets should record URL, author, license, and attribution.
- `blueprint validate --check-files` verifies every path exists.

## Entities

Entity IDs are global. Each entity has a `kind`, optional `name`, and `actions`.

### Character

```json
"aiko": {
  "kind": "character",
  "name": "Aiko",
  "model": "aiko_model",
  "rig": null,
  "expressions": ["neutral", "curious", "happy"],
  "visemes": {
    "A": "mouth_A", "B": "mouth_B", "C": "mouth_C", "D": "mouth_D",
    "E": "mouth_E", "F": "mouth_F", "G": "mouth_G", "H": "mouth_H",
    "X": "mouth_X"
  },
  "cel_shading": true,
  "outline": true,
  "actions": []
}
```

- `model` must reference an asset of kind `model`.
- `rig` is optional and must reference a model/animation asset.
- `expressions` are the allowed expression names for this character.
- `visemes` maps Rhubarb shapes to the model's shape keys.
- `cel_shading` and `outline` control the Blender treatment.

### Camera

```json
"camera_main": {
  "kind": "camera",
  "default_framing": "medium",
  "actions": []
}
```

Camera actions support static `framing` (`wide`, `medium`, `close_up`), optional
`target` character, and `fov`. Advanced movement is deferred.

### Environment

```json
"studio": {
  "kind": "environment",
  "background": "room",
  "actions": []
}
```

`background` must reference an image asset. A `background` action may also supply
the image.

### Audio

```json
"audio_bed": {
  "kind": "audio",
  "role": "music",
  "actions": []
}
```

Roles: `voice`, `music`, `sfx`. Music/sound-effect actions live here.

### Overlay

```json
"title_card": {
  "kind": "overlay",
  "actions": []
}
```

Overlay and video-insert actions live here.

## Actions

Every action:

```json
{
  "id": "speech_001",
  "type": "speech",
  "start": "start",
  "end": "speech_002.start",
  "data": { "...": "..." }
}
```

- `id` is globally unique and must match `[A-Za-z][A-Za-z0-9_-]*`.
- `type` is a discriminated union tag.
- `start`/`end` reference events.
- `data` is type-specific and rejects unknown fields.

### `speech`

Entity: character.

```json
"data": {
  "text": "This technology has an important advantage.",
  "audio": "speech_001_audio",
  "voice": null
}
```

`audio` is optional until the voice pipeline produces it; validation emits a
warning. `voice` optionally overrides the project TTS voice.

### `gesture` / `body_animation`

Entity: character.

```json
"data": {
  "animation": "aiko_wave",
  "intensity": 0.7,
  "loop": false
}
```

`animation` references an `animation` asset.

### `expression`

Entity: character.

```json
"data": { "expression": "curious", "intensity": 0.8 }
```

If the character declares expressions, the name must be one of them.

### `camera`

Entity: camera.

```json
"data": { "framing": "medium", "target": "aiko", "fov": 50.0 }
```

`target` must be a character entity.

### `background`

Entity: environment.

```json
"data": { "asset": "room", "fit": "cover", "blur": 0.0 }
```

### `overlay`

Entity: overlay.

Exactly one of `asset` (image) or non-empty `text`:

```json
"data": {
  "text": "The Simplicity\nAdvantage",
  "font": "font_main",
  "x": 0.5,
  "y": 0.2,
  "scale": 1.0,
  "opacity": 1.0,
  "max_width": 0.6,
  "font_size": 88,
  "color": "#FFFFFF",
  "animation": "pop"
}
```

`x`/`y`/`max_width` are normalized 0..1. `animation` is `none`, `fade`, or `pop`.
`font` is only valid for text and must reference a `font` asset.

### `video_insert`

Entity: overlay.

```json
"data": {
  "asset": "broll_clip",
  "fit": "cover",
  "volume": 0.0,
  "loop": false
}
```

`asset` must reference a `video` asset.

### `effect`

Entity: overlay.

```json
"data": { "effect": "vignette", "intensity": 0.5 }
```

Effects: `vignette`, `flash`, `blur`. The interval comes from events. Remotion
applies the effect; Blender is not involved.

### `sound_effect`

Entity: audio.

```json
"data": { "asset": "sfx_whoosh", "volume": 0.35 }
```

### `music`

Entity: audio.

```json
"data": {
  "asset": "music_theme",
  "volume": 0.35,
  "fade_in": 0.8,
  "fade_out": 1.2,
  "loop": true
}
```

`loop: true` derives the interval from events. Non-looping music uses the asset's
real duration as an intrinsic duration.

## Events

Only two reserved events exist:

- `start` — project start.
- `end` — project end.

Every action exposes:

- `<action_id>.start`
- `<action_id>.end`

An action may reference `start`, `end`, or another action's start/end event.

Rules:

- `start`/`end` references must exist.
- An action cannot start at `end` or end at `start`.
- An action cannot reference its own start as start or its own end as end.
- An action cannot start at its own end or end at its own start.
- `start == end` is rejected (empty interval).
- Actions may overlap.
- Multiple actions may share a trigger.
- Array order is organizational only.
- Cycles are rejected with a concrete path.

## Scenes

Scenes are optional. If absent, the character-scene CLI uses an implicit `main`
scene covering `start..end`.

```json
"scenes": {
  "scene_01": {
    "name": "Aiko explains",
    "characters": ["aiko"],
    "environment": "studio",
    "camera": "camera_main",
    "start": "start",
    "end": "speech_002.end"
  }
}
```

References must point to entities of the right kind. Scene start/end must be
valid events and must not be identical.

## Resolution semantics

`blueprint resolve` returns a deterministic execution graph with no absolute
timestamps. It includes:

- events,
- actions in topological order,
- dependency levels,
- edges,
- `start_after`, `end_before`, and `blocked_by` for each action.

Execution CLIs resolve real time later:

1. Intrinsic durations come from media: speech audio, non-looping music/SFX,
   non-looping video inserts.
2. Actions without intrinsic media (gestures, expressions, camera, background,
   text overlays, looping music) occupy the interval between their start and end
   events.
3. Start references are exact event times.
4. End references are upper bounds; the event occurs after all contributing
   actions.
5. The project end is after every action end.
6. Cycles or zero/negative project durations are errors.

This is why a sequential speech pair with `speech_002.start = speech_001.end`
has zero silence: both events resolve to the same time.

## Validation error codes

| Code | Meaning |
|---|---|
| `duplicate_action_id` | Same action ID in more than one entity |
| `unknown_event` | Event reference does not exist |
| `empty_action_interval` | Start and end are the same event |
| `self_event_reference` | Action references its own boundary |
| `impossible_start` / `impossible_end` | Uses project `end` as start or `start` as end |
| `action_not_allowed_on_entity` | Wrong action type for entity kind |
| `unknown_asset` | Asset ID not declared |
| `wrong_asset_kind` | Asset kind does not match use |
| `unknown_entity` | Entity reference does not exist |
| `invalid_camera_target` | Camera target is not a character |
| `unknown_expression` | Expression not declared by character |
| `duplicate_expression` | Character expression list has duplicates |
| `event_cycle` | Impossible event dependency cycle |
| `missing_asset_file` | `--check-files` and path is missing |
| `asset_outside_project` | Asset path escapes the project |
| `speech_audio_missing` | Warning: speech has no audio yet |
| `applio_language_unverified` | Applio enabled without language verification |
| `no_scenes` | Warning: implicit main scene will be used |

## Inspect and graph

```bash
uv run blueprint validate projects/<id> --check-files
uv run blueprint inspect projects/<id> --json
uv run blueprint graph projects/<id> --format mermaid
uv run blueprint graph projects/<id> --format json --out graph.json
uv run blueprint resolve projects/<id>
```
