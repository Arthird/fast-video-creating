# AI Video Studio

A small, local, file-based, agent-driven video production system. One AI agent
coordinates existing tools — Blender, Edge TTS/Piper/eSpeak, Applio, WhisperX,
Rhubarb Lip Sync, Remotion, and FFmpeg — through four deterministic CLIs and five
Markdown Skills.

The system is designed for anime-style character videos:

- reusable 3D character with cel shading and outlines,
- anime-like 2D backgrounds,
- reusable animation and facial expressions,
- language-aware TTS plus optional Applio voice conversion,
- automated word/viseme alignment and lip sync,
- event-driven Blueprint with no manual timestamps,
- programmatic montage and visual effects in Remotion,
- final FFmpeg encode.

## Status

Implemented and verified on this machine:

- strict Blueprint models, generated JSON Schema, semantic validation;
- event graph, cycle detection, deterministic resolution;
- execution-time timeline resolution from real media durations;
- Blueprint, Voice Pipeline, Character Scene, and Video Editor CLIs;
- Edge TTS generation (real), FFmpeg audio processing (real);
- Remotion composition and render (real);
- final FFmpeg encode (real);
- offline unit/property/CLI tests and a mocked e2e pipeline;
- an example project with a real final MP4.

Not verified on this machine because the applications are not installed:

- real Blender scene rendering;
- real Applio conversion;
- real WhisperX word alignment;
- real Rhubarb viseme extraction.

Their integration boundaries are implemented and tested with fake executables.
The example uses mock alignment and a labelled placeholder scene. See
`docs/ENVIRONMENT.md` and `TODO.md`.

## Requirements

Core:

- Python 3.12 + [uv](https://docs.astral.sh/uv/)
- Node.js 24 LTS + npm
- FFmpeg + ffprobe

Production tools, installed separately:

- Blender 5.x
- Edge TTS, Piper, or eSpeak NG
- Applio (optional)
- WhisperX and/or Rhubarb Lip Sync

The repository does not vendor large applications or ML models.

## Install

```bash
uv sync --all-extras
(cd remotion && npm install)
```

`--all-extras` installs the optional `edge-tts` Python CLI. You can install TTS
tools separately if you prefer.

Check the environment:

```bash
uv run pytest -m "not integration and not remotion and not blender and not e2e"
uv run ruff check .
uv run mypy
uv run blueprint schema --check
```

## Quick start

### 1. Create a project

```bash
uv run blueprint init projects/my_video \
  --id my_video \
  --title "My Video" \
  --language en-US \
  --voice en-US-AriaNeural
```

The narration language is required before voice selection. For a non-English
project, pass a matching voice:

```bash
uv run blueprint init projects/mon_projet \
  --language fr-FR \
  --voice fr-FR-DeniseNeural
```

### 2. Fill the brief and Blueprint

Read `PROJECT_BRIEF.md`; fill what the user provided. Create entities, actions,
assets, and scenes. Use the **Blueprint Manager Skill** and validate after each
change:

```bash
uv run blueprint validate projects/my_video
uv run blueprint inspect projects/my_video
```

### 3. Generate speech and alignment

```bash
uv run voice-pipeline check projects/my_video --verify-tools
uv run voice-pipeline plan projects/my_video
uv run voice-pipeline run projects/my_video
```

Register the processed audio assets in the Blueprint and set each speech
action's `data.audio`. Validate again.

### 4. Render character scenes

```bash
uv run character-scene list projects/my_video
uv run character-scene spec projects/my_video --scene scene_01
uv run character-scene render projects/my_video --scene scene_01
```

### 5. Build and encode the montage

```bash
uv run video-editor build projects/my_video
uv run video-editor produce projects/my_video
```

The final video is written to `projects/my_video/output/<project_id>.mp4`.

## Example project

`projects/example_project/` contains a complete example:

- two speech actions using real Edge TTS,
- one gesture, one expression,
- one background, one music track, one SFX, one text overlay, one B-roll insert,
- a placeholder character/scene render,
- mock alignment (to avoid downloading ASR models),
- a final MP4 at `projects/example_project/output/example_project.mp4`.

Regenerate it:

```bash
uv run python scripts/build_example_project.py
```

The example is a production-path demonstration, not an artistic benchmark. Its
placeholder scene is generated with FFmpeg because no Blender/character asset is
bundled.

## Architecture

```text
PROJECT_BRIEF.md / PRODUCTION_PLAN.md / TODO.md
                    │
                    ▼
              Blueprint JSON  ◄── Pydantic models + generated schema
                    │
        ┌───────────┼───────────────┬────────────────┐
        ▼           ▼               ▼                ▼
  Blueprint CLI  Voice CLI   Character Scene CLI  Video Editor CLI
  validate       TTS         Blender spec +      Remotion props +
  graph          Applio      Blender render      Remotion render +
  resolve        FFmpeg      scene MP4           FFmpeg final encode
                 align
```

- **AGENTS.md** — the main agent's operational specification.
- **skills/** — five primary Skills: Blueprint Manager, TODO Manager, Script &
  Speech, Character Performance, Montage Director.
- **tools/** — concise micro-skills for Blender, TTS, Applio, Alignment,
  Remotion, and FFmpeg.
- **blueprint/** — models, schema, validation, graph, timeline.
- **studio/** — shared runtime, voice/Blender/video integrations.
- **cli/** — four independent CLI applications.
- **remotion/** — React/TypeScript composition.
- **tests/** — unit, property, integration, e2e.
- **docs/** — environment, Blueprint, voice, testing, troubleshooting.

## Blueprint in one minute

```json
{
  "schema_version": "1.0",
  "project": {
    "id": "demo",
    "title": "Demo",
    "language": {"narration": "en-US"},
    "voice": {"tts": {"provider": "edge-tts", "voice": "en-US-AriaNeural"}}
  },
  "assets": {},
  "entities": {
    "aiko": {
      "kind": "character",
      "model": "aiko_model",
      "actions": [
        {
          "id": "speech_001",
          "type": "speech",
          "start": "start",
          "end": "speech_002.start",
          "data": {"text": "This technology has an advantage."}
        }
      ]
    }
  },
  "scenes": {}
}
```

Events are `start`, `end`, `<action>.start`, `<action>.end`. There are no
absolute timestamps, word markers, or hidden trigger points. If a gesture must
occur mid-sentence, split the sentence into another speech action.

## Commands

```bash
# Blueprint
uv run blueprint validate <project> [--check-files]
uv run blueprint inspect <project>
uv run blueprint graph <project> --format mermaid
uv run blueprint resolve <project>
uv run blueprint schema --check

# Voice
uv run voice-pipeline check <project> --verify-tools
uv run voice-pipeline plan <project>
uv run voice-pipeline run <project>

# Character
uv run character-scene list <project>
uv run character-scene render <project> --scene <id>

# Video
uv run video-editor build <project>
uv run video-editor produce <project>
```

## Testing

```bash
# Offline core
uv run pytest -m "not integration and not remotion and not blender and not e2e"

# Real FFmpeg voice pipeline with mock TTS/alignment
uv run pytest -m integration

# Real Remotion render
uv run pytest -m remotion

# Real Blender (skipped if unavailable)
uv run pytest -m blender

# Full mocked-voice/fake-Blender sample
uv run pytest -m e2e

# Quality
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run blueprint schema --check
```

## Documentation

- `AGENTS.md` — main agent rules and workflow
- `docs/INSTALL.md` — installation and external tool setup
- `docs/ENVIRONMENT.md` — this machine's environment report
- `docs/BLUEPRINT.md` — full Blueprint specification
- `docs/VOICE.md` — language-aware voice selection
- `docs/TESTING.md` — test strategy and markers
- `docs/TROUBLESHOOTING.md` — common failures
- `docs/ASSETS.md` — provenance and licensing rules

## Design constraints

- One main agent; no multi-agent framework.
- File-based state; no database or queue.
- Thin adapters around external tools; no custom TTS/voice/renderer/encoder.
- Strict schema; no untyped JSON fields.
- Event dependencies; no manual seconds/frames in creative data.
- Language-aware voice selection; no silent English default.
- Reuse and license verification; no unlicensed voice models or assets.
- No silent failures; logs and actionable errors.
