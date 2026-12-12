---
name: blueprint-manager
description: Create, edit, validate, inspect, and resolve the event-driven production Blueprint. Use whenever project structure, actions, assets, entities, scenes, or event dependencies change.
---

# Blueprint Manager

The Blueprint (`blueprint.json`) is the project's single source of truth. It is
strictly typed by `blueprint/models.py` and validated by
`blueprint/validation.py`. Never treat it as an arbitrary JSON dictionary.

## Rules

1. **Preserve existing IDs.** Do not rename an action/entity/asset unless the
   change is intentional and all references are updated.
2. **Use only documented fields.** Unknown fields are rejected by Pydantic.
   Never add ad-hoc markers, offsets, timestamps, or metadata fields.
3. **No absolute timing.** Never add seconds, frames, or start times. Use event
   references only.
4. **No internal markers.** Only `start`, `end`, `<action>.start`, and
   `<action>.end` exist.
5. **Unique action IDs.** Action IDs are global across entities.
6. **Validate after every edit.** Run the CLI before moving on.
7. **Keep event semantics simple.** Start references are exact; end references
   are bounds. The graph must remain acyclic.
8. **Register assets before referencing them.** Asset IDs must exist and the
   kind must match the action.
9. **Use scenes for explicit shots.** If no scenes are declared, the implicit
   `main` scene covers `start..end`.

## Recommended editing procedure

1. Read the current Blueprint and run:

```bash
uv run blueprint validate projects/<id>
uv run blueprint inspect projects/<id>
```

2. Make the smallest possible edit.
3. Validate again:

```bash
uv run blueprint validate projects/<id>
```

4. Inspect the dependency graph when adding/changing events:

```bash
uv run blueprint graph projects/<id> --format mermaid
uv run blueprint resolve projects/<id>
```

5. If the edit affects assets or production inputs, check files:

```bash
uv run blueprint validate projects/<id> --check-files
```

## Action template

```json
{
  "id": "speech_001",
  "type": "speech",
  "start": "start",
  "end": "speech_002.start",
  "data": {
    "text": "This technology has an important advantage.",
    "audio": "speech_001_audio"
  }
}
```

## Supported action types

- `speech` (character): `text`, optional `audio` asset, optional `voice`.
- `gesture` (character): `animation` asset, `intensity` 0..1, `loop`.
- `expression` (character): `expression` name, `intensity` 0..1.
- `body_animation` (character): `animation` asset, `intensity`, `loop`.
- `camera` (camera): `framing` (`wide`/`medium`/`close_up`), optional `target`
  character, `fov`.
- `background` (environment): `asset` image, `fit`, `blur`.
- `overlay` (overlay): exactly one of `asset` (image) or `text`; optional `font`
  asset; normalized `x`/`y`, `scale`, `opacity`, `max_width`, `font_size`,
  `color`, `animation`.
- `video_insert` (overlay): `asset` video, `fit`, `volume`, `loop`.
- `sound_effect` (audio): `asset` sfx, `volume`.
- `music` (audio): `asset` music, `volume`, `fade_in`, `fade_out`, `loop`.

Do not put an action type on the wrong entity kind. The validator enforces this.

## Event patterns

### Sequential speech with no gap

```json
speech_001: start = "start",          end = "speech_002.start"
speech_002: start = "speech_001.end", end = "end"
```

This produces zero silence between the two audio clips.

### Synchronized gesture

```json
gesture_001: start = "speech_002.start", end = "speech_002.end"
```

### Shared trigger

Multiple actions may use the same event. That does not create a dependency
between them.

### Overlap

Actions may overlap. Do not add ordering edges just to make the array look
sequential.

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
      "attribution": "Room by Creator, CC BY 4.0"
    }
  }
}
```

Paths must be relative POSIX paths inside the project. Do not use absolute paths
or `..`. Record provenance for external assets. Asset kinds must match use:
model, image, video, audio, music, sfx, animation, font, other.

## Scenes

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

Scene start/end use events, not times. Scene references must point to entities of
the right kind.

## Schema discipline

`blueprint/schema.json` is generated from Pydantic models. Never edit it by hand.

```bash
uv run blueprint schema --write
uv run blueprint schema --check
```

If a needed field is missing, change the Pydantic model, regenerate the schema,
add tests, and update the documentation. Do not bypass validation with extra
JSON fields.

## Validation errors

Read the issue `code`, `path`, and `message`. Common fixes:

- `duplicate_action_id` — rename the new action or remove the duplicate.
- `unknown_event` — create the referenced action or fix the event name.
- `event_cycle` — break the mutual dependency; use a shared trigger instead.
- `unknown_asset` / `wrong_asset_kind` — add the asset or correct the ID/kind.
- `action_not_allowed_on_entity` — move the action to the correct entity kind.
- `unknown_expression` — add the expression to the character's `expressions` or
  use a declared one.
- `speech_audio_missing` — warning until the voice pipeline registers audio.
