from __future__ import annotations

from copy import deepcopy

from blueprint.models import Blueprint
from blueprint.validation import validate_blueprint


def _validate(data: dict, **kwargs):
    return validate_blueprint(Blueprint.model_validate(data), **kwargs)


def test_valid_blueprint_has_no_errors(blueprint: Blueprint) -> None:
    result = validate_blueprint(blueprint)
    assert result.valid
    assert result.errors == []


def test_duplicate_action_id(blueprint_dict: dict) -> None:
    duplicate = deepcopy(blueprint_dict["entities"]["main_character"]["actions"][0])
    blueprint_dict["entities"]["overlay_title"]["actions"].append(duplicate)
    result = _validate(blueprint_dict)
    assert not result.valid
    assert any(issue.code == "duplicate_action_id" for issue in result.errors)


def test_unknown_event(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][2]["start"] = "missing.start"
    result = _validate(blueprint_dict)
    assert any(issue.code == "unknown_event" for issue in result.errors)


def test_missing_asset(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][0]["data"]["audio"] = "nope"
    result = _validate(blueprint_dict)
    assert any(issue.code == "unknown_asset" for issue in result.errors)


def test_wrong_asset_kind(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][0]["data"]["audio"] = "bg_room"
    result = _validate(blueprint_dict)
    assert any(issue.code == "wrong_asset_kind" for issue in result.errors)


def test_event_cycle(blueprint_dict: dict) -> None:
    actions = blueprint_dict["entities"]["main_character"]["actions"]
    actions[0]["start"] = "speech_002.end"
    actions[1]["start"] = "speech_001.end"
    result = _validate(blueprint_dict)
    assert any(issue.code == "event_cycle" for issue in result.errors)


def test_action_cannot_start_at_project_end(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][2]["start"] = "end"
    result = _validate(blueprint_dict)
    assert any(issue.code == "impossible_start" for issue in result.errors)


def test_action_cannot_end_at_project_start(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][2]["end"] = "start"
    result = _validate(blueprint_dict)
    assert any(issue.code == "impossible_end" for issue in result.errors)


def test_empty_action_interval(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][2]["end"] = "speech_002.start"
    result = _validate(blueprint_dict)
    assert any(issue.code == "empty_action_interval" for issue in result.errors)


def test_self_event_reference(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][2]["start"] = "gesture_001.end"
    result = _validate(blueprint_dict)
    assert any(issue.code == "self_event_reference" for issue in result.errors)


def test_action_type_not_allowed_on_entity(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["overlay_title"]["actions"].append(
        {
            "id": "wrong_speech",
            "type": "speech",
            "start": "start",
            "end": "end",
            "data": {"text": "hello"},
        }
    )
    result = _validate(blueprint_dict)
    assert any(issue.code == "action_not_allowed_on_entity" for issue in result.errors)


def test_unknown_expression(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][3]["data"]["expression"] = "angry"
    result = _validate(blueprint_dict)
    assert any(issue.code == "unknown_expression" for issue in result.errors)


def test_camera_target_must_be_character(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["camera_main"]["actions"][0]["data"]["target"] = "studio"
    result = _validate(blueprint_dict)
    assert any(issue.code == "invalid_camera_target" for issue in result.errors)


def test_scene_references(blueprint_dict: dict) -> None:
    blueprint_dict["scenes"]["scene_01"]["characters"] = ["missing_character"]
    blueprint_dict["scenes"]["scene_01"]["environment"] = "main_character"
    result = _validate(blueprint_dict)
    codes = {issue.code for issue in result.errors}
    assert "unknown_entity" in codes
    assert "invalid_scene_environment" in codes


def test_speech_audio_missing_is_a_warning(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][0]["data"]["audio"] = None
    result = _validate(blueprint_dict)
    assert result.valid
    assert any(issue.code == "speech_audio_missing" for issue in result.warnings)


def test_external_asset_without_license_warns(blueprint_dict: dict) -> None:
    blueprint_dict["assets"]["bg_room"]["source"] = {"url": "https://example.com/bg.png"}
    result = _validate(blueprint_dict)
    assert result.valid
    assert any(issue.code == "missing_license" for issue in result.warnings)


def test_applio_language_must_be_verified(blueprint_dict: dict) -> None:
    blueprint_dict["project"]["voice"]["applio"] = {
        "enabled": True,
        "model": "voice.pth",
        "verified_languages": ["fr"],
    }
    result = _validate(blueprint_dict)
    assert any(issue.code == "applio_language_unverified" for issue in result.errors)


def test_check_files_reports_missing_asset(project, blueprint_dict: dict) -> None:
    (project.root / "assets/bg.png").unlink()
    result = validate_blueprint(
        Blueprint.model_validate(blueprint_dict),
        project_root=project.root,
        check_files=True,
    )
    assert any(issue.code == "missing_asset_file" for issue in result.errors)
