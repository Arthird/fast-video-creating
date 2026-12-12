"""Fixed audio-processing pipeline and FFmpeg conversions.

The processing chain is intentionally a constant.  Ordinary production should
not rewrite it action by action; changing it is a project-level decision.
"""

from __future__ import annotations

from pathlib import Path

from studio.errors import ConfigurationError
from studio.media import run_ffmpeg
from studio.paths import ensure_dir

# EBU R128 loudness target, gentle band limiting, mono 48 kHz delivery.
AUDIO_FILTER_CHAIN = "highpass=f=80,lowpass=f=12000,loudnorm=I=-16:TP=-1.5:LRA=11"
AUDIO_SAMPLE_RATE = 48000
AUDIO_CHANNELS = 1


def convert_to_wav(
    source: Path,
    destination: Path,
    *,
    log_path: Path | None = None,
) -> Path:
    ensure_dir(destination.parent)
    run_ffmpeg(
        [
            "-i",
            str(source),
            "-vn",
            "-ar",
            str(AUDIO_SAMPLE_RATE),
            "-ac",
            str(AUDIO_CHANNELS),
            "-c:a",
            "pcm_s16le",
            str(destination),
        ],
        log_path=log_path,
    )
    _require_audio(destination, "FFmpeg WAV conversion")
    return destination


def process_audio(
    source: Path,
    destination: Path,
    *,
    log_path: Path | None = None,
) -> Path:
    ensure_dir(destination.parent)
    run_ffmpeg(
        [
            "-i",
            str(source),
            "-vn",
            "-af",
            AUDIO_FILTER_CHAIN,
            "-ar",
            str(AUDIO_SAMPLE_RATE),
            "-ac",
            str(AUDIO_CHANNELS),
            "-c:a",
            "pcm_s16le",
            str(destination),
        ],
        log_path=log_path,
    )
    _require_audio(destination, "FFmpeg audio processing")
    return destination


def _require_audio(path: Path, operation: str) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise ConfigurationError(f"{operation} did not produce audio: {path}")
