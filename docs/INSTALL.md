# Installation

## 1. Core system

Requirements: Python 3.12, uv, Node.js 24 LTS, npm, FFmpeg, ffprobe.

```bash
git clone <repo>
cd ai-video-studio
uv sync --all-extras
(cd remotion && npm install)
```

`uv sync` creates `.venv` and installs the four CLI entry points. `--all-extras`
installs the optional Edge TTS Python CLI. If you do not want it, use
`uv sync` and install a TTS tool separately.

Verify:

```bash
uv run blueprint --help
uv run voice-pipeline --help
uv run character-scene --help
uv run video-editor --help
uv run pytest -m "not integration and not remotion and not blender and not e2e"
```

## 2. FFmpeg

Ubuntu:

```bash
sudo apt install ffmpeg
```

Check:

```bash
ffmpeg -version
ffprobe -version
```

The studio requires an FFmpeg build with `libx264` and `aac`.

## 3. Node.js and Remotion

Node.js 24 LTS is the target. The Remotion project is already configured:

```bash
cd remotion
npm install
npx tsc --noEmit
npx remotion --version
```

Remotion downloads a Chrome Headless Shell on first render. This needs network
access and disk space. The studio limits concurrency to 2 by default; override
with `STUDIO_REMOTION_CONCURRENCY`.

Remotion has its own license terms. Verify that your usage qualifies for the free
license or obtain a company license.

## 4. TTS

### Edge TTS (online, recommended for quality)

```bash
uv sync --extra edge-tts
# executable: .venv/bin/edge-tts
export STUDIO_EDGE_TTS_BIN="$PWD/.venv/bin/edge-tts"
```

Or install globally:

```bash
uv tool install edge-tts
```

Test:

```bash
edge-tts --voice en-US-AriaNeural --text "Hello." --write-media /tmp/hello.mp3
```

### Piper (local)

Install Piper and a voice model, then:

```bash
export STUDIO_PIPER_BIN=/opt/piper/piper
export STUDIO_PIPER_VOICES_DIR=/opt/piper/voices
```

Set `project.voice.tts.provider` to `piper` and `voice` to a language-tagged
voice/model name. If the model is not in the voices directory, set
`project.voice.tts.model`.

### eSpeak NG (offline fallback)

```bash
sudo apt install espeak-ng
export STUDIO_ESPEAK_BIN=/usr/bin/espeak-ng
```

## 5. Blender

Install Blender 5.x. Put it on `PATH` or:

```bash
export STUDIO_BLENDER_BIN=/opt/blender/blender
```

Check:

```bash
blender --version
```

The repository does not vendor Blender. If it is unavailable, the Character
Scene CLI reports a missing-tool error and the integration boundary can be tested
with a fake executable.

## 6. Applio

Install Applio separately with its own Python environment. Expose a wrapper on
`PATH` that forwards to the installed CLI, or set:

```bash
export STUDIO_APPLIO_BIN=/path/to/applio-wrapper
```

The adapter uses the current CLI shape:

```bash
applio infer --input-path ... --output-path ... --pth-path ... --index-path ...
```

Standalone Applio may use `python core.py infer ...`. A wrapper is the most
portable option. Verify with:

```bash
"$STUDIO_APPLIO_BIN" infer --help
```

Applio is optional. If enabled, set `project.voice.applio.model`, optional
`index`, and `verified_languages` after confirming the model suits the narration
language.

## 7. WhisperX

```bash
uv tool install whisperx
# or: pip install whisperx
export STUDIO_WHISPERX_BIN=/path/to/whisperx
```

WhisperX downloads models on first use. On CPU use:

```json
"alignment": {
  "word_provider": "whisperx",
  "viseme_provider": "rhubarb",
  "model": "small",
  "device": "cpu",
  "compute_type": "int8"
}
```

If the language has no default align model, set `align_model` or disable word
alignment.

## 8. Rhubarb Lip Sync

Download the Linux binary release from the Rhubarb project, unpack it, and put
`rhubarb` on `PATH`, or:

```bash
export STUDIO_RHUBARB_BIN=/opt/rhubarb/rhubarb
```

Check:

```bash
rhubarb --version
```

Rhubarb uses PocketSphinx for English and its phonetic recognizer for other
languages. It exports mouth cues A–H/X.

## 9. Build the example

```bash
uv run python scripts/build_example_project.py
ffprobe projects/example_project/output/example_project.mp4
```

The sample uses real Edge TTS, real Remotion, and real FFmpeg. It uses mock
alignment and a labelled placeholder scene because no Blender/character asset is
bundled.

## 10. Environment overrides

See `docs/ENVIRONMENT.md` for the full list. The most common:

```bash
export STUDIO_BLENDER_BIN=/opt/blender/blender
export STUDIO_APPLIO_BIN=/opt/applio/applio
export STUDIO_WHISPERX_BIN=/opt/venv/bin/whisperx
export STUDIO_RHUBARB_BIN=/opt/rhubarb/rhubarb
export STUDIO_EDGE_TTS_BIN="$PWD/.venv/bin/edge-tts"
```
