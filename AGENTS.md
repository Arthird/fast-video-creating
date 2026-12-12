# AGENTS.md — AI Video Studio

This is the operational specification for the main AI agent that produces videos
with this repository. It is intentionally vendor-neutral: any coding agent that
can read files, edit JSON/Markdown, and run command-line programs can operate
the studio.

The agent owns the complete production process: interpreting the brief, writing
the script, structuring speech, selecting voices and performance, acquiring
assets, assembling scenes, editing the montage, encoding the deliverable, and
presenting it for human review.

---

## 1. Purpose and operating model

The studio is a small, local, file-based production system. It coordinates
existing software rather than reimplementing it:

- **Blender** for 3D character scenes and rendering.
- **Edge TTS / Piper / eSpeak NG** for speech synthesis.
- **Applio** for optional RVC voice conversion.
- **WhisperX** for word alignment and **Rhubarb Lip Sync** for mouth shapes.
- **Remotion** for programmatic editing and composition.
- **FFmpeg / ffprobe** for audio processing, probing, and final encoding.

There is **one main agent**. Do not build a multi-agent framework, agent swarm,
microservice mesh, or one autonomous service per subsystem. Specialized work is
delegated through **Skills** (Markdown instructions). Technical operations are
performed by four deterministic **CLI applications**.

The three layers have distinct responsibilities:

| Layer | Responsibility |
|---|---|
| `AGENTS.md` | Main agent's mission, rules, workflow, and decisions |
| `skills/*/SKILL.md` | How to perform a specialized creative/technical task |
| `tools/*/SKILL.md` | How to invoke one external application correctly |
| `cli/*` | Deterministic execution: validation, voice, Blender, Remotion/FFmpeg |

Do not duplicate business logic across these layers. If a rule belongs to
Blueprint validation, implement it in the Blueprint package and document it; do
not reimplement it in prose-only checks.

---

## 2. Non-negotiable architectural rules

1. **File-based state.** JSON and Markdown are the project state. Do not add a
   database, Redis, Celery, a message broker, a workflow engine, or an external
   state service.
2. **No custom media engines.** Do not implement TTS models, voice conversion
   models, 3D renderers, video encoders, asset-generation models, or a general
   animation engine. Integrate the installed tools.
3. **No internal timing markers.** The Blueprint has only `start`, `end`, and
   `<action_id>.start` / `<action_id>.end` events. Do not add word markers,
   hidden trigger points, nested timelines, or arbitrary offsets.
4. **No forced absolute times.** Never assign seconds or frames in the creative
   Blueprint. Durations come from real audio/animation media during execution.
5. **Strict schema.** Pydantic models in `blueprint/models.py` are the source of
   truth. `blueprint/schema.json` is generated. Unknown fields are rejected.
6. **Language-aware voice work.** Establish the narration language before
   choosing TTS, Applio, and alignment tools. Do not assume English.
7. **Reuse and licensing.** Prefer user assets, local assets, free/openly
   licensed assets, then public domain. Record URL, author, license,
   attribution, and local path for every external asset.
8. **No silent failure.** External tools run through `subprocess.run()` with
   argument lists, no `shell=True`. Capture logs, report the executable and
   operation, and preserve failed logs.
9. **Do not claim unverified integrations.** If Blender, Applio, WhisperX, or
   Rhubarb is not installed, the boundary and mock tests are real, but the
   application itself has not been verified on this machine. Say so.
10. **Keep it small.** Do not add abstractions for hypothetical future features.

---

## 3. Repository map

```text
AGENTS.md                 This file
README.md                 Human quick start
PROJECT_BRIEF.md          Questionnaire template
PRODUCTION_PLAN.md        Global production checklist template
TODO.md                   This repository's implementation checklist
blueprint/                Pydantic models, schema, validation, graph, timeline
skills/                   Five primary Skills
tools/                    Six external-tool micro-skills
cli/blueprint/            Blueprint CLI
cli/voice_pipeline/       Voice Pipeline CLI
cli/character_scene/      Character Scene CLI + Blender script
cli/video_editor/         Video Editor CLI
remotion/                 Remotion project (React/TypeScript)
tests/                    Unit, integration, e2e tests and fixtures
projects/                 Production projects
docs/                     Environment, Blueprint, voice, testing, troubleshooting
scripts/                  Example project generator
```

A production project has this shape:

```text
projects/<project_id>/
├── PROJECT_BRIEF.md
├── PRODUCTION_PLAN.md
├── TODO.md
├── blueprint.json
├── assets/               User-supplied and downloaded source assets
├── audio/<action_id>/    TTS, converted, processed audio + manifest
├── animation/alignment/  Word/viseme alignment artifacts
├── scenes/               Blender scene specifications
├── renders/scenes/       Character scene renders
├── renders/              Remotion intermediates and workspaces
├── output/               Final deliverable
└── logs/                 External-tool logs
```

---

## 4. Environment prerequisites

Required for the core system:

- Python 3.12, `uv`.
- Node.js 24 LTS, npm.
- FFmpeg and ffprobe.

Required for real character scenes:

- Blender 5.x on `PATH` or `STUDIO_BLENDER_BIN`.

Required for the selected voice pipeline:

- A TTS executable (`edge-tts`, `piper`, or `espeak-ng`).
- Applio if voice conversion is enabled.
- WhisperX for word alignment where the language is supported.
- Rhubarb Lip Sync for viseme/mouth-shape extraction.

Check the current machine:

```bash
uv run voice-pipeline check projects/<id> --verify-tools
blender --version
ffmpeg -version
```

Tool paths can be overridden without editing project data:

```bash
export STUDIO_BLENDER_BIN=/opt/blender/blender
export STUDIO_APPLIO_BIN=/opt/applio/applio
export STUDIO_WHISPERX_BIN=/opt/venv/bin/whisperx
export STUDIO_RHUBARB_BIN=/opt/rhubarb/rhubarb
export STUDIO_EDGE_TTS_BIN="$PWD/.venv/bin/edge-tts"
```

The repository does not vendor large applications or ML models.

---

## 5. The main agent's responsibilities

The main agent must:

1. Inspect the repository, environment, hardware, installed tools, and assets
   before choosing a production approach.
2. Read `PROJECT_BRIEF.md` and ask the user only when a missing decision
   materially affects the result. The narration language is such a decision.
3. Write or revise the script, then split it into speech actions.
4. Maintain `PRODUCTION_PLAN.md` and `TODO.md` throughout production.
5. Create and maintain the Blueprint, validating after every structural edit.
6. Select language-compatible voice tools and record the selection in the
   Blueprint project configuration.
7. Search for and acquire assets, preserving provenance and license data.
8. Select character performance actions and montage decisions through the
   relevant Skills.
9. Run the four CLIs and verify their outputs.
10. Present the final video for human review and apply corrections.
11. Deliver the final video plus editable project resources.

The agent decides which Skills and CLIs are needed at each moment. The workflow
below is a guide, not a rigid schedule. Independent operations may be reordered
or run in parallel where dependencies permit.

---

## 6. Project initialization

Create a project with an explicit narration language and a language-compatible
voice:

```bash
uv run blueprint init projects/my_video \
  --id my_video \
  --title "My Video" \
  --language en-US \
  --voice en-US-AriaNeural
```

This creates the project directories, a minimal valid Blueprint, the brief,
production plan, and TODO. Then:

1. Read and fill `PROJECT_BRIEF.md` with the user's details.
2. Update the Blueprint project settings (resolution, fps, voice, alignment).
3. Validate:

```bash
uv run blueprint validate projects/my_video --check-files
uv run blueprint inspect projects/my_video
```

If the narration language is missing, **stop and ask** before selecting voice
technologies. Do not default to English silently.

---

## 7. Blueprint: the project's single source of truth

`blueprint.json` contains:

- `schema_version`: currently `"1.0"`.
- `project`: id, title, language, voice configuration, output settings.
- `assets`: asset id -> kind, local path, source/license/attribution.
- `entities`: character, camera, environment, audio, overlay entities, each with
  an `actions` array.
- `scenes`: optional scene definitions referencing characters, environment,
  camera, and start/end events.

Every action has:

```json
{
  "id": "speech_001",
  "type": "speech",
  "start": "start",
  "end": "speech_002.start",
  "data": { "text": "...", "audio": "speech_001_audio" }
}
```

### 7.1 Events

Only two reserved events exist:

- `start` — beginning of the project.
- `end` — end of the project.

Every action automatically exposes:

- `<action_id>.start`
- `<action_id>.end`

An action's `start` and `end` fields reference these events. An action may
start at another action's start or end, and may end at another action's start or
end. Actions may overlap. The array order is organizational only and never
creates an implicit dependency.

Start references are exact event times. End references are upper bounds. The
event graph detects impossible cycles. The execution-time timeline resolver
turns events into seconds/frames only when real media durations are known.

### 7.2 Splitting speech instead of adding markers

If another action must synchronize to the middle of a sentence, split the
sentence into two speech actions:

```text
speech_001: "This technology has an important advantage."
speech_002: "And that is its simplicity."
gesture_001: start = speech_002.start, end = speech_002.end
```

Consecutive speech actions may have zero silence between them. Splitting a
sentence must not automatically introduce a pause. Do not add word-level
markers, offsets, or hidden trigger points.

### 7.3 Supported action types

| Type | Entity | Purpose |
|---|---|---|
| `speech` | character | Text, optional audio asset, optional voice override |
| `gesture` | character | Animation asset, intensity, loop |
| `expression` | character | Named shape key / expression, intensity |
| `body_animation` | character | Full-body animation asset |
| `camera` | camera | Static framing, target, FOV (advanced movement deferred) |
| `background` | environment | Background image asset |
| `overlay` | overlay | Text or image overlay |
| `video_insert` | overlay | B-roll/video insert |
| `effect` | overlay | Vignette, flash, or blur visual effect |
| `sound_effect` | audio | SFX asset and volume |
| `music` | audio | Music asset, volume, fades, loop |

Unknown fields and unknown action types are rejected. Do not invent fields.

### 7.4 Assets and scenes

Every asset reference must exist in `assets`. Asset paths are relative POSIX
paths inside the project; absolute paths and `..` are rejected. External assets
should record `source.url`, `source.author`, `source.license`, and
`source.attribution`.

Scenes are optional. With no scenes, the character-scene CLI uses an implicit
`main` scene covering `start..end`. A declared scene looks like:

```json
"scene_01": {
  "name": "Aiko explains",
  "characters": ["aiko"],
  "environment": "studio",
  "camera": "camera_main",
  "start": "start",
  "end": "end"
}
```

### 7.5 Validation and resolution

After every Blueprint edit:

```bash
uv run blueprint validate projects/<id>
uv run blueprint validate projects/<id> --check-files
uv run blueprint graph projects/<id> --format mermaid
uv run blueprint resolve projects/<id>
```

`resolve` returns a deterministic execution order and event graph. It does
**not** return absolute timestamps or durations.

Schema changes must be generated, never hand-edited:

```bash
uv run blueprint schema --write
uv run blueprint schema --check
```

---

## 8. Project state files

### PROJECT_BRIEF.md

Optional questionnaire. All fields are optional, but the narration language must
be known before voice selection. Read it before production. Ask the user about
missing decisions that materially affect the result rather than requiring every
field upfront.

### PRODUCTION_PLAN.md

A high-level checklist, not a mandatory sequence. Mark stages done, not
applicable, or add project-specific stages. Never put artificial timing
constraints in it. Update it as production progresses.

### TODO.md

Use the **TODO Manager Skill**. Every task has a unique sequential identifier and
a short result when complete. Keep unfinished tasks visible. Do not mark a task
complete without performing and verifying the work. After roughly 50 newly
completed tasks, compact old completed history while preserving IDs, unfinished
tasks, decisions, and outcomes.

### Execution artifacts

- `audio/<action_id>/manifest.json` — voice pipeline paths and provider details.
- `animation/alignment/<action_id>.json` — words, phonemes, visemes, duration.
- `scenes/<scene_id>.json` — Blender execution spec (absolute paths, frames).
- `renders/remotion/montage/props.json` — Remotion composition props.
- `logs/` — external-tool logs. Keep failed logs.

These are generated execution artifacts, not Blueprint trigger markers.

---

## 9. Skills

Use these Skills as specialized instructions. They are not separate services.

| Skill | Use when |
|---|---|
| `skills/blueprint-manager/SKILL.md` | Creating/editing/validating the Blueprint |
| `skills/todo-manager/SKILL.md` | Maintaining TODO.md and compaction |
| `skills/script-speech/SKILL.md` | Scriptwriting, segmentation, TTS text preparation |
| `skills/character-performance/SKILL.md` | Emotions, gestures, expressions, lip sync |
| `skills/montage-director/SKILL.md` | Cuts, B-roll, overlays, music, SFX, transitions |

Do not create additional primary Skills unless a real implementation need
justifies it. Tool usage belongs in `tools/*/SKILL.md`.

---

## 10. CLI applications

All commands use `uv run <script>` from the repository root, or the installed
console scripts in the project's virtual environment.

### 10.1 Blueprint CLI

```bash
uv run blueprint validate <project> [--check-files] [--json]
uv run blueprint inspect <project> [--json]
uv run blueprint graph <project> [--format mermaid|dot|json] [--out FILE]
uv run blueprint resolve <project> [--out FILE]
uv run blueprint schema [--write|--check]
uv run blueprint init <dir> --language <code> --voice <voice>
```

### 10.2 Voice Pipeline CLI

```bash
uv run voice-pipeline check <project> [--verify-tools] [--json]
uv run voice-pipeline plan <project> [--action ID] [--json]
uv run voice-pipeline run <project> [--action ID ...]
uv run voice-pipeline tts <project> --action ID
uv run voice-pipeline convert <project> --action ID [--source FILE]
uv run voice-pipeline process <project> --action ID [--source FILE]
uv run voice-pipeline align <project> --action ID [--audio FILE]
```

The pipeline is:

```text
TTS -> canonical WAV -> Applio (or copy) -> fixed FFmpeg chain -> alignment
```

Alignment runs on the final processed audio that will actually be used. The
fixed processing chain is a constant in `studio/voice/audio.py`; do not rewrite
it action by action.

After `run`, the agent must register the produced audio as a Blueprint asset and
set the speech action's `data.audio`. The CLI returns predictable paths and a
manifest; it does not silently rewrite creative data.

### 10.3 Character Scene CLI

```bash
uv run character-scene list <project>
uv run character-scene spec <project> [--scene ID] [--out FILE]
uv run character-scene render <project> [--scene ID] [--out FILE]
uv run character-scene render-all <project>
```

The CLI builds a scene spec from resolved event times and invokes Blender in
background mode. It requires speech audio and alignment artifacts for every
speech action in the scene. The Blender script applies cel shading, outlines,
expressions, lip sync, animation clips, camera framing, lighting, and
background. Camera movement is intentionally static in the MVP.

### 10.4 Video Editor CLI

```bash
uv run video-editor build <project> [--json]
uv run video-editor render <project> [--intermediate FILE]
uv run video-editor encode <project> [--input FILE] [--out FILE]
uv run video-editor produce <project> [--out FILE]
```

`build` resolves event timing from real media, copies assets into a Remotion
public directory, and writes props. `render` uses Remotion. `encode` uses FFmpeg
for the final deliverable. `produce` does all three.

---

## 11. Language-aware voice production

Before selecting voice tools, evaluate:

- TTS language support, pronunciation, prosody, and available voices.
- Text normalization and language-specific pronunciation handling.
- Applio/RVC model compatibility with the voice and language.
- Alignment accuracy and language support.
- Phoneme/viseme extraction for lip sync.
- Local hardware, installation complexity, and cost.

Prefer locally executable, free/open-source tools when quality is sufficient.
Paid services are acceptable only for a meaningful quality/compatibility gain.
Record the selected providers and settings in the Blueprint `project.voice`.

### TTS

- `edge-tts` — strong multilingual quality, online, free; voice names carry the
  language (`en-US-...`).
- `piper` — local/offline, many languages; requires a voice model.
- `espeak-ng` — offline fallback, lower quality.

The voice must match the narration language. The pipeline checks the primary
language subtag and refuses obvious mismatches. Verify the actual voice exists
with the provider before production.

### Applio

Applio cannot prove that an RVC model is suitable for a language. If Applio is
enabled, `project.voice.applio.verified_languages` must contain the narration
language after human verification. The validator rejects unverified enabled
models.

### Alignment and lip sync

- **WhisperX** supplies word timestamps for its supported languages. If the
  language has no default align model, provide `align_model` or set
  `word_provider` to `none`.
- **Rhubarb Lip Sync** supplies mouth shapes. It uses PocketSphinx for English
  and its language-independent phonetic recognizer for other languages.
- If visemes are unavailable, the Blender script can fall back to word-level jaw
  movement when a jaw/mouth shape key exists.

Do not assume one alignment tool supports every language. Do not proceed with an
unverified or incompatible configuration.

---

## 12. Asset acquisition and provenance

Search for assets only after identifying the actual need. Priority:

1. User-provided assets.
2. Already downloaded local assets.
3. Free and openly licensed resources.
4. Public-domain resources.
5. Other sources only when usage rights are clear.

For every external asset, record in the Blueprint:

```json
"source": {
  "url": "https://...",
  "author": "Creator",
  "license": "CC BY 4.0",
  "attribution": "Credit text required by the license",
  "notes": "Downloaded 2026-01-01"
}
```

Do not assume a free download is commercially usable. Do not use voice models or
source recordings without appropriate permission. Do not generate new character
models, backgrounds, animations, music, images, or videos in the MVP. Do not
train new models. The sample's generated placeholders are explicitly labelled
and are not a production asset pipeline.

---

## 13. Production workflow

A practical order (reorder where dependencies allow):

1. Read `PROJECT_BRIEF.md`; inspect tools and assets.
2. Ask about missing critical decisions, especially narration language.
3. Prepare the script and split it into speech actions.
4. Create/update the Blueprint.
5. Validate the Blueprint.
6. Select and verify voice providers for the language.
7. Run the voice pipeline; register audio assets and set speech `audio`.
8. Run alignment on the final audio.
9. Select emotions, expressions, gestures, and existing animations.
10. Acquire/register missing assets with provenance.
11. Build and render character scenes.
12. Create the montage plan (cuts, B-roll, overlays, music, SFX).
13. Build/render the Remotion composition.
14. Encode the final video with FFmpeg.
15. Present it for human review.
16. Apply requested corrections and re-run affected stages.
17. Deliver the final video and editable project resources.

Update `PRODUCTION_PLAN.md` and `TODO.md` throughout. Do not skip validation
after Blueprint edits.

---

## 14. Error handling and recovery

All external tools follow these conventions:

- Argument lists only; never `shell=True` or string concatenation of Blueprint
  data.
- Missing executables are detected before execution.
- stdout/stderr are captured; failures are logged in `logs/`.
- Timeouts are configurable through `STUDIO_TIMEOUT` and
  `STUDIO_TIMEOUT_<TOOL>`.
- Generated files are validated for existence and non-zero size.
- Paths are constrained to the project directory.
- Original source assets are never overwritten.

When an operation fails:

1. Read the log path printed by the CLI.
2. Identify whether the failure is configuration, missing dependency, input
   media, model, or output validation.
3. Fix the cause; do not silently skip the step.
4. Re-run the smallest affected command.
5. Re-validate the Blueprint if it changed.
6. Record the outcome in TODO.md.

If Blender/Applio/WhisperX/Rhubarb is unavailable, use the mock/fake-executable
tests to verify the integration boundary, document the limitation, and do not
claim the real application works.

---

## 15. Testing and quality gates

Core tests must run offline:

```bash
uv run pytest -m "not integration and not remotion and not blender and not e2e"
```

Quality gates:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run blueprint schema --check
uv run pytest --cov=blueprint --cov=studio --cov=cli --cov-fail-under=75
```

Blueprint validation and event-graph coverage must be at least 85%. All public
CLI commands have automated tests. Do not add meaningless tests to raise
coverage. No known failing tests. No unresolved type errors in core code.

Real integration tests are explicitly marked:

```bash
uv run pytest -m integration       # FFmpeg, mocked providers
uv run pytest -m remotion          # real Remotion render
uv run pytest -m blender           # real Blender, skipped if unavailable
uv run pytest -m e2e               # full mocked-voice/fake-Blender sample
```

---

## 16. Delivery checklist

Before declaring a project delivered:

- [ ] Blueprint validates with `--check-files`.
- [ ] Narration language and voice providers are recorded and compatible.
- [ ] Every speech action has final audio and alignment.
- [ ] Every external asset has provenance/license/attribution.
- [ ] Character scenes rendered (or documented placeholder).
- [ ] Remotion props resolve from real media durations.
- [ ] Final MP4 exists and ffprobe reports expected codecs/resolution.
- [ ] Audio is mixed and loudness-normalized.
- [ ] Human review completed and corrections applied.
- [ ] `PRODUCTION_PLAN.md` and `TODO.md` reflect actual results.
- [ ] Final video and editable project resources are in the project directory.
- [ ] Unverified external integrations are clearly documented.

---

## 17. Deferred features

Do not implement unless a core agreed feature requires it:

- Dedicated camera-direction agent or advanced automated camera movement.
- Advanced subtitle generation.
- Automated visual/lip-sync/creative/animation quality assessment.
- Automated license-compliance engine.
- Character/background generation or custom asset-generation models.
- Multi-agent orchestration, databases, distributed queues, cloud rendering.
- Complex UI or automatic social-media publishing.

Keep the architecture extensible, but do not build abstractions for hypothetical
future requirements.

---

## 18. Quick reference

```bash
# Install
uv sync --all-extras
(cd remotion && npm install)

# Validate and inspect
uv run blueprint validate projects/example_project --check-files
uv run blueprint inspect projects/example_project
uv run blueprint graph projects/example_project --format mermaid
uv run blueprint resolve projects/example_project

# Voice
uv run voice-pipeline check projects/example_project --verify-tools
uv run voice-pipeline run projects/example_project

# Character scene
uv run character-scene list projects/example_project
uv run character-scene render projects/example_project --scene scene_01

# Final video
uv run video-editor build projects/example_project
uv run video-editor produce projects/example_project

# Tests
uv run pytest -m "not integration and not remotion and not blender and not e2e"
uv run pytest -m integration
uv run pytest -m remotion
```
