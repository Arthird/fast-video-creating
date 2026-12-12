from __future__ import annotations

import json

import pytest

from blueprint.models import Blueprint, TTSConfig
from studio.errors import ConfigurationError, VoicePipelineError
from studio.voice import pipeline as pipeline_module
from studio.voice.models import AlignmentResult, VoiceManifest
from studio.voice.pipeline import (
    check_voice_configuration,
    convert_action,
    find_speech_targets,
    process_action,
    run_voice_action,
    run_voice_pipeline,
    synthesize_action,
)
from studio.voice.providers import check_tts_configuration, tts_output_suffix


def test_find_speech_targets_missing_action(blueprint) -> None:
    with pytest.raises(VoicePipelineError):
        find_speech_targets(blueprint, ["missing"])


def test_check_voice_configuration_applio_missing_model(project, blueprint_dict) -> None:
    blueprint_dict["project"]["voice"]["applio"] = {
        "enabled": True,
        "model": "missing.pth",
        "verified_languages": ["en"],
    }
    blueprint = Blueprint.model_validate(blueprint_dict)
    errors, _ = check_voice_configuration(blueprint, project_root=project.root)
    assert errors


def test_check_voice_configuration_unsupported_language(blueprint_dict) -> None:
    blueprint_dict["project"]["language"]["narration"] = "xx-YY"
    blueprint_dict["project"]["voice"]["tts"]["voice"] = "xx-YY-Test"
    blueprint = Blueprint.model_validate(blueprint_dict)
    errors, _ = check_voice_configuration(blueprint)
    assert any("WhisperX" in error for error in errors)


def test_piper_requires_model() -> None:
    errors, _ = check_tts_configuration(
        TTSConfig(provider="piper", voice="en_US-test"),
        "en-US",
    )
    assert errors


def test_mock_tts_warns() -> None:
    errors, warnings = check_tts_configuration(
        TTSConfig(provider="mock", voice="mock"),
        "en-US",
    )
    assert not errors
    assert warnings


def test_tts_output_suffix() -> None:
    assert tts_output_suffix("edge-tts") == ".mp3"
    assert tts_output_suffix("piper") == ".wav"


def test_convert_action_without_applio_copies(project, blueprint) -> None:
    target = find_speech_targets(blueprint, ["speech_001"])[0]
    source = project.audio_action_dir("speech_001") / "01_tts.wav"
    source.write_bytes(b"audio")
    output = convert_action(project, blueprint, target)
    assert output.read_bytes() == b"audio"


def test_convert_action_missing_source(project, blueprint) -> None:
    target = find_speech_targets(blueprint, ["speech_001"])[0]
    with pytest.raises(VoicePipelineError):
        convert_action(project, blueprint, target)


def test_process_action_missing_source(project, blueprint) -> None:
    target = find_speech_targets(blueprint, ["speech_001"])[0]
    with pytest.raises(VoicePipelineError):
        process_action(project, target)


def test_synthesize_action_empty_text(project, blueprint_dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][0]["data"]["text"] = " "
    blueprint = Blueprint.model_validate(blueprint_dict)
    target = find_speech_targets(blueprint, ["speech_001"])[0]
    with pytest.raises(VoicePipelineError):
        synthesize_action(project, blueprint, target)


def test_run_voice_action_manifest(project, blueprint, monkeypatch) -> None:
    target = find_speech_targets(blueprint, ["speech_001"])[0]
    directory = project.audio_action_dir("speech_001")
    raw = directory / "01_tts_raw.wav"
    tts = directory / "01_tts.wav"
    converted = directory / "02_converted.wav"
    processed = directory / "03_processed.wav"
    for path in (raw, tts, converted, processed):
        path.write_bytes(b"audio")
    alignment_path = project.alignment_path("speech_001")
    alignment_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "language": "en-US",
                "audio": str(processed),
                "duration": 1.0,
                "words": [],
                "visemes": [],
            }
        )
    )
    monkeypatch.setattr(pipeline_module, "check_voice_configuration", lambda *a, **k: ([], []))
    monkeypatch.setattr(
        pipeline_module,
        "synthesize_action",
        lambda *a, **k: __import__("studio.voice.providers", fromlist=["TTSResult"]).TTSResult(
            raw, "mock", "mock", []
        ),
    )
    monkeypatch.setattr(pipeline_module, "convert_action", lambda *a, **k: converted)
    monkeypatch.setattr(pipeline_module, "process_action", lambda *a, **k: processed)
    monkeypatch.setattr(
        pipeline_module,
        "align_action",
        lambda *a, **k: AlignmentResult(
            language="en-US",
            audio=str(processed),
            duration=1.0,
        ),
    )
    monkeypatch.setattr(pipeline_module, "media_duration", lambda path: 1.0)
    manifest = run_voice_action(project, blueprint, target)
    assert manifest.action_id == "speech_001"
    assert (directory / "manifest.json").is_file()
    assert manifest.duration == 1.0


def test_run_voice_pipeline_dispatches(project, blueprint, monkeypatch) -> None:
    monkeypatch.setattr(pipeline_module, "check_voice_configuration", lambda *a, **k: ([], []))
    manifest = VoiceManifest(
        action_id="speech_001",
        text="x",
        language="en-US",
        tts_provider="mock",
        tts_voice="mock",
        applio_enabled=False,
        alignment_word_provider="mock",
        alignment_viseme_provider="mock",
        raw_tts="a",
        tts_wav="b",
        converted_wav="c",
        processed_wav="d",
        alignment="e",
        duration=1.0,
    )
    monkeypatch.setattr(pipeline_module, "run_voice_action", lambda *a, **k: manifest)
    manifests = run_voice_pipeline(project, blueprint, ["speech_001"])
    assert manifests == [manifest]


def test_align_action_uses_final_audio(project, blueprint, monkeypatch) -> None:
    target = find_speech_targets(blueprint, ["speech_001"])[0]
    captured: dict = {}

    def fake_align(audio, **kwargs):
        captured["audio"] = audio
        captured["output"] = kwargs["output_path"]
        return AlignmentResult(language="en-US", audio=str(audio), duration=1.0)

    monkeypatch.setattr(pipeline_module, "align_audio", fake_align)
    result = pipeline_module.align_action(project, blueprint, target)
    assert result.language == "en-US"
    assert captured["audio"].name == "03_processed.wav"
    assert captured["output"] == project.alignment_path("speech_001")


def test_external_path_missing(project) -> None:
    with pytest.raises(ConfigurationError):
        pipeline_module._external_path(project.root, "missing.pth")
