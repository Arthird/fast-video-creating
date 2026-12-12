# Environment Report

Date: 2026-12-12

## Machine

| Item | Value |
|---|---|
| OS | Ubuntu 26.04.1 LTS (Resolute Raccoon) |
| Kernel | Linux 7.0.0-48-generic x86_64 |
| CPU | AMD Ryzen 7 4700U, 8 threads |
| RAM | 14 GiB total, ~5 GiB available during setup |
| GPU | No NVIDIA GPU / `nvidia-smi` absent; AMD integrated graphics |
| Disk | 466 GB root, ~29 GB free at setup |
| Network | PyPI, npm, Hugging Face reachable |

## Installed / verified

| Tool | Status |
|---|---|
| Python 3.12.16 | Installed (`/usr/bin/python3.12`) |
| Python 3.14.4 | System default; not used by the project |
| uv 0.13.14 | Installed |
| Node.js 24.18.0 | Installed |
| npm 11.16.0 | Installed |
| TypeScript 5.9.3 | Installed in `remotion/node_modules` |
| FFmpeg 8.0.1 | Installed |
| ffprobe 8.0.1 | Installed |
| Edge TTS 7.4.2 | Installed in `.venv` via optional extra; network synthesis verified |
| Remotion 4.0.549 | Installed; real render verified |
| Blender | **Not installed** |
| Applio | **Not installed** |
| WhisperX | **Not installed** |
| Rhubarb Lip Sync | **Not installed** |
| Piper | **Not installed** |
| eSpeak NG | **Not installed** |
| Ollama | Installed (not used by the studio) |

## Compatibility constraints

- **No GPU.** Applio and WhisperX must run on CPU, which is slow. Blender should
  use CPU Cycles if headless EEVEE cannot create a GL context.
- **Blender headless rendering** may require a working GL/EGL setup for EEVEE.
  Cycles CPU is the fallback.
- **Edge TTS is online.** It sends text to a remote service and requires network
  access. It is the highest-quality readily available option on this machine.
- **WhisperX CPU** with `compute_type=int8` is the practical setting. Large
  models will be slow.
- **Rhubarb** supports English via PocketSphinx and other languages via its
  phonetic recognizer.
- **Remotion** downloads a Chrome Headless Shell on first use. The studio limits
  concurrency to 2 by default to control memory.
- **Disk** has enough space for a small project and Remotion intermediates, but
  not a large local model zoo. External applications/models should live outside
  the repository.

## What was actually verified

- Blueprint parsing, validation, graph resolution, and timeline resolution.
- Edge TTS synthesis with `en-US-AriaNeural`.
- FFmpeg conversion, fixed audio processing, loudness normalization, and encode.
- Remotion render of a real composition.
- Full example project: real TTS + Remotion + FFmpeg, mock alignment, fake
  Blender scene render.
- Fake-executable tests for Blender, Applio, WhisperX, and Rhubarb boundaries.

## What was not verified

- Real Blender scene assembly/rendering.
- Real Applio voice conversion.
- Real WhisperX alignment.
- Real Rhubarb viseme extraction.
- Real Piper/eSpeak synthesis.

These require local installation and, for a production-quality result, licensed
assets/models. The integrations are implemented and their command boundaries are
tested with fake executables; do not claim the real applications work until they
have been run on a machine where they are installed.

## Tool overrides used by the runtime

```bash
STUDIO_FFMPEG_BIN
STUDIO_FFPROBE_BIN
STUDIO_BLENDER_BIN
STUDIO_EDGE_TTS_BIN
STUDIO_PIPER_BIN
STUDIO_PIPER_VOICES_DIR
STUDIO_ESPEAK_BIN
STUDIO_APPLIO_BIN
STUDIO_WHISPERX_BIN
STUDIO_RHUBARB_BIN
STUDIO_NPX_BIN
STUDIO_NODE_BIN
STUDIO_REMOTION_DIR
STUDIO_REMOTION_CONCURRENCY
STUDIO_TIMEOUT
STUDIO_TIMEOUT_<TOOL>
```
