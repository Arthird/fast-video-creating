---
name: ffmpeg
description: Micro-skill for probing, audio processing, conversion, and final encoding with FFmpeg/ffprobe.
---

# FFmpeg

## 1. What it does

FFmpeg/ffprobe handles:

- media probing (duration, streams, codecs, dimensions),
- TTS conversion to canonical WAV,
- the fixed speech-processing chain,
- final H.264/AAC encoding and faststart muxing,
- test fixtures and asset generation.

The studio does not implement a video encoder.

## 2. Where it is installed

System FFmpeg is expected on `PATH`, or set:

```bash
export STUDIO_FFMPEG_BIN=/usr/bin/ffmpeg
export STUDIO_FFPROBE_BIN=/usr/bin/ffprobe
```

## 3. How to check availability

```bash
ffmpeg -version
ffprobe -version
```

## 4. How the CLI invokes it

### Probe

```bash
ffprobe -v error -print_format json -show_format -show_streams media.mp4
```

The studio parses `format.duration`, stream codecs, width/height, and audio
presence.

### Convert TTS to canonical WAV

```bash
ffmpeg -hide_banner -y -i raw.mp3 -vn \
  -ar 48000 -ac 1 -c:a pcm_s16le 01_tts.wav
```

### Fixed speech processing chain

```bash
ffmpeg -hide_banner -y -i 02_converted.wav -vn \
  -af "highpass=f=80,lowpass=f=12000,loudnorm=I=-16:TP=-1.5:LRA=11" \
  -ar 48000 -ac 1 -c:a pcm_s16le 03_processed.wav
```

This chain is a constant in `studio/voice/audio.py`. Do not rewrite it per
action during ordinary production.

### Final encode

```bash
ffmpeg -hide_banner -y -i renders/montage.mp4 \
  -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 \
  -af "loudnorm=I=-16:TP=-1.5:LRA=11" \
  -movflags +faststart \
  output/final.mp4
```

If the intermediate has no audio, the studio uses `-an` instead of audio flags.

## 5. Important arguments

- `-i` — input.
- `-vn` — no video (audio-only operations).
- `-af` — audio filter graph.
- `-ar` / `-ac` — sample rate / channel count.
- `-c:a pcm_s16le` — canonical PCM WAV.
- `-c:v libx264` / `-crf` / `-preset` — final H.264 encode.
- `-pix_fmt yuv420p` — broad player compatibility.
- `-movflags +faststart` — web-friendly MP4.
- `-y` — overwrite generated artifacts (never source assets).

All invocations use argument lists; no shell interpolation of Blueprint data.

## 6. Input and output formats

Input: MP3/WAV/MP4/etc. from TTS, Applio, Blender, Remotion.

Output:

- canonical PCM WAV for voice processing,
- processed WAV for alignment,
- H.264/AAC MP4 final deliverable,
- ffprobe JSON for validation.

## 7. Compatibility restrictions

- `loudnorm` is a single-pass filter here; it is deterministic and sufficient for
  the MVP. Two-pass loudness normalization is a future improvement.
- Final codec settings come from the Blueprint output settings. Non-H.264 codecs
  may not accept `-crf`; adjust the encode path if substituting codecs.
- FFmpeg build features vary. Verify `libx264` and `aac` encoders exist.
- FFmpeg 8.x is installed in the development environment; older versions may
  differ.
- Do not overwrite original source assets. Generated outputs go to project
  directories.

## 8. Common failures

- **`ffmpeg: command not found`** — install FFmpeg or set the env override.
- **No audio stream** — the encode path switches to `-an`; check the source.
- **Filter error** — quote/validate the filter graph; the studio passes it as one
  argument.
- **Unsupported codec** — check `ffmpeg -encoders`; choose an available encoder.
- **Corrupt output** — inspect the log, verify input duration, and re-run.
- **Duration mismatch** — ffprobe the final file; scene/audio intervals may need
  correction in the Blueprint or re-render.
