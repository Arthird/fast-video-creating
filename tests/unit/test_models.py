from __future__ import annotations

import json

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from blueprint.models import Asset, Blueprint, OverlayData, SpeechData, primary_language
from blueprint.schema import check_schema, generate_schema, schema_text
from tests.conftest import VALID_BLUEPRINT


def test_valid_blueprint_parses(blueprint: Blueprint) -> None:
    assert blueprint.project.id == "example_project"
    assert blueprint.project.language.narration == "en-US"
    assert blueprint.entities["main_character"].kind == "character"


def test_unknown_fields_are_rejected(blueprint_dict: dict) -> None:
    speech = blueprint_dict["entities"]["main_character"]["actions"][0]
    speech["data"]["word_markers"] = [{"word": "This", "at": 0.2}]
    with pytest.raises(ValidationError):
        Blueprint.model_validate(blueprint_dict)


def test_unknown_action_type_is_rejected(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][0]["type"] = "dance"
    with pytest.raises(ValidationError):
        Blueprint.model_validate(blueprint_dict)


def test_negative_intensity_is_rejected(blueprint_dict: dict) -> None:
    gesture = blueprint_dict["entities"]["main_character"]["actions"][2]
    gesture["data"]["intensity"] = -1
    with pytest.raises(ValidationError):
        Blueprint.model_validate(blueprint_dict)


def test_asset_path_must_be_relative_and_safe() -> None:
    with pytest.raises(ValidationError):
        Asset(kind="image", path="/etc/passwd")
    with pytest.raises(ValidationError):
        Asset(kind="image", path="../outside.png")
    with pytest.raises(ValidationError):
        Asset(kind="image", path="assets\\image.png")


def test_overlay_requires_exactly_one_content() -> None:
    with pytest.raises(ValidationError):
        OverlayData()
    with pytest.raises(ValidationError):
        OverlayData(asset="overlay_title", text="both")


def test_speech_data_rejects_arbitrary_markers() -> None:
    with pytest.raises(ValidationError):
        SpeechData(text="hello", markers=[1, 2, 3])  # type: ignore[call-arg]


def test_schema_is_generated_from_models() -> None:
    schema = generate_schema()
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["title"] == "AI Video Studio Blueprint"
    assert schema["additionalProperties"] is False
    assert "project" in schema["properties"]
    assert "entities" in schema["properties"]
    assert check_schema()
    assert json.loads(schema_text()) == schema


def test_generated_schema_accepts_valid_blueprint() -> None:
    Draft202012Validator(generate_schema()).validate(VALID_BLUEPRINT)


def test_generated_schema_rejects_unknown_fields(blueprint_dict: dict) -> None:
    blueprint_dict["project"]["unexpected"] = True
    errors = list(Draft202012Validator(generate_schema()).iter_errors(blueprint_dict))
    assert errors


def test_primary_language() -> None:
    assert primary_language("en-US") == "en"
    assert primary_language("pt_BR") == "pt"
    assert primary_language("ja") == "ja"
