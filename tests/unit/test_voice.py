from __future__ import annotations

import sys
import wave
from pathlib import Path

import pytest

from blueprint.models import AlignmentConfig, Blueprint, TTSConfig
from studio.voice.alignment import (
    check_alignment_configuration,
    mock_visemes,
    mock_words,
    parse_whisperx_words,
    run_rhubarb,
    run_whisperx,
)
from studio.voice.models import AlignmentResult, VisemeCue
from studio.voice.pipeline import convert_action, find_speech_targets
from studio.voice.providers import (
    EdgeTTSProvider,
    EspeakNGProvider,
    MockTTSProvider,
    PiperProvider,
    check_tts_configuration,
)


def _script(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(f"#!{sys.executable}\n{body}\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def _write_wav(path: Path, seconds: float = 0.5) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(22050)
        handle.writeframes(b"\x00\x00" * int(22050 * seconds))


def test_tts_language_mismatch_is_rejected() -> None:
    config = TTSConfig(provider="edge-tts", voice="fr-FR-DeniseNeural")
    errors, _ = check_tts_configuration(config, "en-US")
    assert errors


def test_mock_tts_produces_wav(tmp_path: Path) -> None:
    output = tmp_path / "mock.wav"
    result = MockTTSProvider().synthesize(
        "one two three",
        output,
        TTSConfig(provider="mock", voice="mock"),
        "en-US",
        project_root=None,
        log_path=None,
    )
    assert result.path == output
    with wave.open(str(output), "rb") as handle:
        assert handle.getnframes() > 0


def test_edge_tts_adapter_uses_real_cli_flags(tmp_path: Path, monkeypatch) -> None:
    script = _script(
        tmp_path,
        "edge-tts",
        """
import sys, wave
args = sys.argv[1:]
out = args[args.index("--write-media") + 1]
with wave.open(out, "wb") as handle:
    handle.setnchannels(1); handle.setsampwidth(2); handle.setframerate(22050)
    handle.writeframes(b"\\x00\\x00" * 2205)
""",
    )
    monkeypatch.setenv("STUDIO_EDGE_TTS_BIN", str(script))
    output = tmp_path / "tts.mp3"
    result = EdgeTTSProvider().synthesize(
        "hello",
        output,
        TTSConfig(provider="edge-tts", voice="en-US-AriaNeural"),
        "en-US",
        project_root=None,
        log_path=None,
    )
    assert result.path.is_file()


def test_piper_adapter_uses_stdin_and_model(tmp_path: Path, monkeypatch) -> None:
    script = _script(
        tmp_path,
        "piper",
        """
import sys, wave
args = sys.argv[1:]
out = args[args.index("--output_file") + 1]
text = sys.stdin.read()
assert text == "hello piper"
with wave.open(out, "wb") as handle:
    handle.setnchannels(1); handle.setsampwidth(2); handle.setframerate(22050)
    handle.writeframes(b"\\x00\\x00" * 2205)
""",
    )
    model = tmp_path / "voice.onnx"
    model.write_bytes(b"model")
    monkeypatch.setenv("STUDIO_PIPER_BIN", str(script))
    output = tmp_path / "piper.wav"
    result = PiperProvider().synthesize(
        "hello piper",
        output,
        TTSConfig(provider="piper", voice="en_US-test", model=str(model)),
        "en-US",
        project_root=None,
        log_path=None,
    )
    assert result.path.is_file()


def test_espeak_adapter(tmp_path: Path, monkeypatch) -> None:
    script = _script(
        tmp_path,
        "espeak-ng",
        """
import sys, wave
args = sys.argv[1:]
out = args[args.index("-w") + 1]
sys.stdin.read()
with wave.open(out, "wb") as handle:
    handle.setnchannels(1); handle.setsampwidth(2); handle.setframerate(22050)
    handle.writeframes(b"\\x00\\x00" * 2205)
""",
    )
    monkeypatch.setenv("STUDIO_ESPEAK_BIN", str(script))
    output = tmp_path / "espeak.wav"
    result = EspeakNGProvider().synthesize(
        "hello",
        output,
        TTSConfig(provider="espeak-ng", voice="en-us"),
        "en-US",
        project_root=None,
        log_path=None,
    )
    assert result.path.is_file()


def test_parse_whisperx_words() -> None:
    data = {
        "segments": [
            {
                "words": [
                    {"word": "Hello", "start": 0.0, "end": 0.4, "score": 0.9},
                    {"word": "world", "start": 0.5, "end": 1.0},
                    {"word": "", "start": 1.1, "end": 1.2},
                ]
            }
        ]
    }
    words = parse_whisperx_words(data)
    assert [word.word for word in words] == ["Hello", "world"]


def test_mock_alignment_helpers() -> None:
    words = mock_words("one two three", 3.0)
    assert len(words) == 3
    assert words[0].start == 0
    cues = mock_visemes("one two three", 3.0)
    assert len(cues) == 3
    assert all(cue.viseme in "ABCDEFGHX" for cue in cues)


def test_alignment_result_rejects_out_of_range_cues() -> None:
    with pytest.raises(ValueError):
        AlignmentResult(
            language="en",
            audio="a.wav",
            duration=1.0,
            visemes=[VisemeCue(viseme="A", start=0.0, end=2.0)],
        )


def test_unsupported_whisperx_language_requires_align_model() -> None:
    from blueprint.models import AlignmentConfig

    config = AlignmentConfig(word_provider="whisperx", viseme_provider="none")
    errors, _ = check_alignment_configuration(config, "xx-YY")
    assert errors
    config.align_model = "custom/model"
    errors, _ = check_alignment_configuration(config, "xx-YY")
    assert not errors


def test_fake_whisperx_and_rhubarb(tmp_path: Path, monkeypatch) -> None:
    whisperx = _script(
        tmp_path,
        "whisperx",
        """
import json, sys
from pathlib import Path
args = sys.argv[1:]
audio = Path(args[0])
out_dir = Path(args[args.index("--output_dir") + 1])
data = {"segments": [{"words": [{"word": "hi", "start": 0.0, "end": 0.5}]}]}
(out_dir / (audio.stem + ".json")).write_text(json.dumps(data))
""",
    )
    rhubarb = _script(
        tmp_path,
        "rhubarb",
        """
import json, sys
args = sys.argv[1:]
out = args[args.index("-o") + 1]
data = {"metadata": {"duration": 1.0}, "mouthCues": [{"start": 0.0, "end": 0.5, "value": "A"}]}
open(out, "w").write(json.dumps(data))
""",
    )
    monkeypatch.setenv("STUDIO_WHISPERX_BIN", str(whisperx))
    monkeypatch.setenv("STUDIO_RHUBARB_BIN", str(rhubarb))
    audio = tmp_path / "audio.wav"
    _write_wav(audio)
    words = run_whisperx(
        audio,
        language="en-US",
        config=AlignmentConfig(),
        output_dir=tmp_path / "raw",
        log_path=None,
    )
    assert words[0].word == "hi"
    cues = run_rhubarb(
        audio,
        text="hi",
        language="en-US",
        output_path=tmp_path / "mouth.json",
        log_path=None,
    )
    assert cues[0].viseme == "A"


def test_applio_conversion_with_fake_executable(
    tmp_path: Path, project, blueprint_dict, monkeypatch
) -> None:
    applio = _script(
        tmp_path,
        "applio",
        """
import shutil, sys
args = sys.argv[1:]
shutil.copyfile(args[args.index("--input-path") + 1], args[args.index("--output-path") + 1])
""",
    )
    monkeypatch.setenv("STUDIO_APPLIO_BIN", str(applio))
    (project.root / "voice.pth").write_bytes(b"model")
    (project.root / "voice.index").write_bytes(b"index")
    blueprint_dict["project"]["voice"]["applio"] = {
        "enabled": True,
        "model": "voice.pth",
        "index": "voice.index",
        "verified_languages": ["en"],
    }
    blueprint = Blueprint.model_validate(blueprint_dict)
    target = find_speech_targets(blueprint, ["speech_001"])[0]
    source = project.audio_action_dir("speech_001") / "01_tts.wav"
    _write_wav(source)
    output = convert_action(project, blueprint, target)
    assert output.is_file()
    assert output.stat().st_size > 0
