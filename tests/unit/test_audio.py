from __future__ import annotations

from pathlib import Path

import pytest

from studio.errors import ConfigurationError
from studio.voice import audio


def test_processing_chain_is_fixed() -> None:
    assert "highpass=f=80" in audio.AUDIO_FILTER_CHAIN
    assert "lowpass=f=12000" in audio.AUDIO_FILTER_CHAIN
    assert "loudnorm=I=-16" in audio.AUDIO_FILTER_CHAIN


def test_convert_to_wav_builds_command(monkeypatch, tmp_path) -> None:
    captured: dict = {}
    source = tmp_path / "in.mp3"
    source.write_bytes(b"x")
    destination = tmp_path / "out.wav"

    def fake(args, log_path=None, timeout=None):
        captured["args"] = list(args)
        destination.write_bytes(b"wav")

    monkeypatch.setattr(audio, "run_ffmpeg", fake)
    result = audio.convert_to_wav(source, destination)
    assert result == destination
    assert "-ar" in captured["args"]
    assert "48000" in captured["args"]
    assert "pcm_s16le" in captured["args"]


def test_process_audio_builds_filter(monkeypatch, tmp_path) -> None:
    captured: dict = {}
    source = tmp_path / "in.wav"
    source.write_bytes(b"x")
    destination = tmp_path / "out.wav"

    def fake(args, log_path=None, timeout=None):
        captured["args"] = list(args)
        destination.write_bytes(b"wav")

    monkeypatch.setattr(audio, "run_ffmpeg", fake)
    result = audio.process_audio(source, destination)
    assert result == destination
    assert "-af" in captured["args"]
    assert audio.AUDIO_FILTER_CHAIN in captured["args"]


def test_missing_output_is_an_error(monkeypatch, tmp_path) -> None:
    source = tmp_path / "in.wav"
    source.write_bytes(b"x")
    monkeypatch.setattr(audio, "run_ffmpeg", lambda args, log_path=None, timeout=None: None)
    with pytest.raises(ConfigurationError):
        audio.process_audio(source, Path(tmp_path / "out.wav"))
