from __future__ import annotations

import json
from copy import deepcopy

import pytest

from blueprint.models import Blueprint
from studio.blender import spec as spec_module
from studio.blender.spec import build_scene_spec, choose_scene, speech_durations
from studio.errors import ConfigurationError, VoicePipelineError


def _write_alignments(project) -> None:
    for action_id in ("speech_001", "speech_002"):
        project.alignment_path(action_id).write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "language": "en-US",
                    "audio": "a.wav",
                    "duration": 2.0,
                    "words": [],
                    "visemes": [],
                }
            )
        )


def test_build_scene_spec(project, blueprint, monkeypatch) -> None:
    _write_alignments(project)
    monkeypatch.setattr(spec_module, "media_duration", lambda path: 2.0)
    built = build_scene_spec(project, blueprint, scene_id="scene_01")
    assert built.scene_id == "scene_01"
    assert built.fps == 24
    assert built.frame_end == 96
    assert built.background is not None
    assert built.characters[0].id == "main_character"
    assert built.characters[0].actions
    assert built.camera.target == "main_character"


def test_implicit_main_scene(project, blueprint_dict, monkeypatch) -> None:
    _write_alignments(project)
    blueprint_dict["scenes"] = {}
    blueprint = Blueprint.model_validate(blueprint_dict)
    monkeypatch.setattr(spec_module, "media_duration", lambda path: 2.0)
    built = build_scene_spec(project, blueprint)
    assert built.scene_id == "main"


def test_unknown_scene(project, blueprint) -> None:
    with pytest.raises(ConfigurationError):
        build_scene_spec(project, blueprint, scene_id="missing")


def test_multiple_scenes_require_choice(project, blueprint_dict, monkeypatch) -> None:
    _write_alignments(project)
    blueprint_dict["scenes"]["scene_02"] = deepcopy(blueprint_dict["scenes"]["scene_01"])
    blueprint = Blueprint.model_validate(blueprint_dict)
    monkeypatch.setattr(spec_module, "media_duration", lambda path: 2.0)
    with pytest.raises(ConfigurationError):
        build_scene_spec(project, blueprint)


def test_missing_speech_audio(project, blueprint_dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][0]["data"]["audio"] = None
    blueprint = Blueprint.model_validate(blueprint_dict)
    with pytest.raises(VoicePipelineError):
        speech_durations(project, blueprint)


def test_missing_alignment(project, blueprint, monkeypatch) -> None:
    monkeypatch.setattr(spec_module, "media_duration", lambda path: 2.0)
    with pytest.raises(VoicePipelineError):
        build_scene_spec(project, blueprint, scene_id="scene_01")


def test_choose_scene(blueprint) -> None:
    scene_id, scene = choose_scene(blueprint, None)
    assert scene_id == "scene_01"
    assert scene.name == "Main scene"
