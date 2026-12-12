from __future__ import annotations

from copy import deepcopy

from blueprint.models import Blueprint
from blueprint.validation import validate_blueprint


def _validate(data: dict, **kwargs):
    return validate_blueprint(Blueprint.model_validate(data), **kwargs)


def _codes(result) -> set[str]:
    return {issue.code for issue in result.issues}


def test_duplicate_expression(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["expressions"].append("curious")
    result = _validate(blueprint_dict)
    assert "duplicate_expression" in _codes(result)


def test_viseme_validation(blueprint_dict: dict) -> None:
    visemes = blueprint_dict["entities"]["main_character"]["visemes"]
    visemes[""] = "empty"
    visemes["A"] = ""
    visemes["Z"] = "custom"
    result = _validate(blueprint_dict)
    assert "empty_viseme" in _codes(result)
    assert "empty_shape_key" in _codes(result)
    assert "unknown_viseme" in _codes(result)


def test_environment_background_wrong_kind(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["studio"]["background"] = "char_model"
    result = _validate(blueprint_dict)
    assert "wrong_asset_kind" in _codes(result)


def test_camera_unknown_target(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["camera_main"]["actions"][0]["data"]["target"] = "nobody"
    result = _validate(blueprint_dict)
    assert "unknown_entity" in _codes(result)


def test_scene_duplicate_character(blueprint_dict: dict) -> None:
    blueprint_dict["scenes"]["scene_01"]["characters"].append("main_character")
    result = _validate(blueprint_dict)
    assert "duplicate_scene_character" in _codes(result)


def test_scene_unknown_camera_and_invalid_kind(blueprint_dict: dict) -> None:
    blueprint_dict["scenes"]["scene_01"]["camera"] = "missing"
    assert "unknown_entity" in _codes(_validate(blueprint_dict))
    blueprint_dict["scenes"]["scene_01"]["camera"] = "studio"
    assert "invalid_scene_camera" in _codes(_validate(blueprint_dict))


def test_scene_unknown_event_and_empty_interval(blueprint_dict: dict) -> None:
    blueprint_dict["scenes"]["scene_01"]["start"] = "missing.start"
    assert "unknown_event" in _codes(_validate(blueprint_dict))
    blueprint_dict["scenes"]["scene_01"]["start"] = "start"
    blueprint_dict["scenes"]["scene_01"]["end"] = "start"
    assert "empty_scene_interval" in _codes(_validate(blueprint_dict))


def test_overlay_wrong_asset_kinds(blueprint_dict: dict) -> None:
    overlay = blueprint_dict["entities"]["overlay_title"]["actions"][0]
    overlay["data"] = {"asset": "video_clip"}
    assert "wrong_asset_kind" in _codes(_validate(blueprint_dict))
    overlay["data"] = {"text": "hello", "font": "bg_room"}
    assert "wrong_asset_kind" in _codes(_validate(blueprint_dict))


def test_video_sfx_music_background_wrong_kinds(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["video_entity"]["actions"][0]["data"]["asset"] = "bg_room"
    blueprint_dict["entities"]["sfx_entity"]["actions"][0]["data"]["asset"] = "bg_room"
    blueprint_dict["entities"]["audio_bed"]["actions"][0]["data"]["asset"] = "bg_room"
    blueprint_dict["entities"]["studio"]["actions"][0]["data"]["asset"] = "char_model"
    result = _validate(blueprint_dict)
    assert sum(issue.code == "wrong_asset_kind" for issue in result.errors) >= 4


def test_no_scenes_warning(blueprint_dict: dict) -> None:
    blueprint_dict["scenes"] = {}
    result = _validate(blueprint_dict)
    assert result.valid
    assert "no_scenes" in _codes(result)


def test_check_files_requires_project_root(blueprint_dict: dict) -> None:
    result = _validate(blueprint_dict, check_files=True)
    assert "missing_project_root" in _codes(result)


def test_asset_symlink_outside_project_is_rejected(project, blueprint_dict, tmp_path) -> None:
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"image")
    target = project.root / "assets" / "bg.png"
    target.unlink()
    target.symlink_to(outside)
    result = _validate(
        blueprint_dict,
        project_root=project.root,
        check_files=True,
    )
    assert "asset_outside_project" in _codes(result)


def test_external_asset_without_author_warns(blueprint_dict: dict) -> None:
    blueprint_dict["assets"]["bg_room"]["source"] = {
        "url": "https://example.com/bg.png",
        "license": "CC0",
    }
    result = _validate(blueprint_dict)
    assert "missing_author" in _codes(result)


def test_missing_environment_in_scene(blueprint_dict: dict) -> None:
    blueprint_dict["scenes"]["scene_01"]["environment"] = "missing"
    result = _validate(blueprint_dict)
    assert "unknown_entity" in _codes(result)


def test_invalid_scene_character_kind(blueprint_dict: dict) -> None:
    blueprint_dict["scenes"]["scene_01"]["characters"] = ["studio"]
    result = _validate(blueprint_dict)
    assert "invalid_scene_character" in _codes(result)


def test_unknown_event_in_scene(blueprint_dict: dict) -> None:
    blueprint_dict["scenes"]["scene_01"]["end"] = "nope.end"
    result = _validate(blueprint_dict)
    assert "unknown_event" in _codes(result)


def test_duplicate_action_id_does_not_crash_graph(blueprint_dict: dict) -> None:
    duplicate = deepcopy(blueprint_dict["entities"]["main_character"]["actions"][0])
    blueprint_dict["entities"]["overlay_title"]["actions"].append(duplicate)
    result = _validate(blueprint_dict)
    assert not result.valid
