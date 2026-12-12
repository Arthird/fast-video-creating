---
name: alignment
description: Micro-skill for language-aware word alignment with WhisperX and mouth-shape extraction with Rhubarb Lip Sync.
---

# Audio Alignment

## 1. What it does

Alignment produces execution artifacts for lip sync:

- **WhisperX** — word-level timestamps from audio.
- **Rhubarb Lip Sync** — mouth-shape cues (A–H, X) from audio.

The studio does not implement ASR or forced alignment. It runs the external
tools and normalizes their output to `AlignmentResult` JSON.

## 2. Where it is installed

- **WhisperX** — Python CLI; installs its own dependencies and downloads models on
  first use:

  ```bash
  uv tool install whisperx
  # or: pip install whisperx
  export STUDIO_WHISPERX_BIN=/path/to/whisperx
  ```

- **Rhubarb Lip Sync** — download the Linux binary release and put `rhubarb` on
  `PATH`, or set:

  ```bash
  export STUDIO_RHUBARB_BIN=/opt/rhubarb/rhubarb
  ```

This repository does not vendor models or binaries.

## 3. How to check availability

```bash
whisperx --help
rhubarb --version
uv run voice-pipeline check projects/<id> --verify-tools
```

## 4. How the CLI invokes it

### WhisperX

```bash
whisperx audio.wav \
  --model small \
  --language en \
  --output_format json \
  --output_dir raw_alignment \
  --device cpu \
  --compute_type int8
```

If the language has no default alignment model, add:

```bash
--align_model <huggingface-or-torchaudio-model>
```

The adapter parses `<audio-stem>.json`, using `segments[].words[]` and/or
`word_segments[]`.

### Rhubarb Lip Sync

```bash
rhubarb \
  -r pocketSphinx \
  -f json \
  -o mouth.json \
  --extendedShapes GHX \
  -d dialog.txt \
  audio.wav
```

For non-English audio, use `-r phonetic`. The adapter chooses `pocketSphinx` for
English and `phonetic` otherwise. `dialog.txt` is the speech action's text.

Rhubarb JSON:

```json
{
  "metadata": {"soundFile": "audio.wav", "duration": 1.2},
  "mouthCues": [
    {"start": 0.0, "end": 0.2, "value": "A"},
    {"start": 0.2, "end": 0.5, "value": "C"}
  ]
}
```

## 5. Important configuration

In the Blueprint:

```json
"alignment": {
  "word_provider": "whisperx",
  "viseme_provider": "rhubarb",
  "model": "small",
  "align_model": null,
  "device": "auto",
  "compute_type": "int8"
}
```

- `word_provider`: `whisperx`, `mock`, or `none`.
- `viseme_provider`: `rhubarb`, `mock`, or `none`.
- `model`: WhisperX ASR model.
- `align_model`: custom wav2vec2 model for unsupported languages.
- `device`: `auto`, `cpu`, or `cuda`.
- `compute_type`: WhisperX compute type (e.g. `int8`, `float16`).

The adapter selects `cuda` only when `nvidia-smi` is available and `device` is
`auto`; otherwise CPU.

## 6. Input and output formats

Input: final processed WAV (48 kHz mono), plus the speech text for Rhubarb's
dialog file.

Output: `animation/alignment/<action_id>.json`:

```json
{
  "schema_version": "1.0",
  "language": "en-US",
  "audio": "/abs/path/03_processed.wav",
  "duration": 3.5,
  "words": [{"word": "Hello", "start": 0.0, "end": 0.4, "score": 0.9}],
  "phonemes": [],
  "visemes": [{"viseme": "A", "start": 0.0, "end": 0.2}],
  "providers": ["whisperx", "rhubarb"]
}
```

## 7. Compatibility restrictions

- WhisperX has default alignment models for a finite set of languages
  (en, fr, de, es, it, ja, zh, nl, uk, pt, ar, cs, ru, pl, hu, fi, fa, el, tr,
  da, he, vi, ko, ur, te, hi, ca, ml, no, nn, sk, sl, hr, ro, eu, gl, ka, lv,
  tl, sv, id). Other languages need `align_model`.
- Rhubarb's PocketSphinx recognizer is English-only; use `phonetic` for other
  languages. Phonetic results are less precise.
- Rhubarb outputs mouth shapes, not words. The pipeline runs both providers when
  configured.
- WhisperX JSON does not export phone-level segments; the MVP uses word timings
  plus Rhubarb visemes. Do not pretend phonemes exist when they do not.
- Alignment must run on the final processed audio. If audio changes, re-align.

## 8. Common failures

- **Unsupported language** — provide `align_model` or switch word alignment off
  and rely on Rhubarb phonetic visemes.
- **Model download failure** — check network/disk; pre-download models.
- **CUDA unavailable** — use `--device cpu` / `device: cpu`.
- **No words in output** — inspect raw WhisperX JSON; the audio may be silent or
  the language wrong.
- **No mouth cues** — inspect Rhubarb stderr; verify WAV format and recognizer.
- **Cues beyond duration** — the normalized model rejects large overruns; check
  the audio and tool output.
- **Mismatched alignment** — ensure the audio is the same file that will be used
  in the final render.
