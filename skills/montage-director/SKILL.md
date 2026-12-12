---
name: montage-director
description: Plan cuts, B-roll, overlays, transitions, music, and sound effects, then create the corresponding Blueprint actions. Use when shaping the edit or assembling the final composition.
---

# Montage Director

You make creative editing decisions and encode them as Blueprint actions. You do
not perform rendering. The Video Editor CLI turns the Blueprint plus rendered
scenes into a Remotion composition and FFmpeg deliverable.

## 1. Read the material

- Watch/listen to the rendered character scenes and speech.
- Read the script and scene plan.
- Identify the strongest visual moments, pauses, and transitions.
- Check what B-roll, images, music, and SFX already exist locally.
- Only request new assets after confirming the need and license.

## 2. Decide the edit

For each beat, decide:

- when to cut (use events, not absolute times),
- whether to stay on the character scene, cut to B-roll, or insert a visual,
- whether an overlay/popup clarifies the narration,
- whether a transition helps or distracts,
- where music and SFX support the rhythm.

Prefer cuts over decorative transitions. Do not add effects without a purpose.

## 3. Encode decisions as actions

### Scene cuts

Scenes are defined by `scenes` in the Blueprint. A scene render is a clip. The
Video Editor places it at the scene's resolved event time. To cut, declare
multiple scenes with event ranges.

### B-roll / video insert

```json
{
  "id": "broll_001",
  "type": "video_insert",
  "start": "speech_001.end",
  "end": "speech_002.end",
  "data": { "asset": "broll_clip", "fit": "cover", "volume": 0.0, "loop": false }
}
```

Register the video asset first. Use `loop: true` only when the clip should fill a
longer event interval.

### Text overlay

```json
{
  "id": "overlay_title",
  "type": "overlay",
  "start": "start",
  "end": "speech_001.end",
  "data": {
    "text": "The Simplicity\nAdvantage",
    "font": "font_main",
    "x": 0.5,
    "y": 0.2,
    "font_size": 88,
    "color": "#FFFFFF",
    "animation": "pop"
  }
}
```

Text overlays use exactly one of `text` or `asset`. `x`/`y` are normalized
0..1 coordinates. `animation` is `none`, `fade`, or `pop`. Fonts must be
registered as `font` assets.

### Image overlay

```json
{
  "id": "overlay_logo",
  "type": "overlay",
  "start": "speech_002.start",
  "end": "speech_002.end",
  "data": { "asset": "logo_image", "x": 0.82, "y": 0.12, "scale": 0.4, "opacity": 0.9 }
}
```

### Music

```json
{
  "id": "music_001",
  "type": "music",
  "start": "start",
  "end": "end",
  "data": {
    "asset": "music_theme",
    "volume": 0.35,
    "fade_in": 0.8,
    "fade_out": 1.2,
    "loop": true
  }
}
```

`loop: true` derives the music interval from events instead of the file length.
Without looping, the asset's real duration is intrinsic and can extend the
project end.

### Sound effect

```json
{
  "id": "sfx_001",
  "type": "sound_effect",
  "start": "speech_002.start",
  "end": "speech_002.end",
  "data": { "asset": "sfx_whoosh", "volume": 0.35 }
}
```

### Visual effect

```json
{
  "id": "effect_001",
  "type": "effect",
  "start": "speech_002.start",
  "end": "speech_002.end",
  "data": { "effect": "vignette", "intensity": 0.5 }
}
```

Effects are `vignette`, `flash`, and `blur`. Use them sparingly. The interval is
event-driven; do not add absolute times.

### Transitions

The MVP Remotion composition applies a short fade between scene clips. For a
hard cut, use adjacent scenes; for a fade, the builder marks later scenes with a
short fade. Do not add a separate transition entity.

## 4. Timing rules

- Use event references only. No absolute seconds or frames in the Blueprint.
- To place an insert mid-sentence, split the speech action first.
- Overlaps are allowed. Do not add ordering edges just to force a visual order.
- Keep music/SFX intervals bounded by meaningful events.
- After changes, validate and resolve:

```bash
uv run blueprint validate projects/<id>
uv run blueprint graph projects/<id> --format mermaid
uv run blueprint resolve projects/<id>
```

## 5. Build and render

```bash
uv run video-editor build projects/<id>
uv run video-editor render projects/<id>
uv run video-editor encode projects/<id>
# or all at once:
uv run video-editor produce projects/<id>
```

`build`:

- probes real speech/music/SFX/video durations,
- resolves events to frames,
- requires scene renders,
- copies assets into the Remotion public directory,
- writes `renders/remotion/montage/props.json`.

`render` uses Remotion and writes `renders/montage.mp4`.

`encode` uses FFmpeg and writes `output/<project_id>.<container>`.

## 6. Review

Watch the final video with sound:

- Are cuts motivated?
- Is the character visible when needed?
- Do overlays sit inside safe areas?
- Is music under the voice?
- Are SFX too loud or too frequent?
- Is the ending clean?
- Does the duration match the content?

Apply corrections by editing the Blueprint and re-running the affected stage.
Do not manually edit generated Remotion props as the source of truth.

## 7. Montage checklist

- [ ] Every B-roll/overlay/music/SFX action has a registered asset.
- [ ] Event ranges are intentional and validated.
- [ ] No absolute times or markers in the Blueprint.
- [ ] Music/SFX volumes are sensible.
- [ ] Visual effects are motivated and not overused.
- [ ] Scene renders exist for every declared scene.
- [ ] Remotion props resolve from real durations.
- [ ] Final video reviewed with audio.
- [ ] Human feedback applied and re-encoded.
