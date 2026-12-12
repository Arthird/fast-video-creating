---
name: applio
description: Micro-skill for Applio RVC voice conversion. Use when converting TTS speech into a licensed target voice.
---

# Applio

## 1. What it does

Applio applies an RVC voice-conversion model to source speech. In this studio it
takes the TTS WAV and produces a converted WAV. The studio does not implement
voice conversion or train models.

## 2. Where it is installed

Applio is a separate application with its own Python environment. This
repository does not vendor it.

Current Applio exposes a CLI as `applio` (App launcher) or `python core.py`
(standalone). Because the exact entry point varies, expose a wrapper on `PATH`:

```bash
#!/usr/bin/env bash
exec /path/to/applio/.venv/bin/python /path/to/applio/core.py "$@"
```

Then:

```bash
export STUDIO_APPLIO_BIN=/path/to/applio-wrapper
```

Or set it directly to the `applio` launcher if that is what your installation
provides.

## 3. How to check availability

```bash
applio --help
# or
python core.py --help
# or
"$STUDIO_APPLIO_BIN" --help
```

The voice pipeline also checks it when Applio is enabled.

## 4. How the CLI invokes it

The adapter runs the current CLI shape:

```bash
applio infer \
  --input-path input.wav \
  --output-path converted.wav \
  --pth-path logs/MyVoice/MyVoice.pth \
  --index-path logs/MyVoice/MyVoice.index \
  --pitch 0 \
  --f0-method rmvpe \
  --index-rate 0.5 \
  --embedder-model contentvec
```

For standalone Applio, replace `applio` with `python core.py` through the
wrapper. Older releases may use `run.py`; use a wrapper that maps to the
installed CLI, or update the adapter after checking the actual `--help`.

## 5. Important arguments

- `--input-path` / `--output-path` — source and destination audio.
- `--pth-path` — inference model (`.pth`).
- `--index-path` — retrieval index; standalone CLI may require an empty string
  when no index is used.
- `--pitch` — semitone shift.
- `--f0-method` — pitch predictor accepted by the installation (e.g. `rmvpe`).
- `--index-rate` — retrieval blend 0..1.
- `--embedder-model` — must match the model's training embedder.
- `--split-audio` — flag for long audio (not used by default).

Do not invent flags. Check `applio infer --help` for the installed release.

## 6. Input and output formats

Input: canonical WAV from TTS (48 kHz mono in this pipeline).

Output: WAV at the path requested by the adapter. The pipeline then applies the
fixed FFmpeg processing chain and aligns the final audio.

## 7. Compatibility restrictions

- The RVC model must be compatible with the TTS voice and the narration language.
  Applio cannot prove this automatically. If `applio.enabled` is true,
  `project.voice.applio.verified_languages` must include the narration language
  after human verification; the Blueprint validator enforces this.
- The model, index, and embedder must match.
- GPU is strongly recommended for realistic production speed; CPU works but is
  slow.
- Do not use voice models or source recordings without permission.
- Conversion changes timbre, not pronunciation or timing. Fix text/TTS first.

## 8. Common failures

- **Model/index not found** — check the paths; relative paths resolve against the
  project root.
- **Embedder mismatch** — set `embedder_model` to the model's training embedder.
- **CUDA/out-of-memory** — use CPU or a smaller batch/settings supported by the
  installation.
- **Unsupported CLI flags** — inspect `applio infer --help`; update the wrapper or
  adapter, not the Blueprint with arbitrary fields.
- **Language mismatch** — disable Applio or choose a model verified for the
  narration language.
- **Corrupt output** — inspect the Applio log and confirm the output file is
  non-empty before alignment.

If Applio is not installed, the adapter boundary is tested with a fake
executable; a real conversion has not been verified on this machine.
