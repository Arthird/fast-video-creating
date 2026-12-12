# Testing

The core test suite is offline and does not require Blender, Applio, WhisperX,
Rhubarb, a GPU, or ML models. External applications are mocked with fake
executables.

## Layout

```text
tests/
├── conftest.py          valid Blueprint and project fixtures
├── unit/                models, validation, graph, timeline, CLI, process, todo, voice, video
├── integration/         real FFmpeg voice pipeline, real Remotion, optional Blender smoke
└── e2e/                 full mocked-voice/fake-Blender sample
```

## Run

```bash
# Offline core
uv run pytest -m "not integration and not remotion and not blender and not e2e"

# Real FFmpeg with mock TTS/alignment
uv run pytest -m integration

# Real Remotion render
uv run pytest -m remotion

# Real Blender smoke (skipped if Blender is absent)
uv run pytest -m blender

# Full sample with fake Blender and real Remotion
uv run pytest -m e2e

# Everything
uv run pytest
```

## Markers

| Marker | Meaning |
|---|---|
| `integration` | Uses a real external application (currently FFmpeg) |
| `remotion` | Requires `remotion/node_modules` and a Chromium download |
| `blender` | Requires a real Blender installation; skipped otherwise |
| `e2e` | Full sample path with mocked voice and fake Blender |

## Coverage gates

```bash
uv run pytest -m "not integration and not remotion and not blender and not e2e" \
  --cov=blueprint --cov=studio --cov=cli --cov-fail-under=75
```

Blueprint validation and event-graph logic must be at least 85% covered. Do not
raise coverage with meaningless tests; prefer behavioral cases:

- valid/invalid parsing,
- unknown fields and action types,
- duplicate IDs, missing events/assets,
- cycles and impossible relationships,
- shared triggers, overlap, array-order independence,
- sequential speech with no artificial pause,
- property-based DAG generation,
- TODO compaction and preservation,
- CLI success/failure paths,
- fake executable success/failure/timeout/missing output.

## Fake executables

Tests create small executable scripts with a Python shebang and set tool
overrides such as:

```bash
STUDIO_BLENDER_BIN
STUDIO_APPLIO_BIN
STUDIO_WHISPERX_BIN
STUDIO_RHUBARB_BIN
STUDIO_EDGE_TTS_BIN
STUDIO_NPX_BIN
```

They simulate:

- successful execution and output creation,
- non-zero exit codes,
- missing executables,
- timeouts,
- missing or corrupt output files.

## Real integrations verified here

- Edge TTS synthesis (network).
- FFmpeg conversion/processing/encode.
- Remotion render.
- Full example project (real TTS/Remotion/FFmpeg, mock alignment, fake Blender
  scene render).

## Real integrations not verified here

- Blender scene render.
- Applio conversion.
- WhisperX alignment.
- Rhubarb viseme extraction.
- Piper/eSpeak synthesis.

Do not claim these work on this machine until they are run with the real
applications installed. See `docs/ENVIRONMENT.md`.

## Quality commands

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run blueprint schema --check
(cd remotion && npx tsc --noEmit)
```
