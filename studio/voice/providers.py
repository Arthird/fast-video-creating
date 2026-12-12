"""Thin TTS provider adapters.

Providers are external executables.  The only in-process implementation is the
explicitly labelled ``mock`` adapter used by offline tests and CI.
"""

from __future__ import annotations

import math
import struct
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from blueprint.models import TTSConfig
from studio.config import piper_voices_dir, require_tool, timeout_for
from studio.errors import ConfigurationError
from studio.paths import ensure_dir
from studio.process import run_process
from studio.text import language_matches, primary_language


@dataclass(frozen=True)
class TTSResult:
    path: Path
    provider: str
    voice: str
    warnings: list[str]


class TTSProvider(Protocol):
    name: str

    def synthesize(
        self,
        text: str,
        output: Path,
        config: TTSConfig,
        language: str,
        *,
        project_root: Path | None,
        log_path: Path | None,
    ) -> TTSResult: ...


def _check_voice_language(provider: str, voice: str, language: str) -> list[str]:
    if provider == "mock":
        return []
    expected = primary_language(language)
    lowered = voice.lower().replace("_", "-")
    actual = lowered.split("-", 1)[0]
    if not actual or not language_matches(expected, actual):
        return [
            f"{provider} voice '{voice}' does not look compatible with narration "
            f"language '{language}'. Select a language-matched voice or verify the "
            "provider's voice list."
        ]
    return []


def check_tts_configuration(
    config: TTSConfig,
    language: str,
    *,
    project_root: Path | None = None,
    verify_tools: bool = False,
) -> tuple[list[str], list[str]]:
    errors = _check_voice_language(config.provider, config.voice, language)
    warnings: list[str] = []
    if config.provider == "mock":
        warnings.append("mock TTS produces a test tone, not speech")
    if verify_tools and config.provider != "mock":
        try:
            require_tool(config.provider)
        except Exception as exc:
            errors.append(str(exc))
    if config.provider == "piper":
        try:
            resolve_piper_model(config, project_root)
        except ConfigurationError as exc:
            errors.append(exc.message)
    return errors, warnings


def resolve_piper_model(config: TTSConfig, project_root: Path | None) -> Path:
    if config.model:
        model = Path(config.model).expanduser()
        if not model.is_absolute() and project_root is not None:
            model = project_root / model
        if not model.is_file():
            raise ConfigurationError(
                f"Piper model not found: {model}",
                hint="set voice.tts.model or STUDIO_PIPER_VOICES_DIR",
            )
        return model
    voices = piper_voices_dir()
    if voices is None:
        raise ConfigurationError(
            "Piper requires a voice model",
            hint="set voice.tts.model or STUDIO_PIPER_VOICES_DIR",
        )
    candidates = [
        voices / f"{config.voice}.onnx",
        voices / config.voice / f"{config.voice}.onnx",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise ConfigurationError(
        f"Piper voice model not found for '{config.voice}' in {voices}",
        hint="download a Piper voice and set voice.tts.model to its .onnx file",
    )


class EdgeTTSProvider:
    name = "edge-tts"

    def synthesize(
        self,
        text: str,
        output: Path,
        config: TTSConfig,
        language: str,
        *,
        project_root: Path | None,
        log_path: Path | None,
    ) -> TTSResult:
        ensure_dir(output.parent)
        args = [
            require_tool("edge-tts"),
            "--voice",
            config.voice,
            "--text",
            text,
            "--write-media",
            str(output),
        ]
        if config.rate:
            args.extend(["--rate", config.rate])
        if config.pitch:
            args.extend(["--pitch", config.pitch])
        run_process(args, timeout=timeout_for("edge-tts"), log_path=log_path)
        _require_output(output, "edge-tts")
        return TTSResult(output, self.name, config.voice, [])


class PiperProvider:
    name = "piper"

    def synthesize(
        self,
        text: str,
        output: Path,
        config: TTSConfig,
        language: str,
        *,
        project_root: Path | None,
        log_path: Path | None,
    ) -> TTSResult:
        model = resolve_piper_model(config, project_root)
        ensure_dir(output.parent)
        args = [
            require_tool("piper"),
            "--model",
            str(model),
            "--output_file",
            str(output),
        ]
        run_process(
            args,
            timeout=timeout_for("piper"),
            log_path=log_path,
            input_text=text,
        )
        _require_output(output, "piper")
        return TTSResult(output, self.name, config.voice, [])


class EspeakNGProvider:
    name = "espeak-ng"

    def synthesize(
        self,
        text: str,
        output: Path,
        config: TTSConfig,
        language: str,
        *,
        project_root: Path | None,
        log_path: Path | None,
    ) -> TTSResult:
        ensure_dir(output.parent)
        args = [
            require_tool("espeak-ng"),
            "-v",
            config.voice,
            "-w",
            str(output),
            "--stdin",
        ]
        run_process(
            args,
            timeout=timeout_for("espeak-ng"),
            log_path=log_path,
            input_text=text,
        )
        _require_output(output, "espeak-ng")
        return TTSResult(
            output,
            self.name,
            config.voice,
            ["eSpeak NG is an offline fallback with lower speech quality"],
        )


class MockTTSProvider:
    name = "mock"

    def synthesize(
        self,
        text: str,
        output: Path,
        config: TTSConfig,
        language: str,
        *,
        project_root: Path | None,
        log_path: Path | None,
    ) -> TTSResult:
        ensure_dir(output.parent)
        words = max(1, len(text.split()))
        duration = max(0.8, min(12.0, 0.32 * words))
        sample_rate = 22050
        frames = int(duration * sample_rate)
        with wave.open(str(output), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(sample_rate)
            data = bytearray()
            for index in range(frames):
                t = index / sample_rate
                envelope = min(1.0, t / 0.05, (duration - t) / 0.05)
                envelope = max(0.0, envelope)
                value = int(8000 * envelope * math.sin(2 * math.pi * 220 * t))
                data.extend(struct.pack("<h", value))
            handle.writeframes(bytes(data))
        return TTSResult(
            output,
            self.name,
            config.voice,
            ["mock TTS: generated a test tone, not real speech"],
        )


def get_tts_provider(config: TTSConfig) -> TTSProvider:
    providers: dict[str, TTSProvider] = {
        "edge-tts": EdgeTTSProvider(),
        "piper": PiperProvider(),
        "espeak-ng": EspeakNGProvider(),
        "mock": MockTTSProvider(),
    }
    try:
        return providers[config.provider]
    except KeyError as exc:
        raise ConfigurationError(f"unsupported TTS provider: {config.provider}") from exc


def tts_output_suffix(provider: str) -> str:
    return ".mp3" if provider == "edge-tts" else ".wav"


def _require_output(path: Path, provider: str) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise ConfigurationError(
            f"{provider} reported success but did not create a usable file: {path}"
        )
