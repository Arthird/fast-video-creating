---
name: tts
description: Micro-skill for language-aware speech synthesis with Edge TTS, Piper, or eSpeak NG. Use when generating narration audio.
---

# TTS

## 1. What it does

Text-to-speech converts a speech action's text into a raw audio file. The studio
supports three external providers through thin adapters. It does not implement a
TTS model.

## 2. Where it is installed

- **Edge TTS** — Python CLI, online, free. Install with:

  ```bash
  uv tool install edge-tts
  # or in this project:
  uv sync --extra edge-tts
  ```

  The project's executable is `.venv/bin/edge-tts`.

- **Piper** — local/offline executable plus a voice model. Set:

  ```bash
  export STUDIO_PIPER_BIN=/opt/piper/piper
  export STUDIO_PIPER_VOICES_DIR=/opt/piper/voices
  ```

- **eSpeak NG** — local/offline fallback:

  ```bash
  sudo apt install espeak-ng
  export STUDIO_ESPEAK_BIN=/usr/bin/espeak-ng
  ```

Set `STUDIO_EDGE_TTS_BIN` when the executable is not on `PATH`.

## 3. How to check availability

```bash
edge-tts --version
piper --version
espeak-ng --version
uv run voice-pipeline check projects/<id> --verify-tools
```

## 4. How the CLI invokes it

### Edge TTS

```bash
edge-tts \
  --voice en-US-AriaNeural \
  --text "This technology has an important advantage." \
  --write-media raw.mp3
```

Optional: `--rate "+0%"`, `--pitch "+0Hz"`.

### Piper

```bash
piper --model /path/to/voice.onnx --output_file raw.wav
```

The text is supplied on stdin. The model determines the voice; the Blueprint's
`voice` string is used for language verification and model lookup.

### eSpeak NG

```bash
espeak-ng -v en-us -w raw.wav --stdin
```

The text is supplied on stdin.

## 5. Important configuration

- `project.language.narration` — must be established first.
- `project.voice.tts.provider` — `edge-tts`, `piper`, `espeak-ng`, or `mock`.
- `project.voice.tts.voice` — voice name; must match the language.
- `project.voice.tts.model` — Piper model path/name.
- `project.voice.tts.rate` / `pitch` — provider-supported adjustments.

The pipeline checks the primary language subtag. It refuses obvious mismatches.
For Edge TTS, use a language-matched voice name. For Piper, use a language-tagged
voice/model. For eSpeak, use a language voice such as `en-us`.

## 6. Input and output formats

Input: plain UTF-8 text prepared by `studio/text.py`.

Output:

- Edge TTS: MP3.
- Piper: WAV.
- eSpeak NG: WAV.

The pipeline converts all raw output to a canonical 48 kHz mono PCM WAV with
FFmpeg before Applio and the fixed processing chain.

## 7. Compatibility restrictions

- Edge TTS requires internet access and sends text to a remote service.
- Piper requires a compatible `.onnx` voice model; model availability and
  quality vary by language.
- eSpeak NG is offline but robotic; use it only as a fallback.
- Voice names and quality change over time; verify a short sample.
- Applio conversion is a separate stage and cannot fix wrong pronunciation or
  missing words.
- The `mock` provider generates a test tone, not speech; use it only for tests.

## 8. Common failures

- **Voice/language mismatch** — choose a voice whose prefix matches the narration
  language (e.g. `fr-FR-...` for French).
- **`edge-tts` not found** — set `STUDIO_EDGE_TTS_BIN` or install the extra.
- **Network/rate-limit errors** — retry, shorten the text, or switch to a local
  provider.
- **Piper model missing** — set `voice.tts.model` or
  `STUDIO_PIPER_VOICES_DIR`.
- **Empty/corrupt output** — inspect the log, confirm the provider command and
  output extension, and re-run the single action.
