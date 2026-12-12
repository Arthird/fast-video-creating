"""Generate and check the checked-in JSON Schema for the Blueprint."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from blueprint.models import Blueprint

SCHEMA_PATH = Path(__file__).with_name("schema.json")
SCHEMA_DRAFT = "https://json-schema.org/draft/2020-12/schema"
SCHEMA_ID = "https://ai-video-studio.local/schema/blueprint-1.0.json"


def generate_schema() -> dict[str, Any]:
    schema = Blueprint.model_json_schema(mode="validation")
    schema["$schema"] = SCHEMA_DRAFT
    schema["$id"] = SCHEMA_ID
    schema["title"] = "AI Video Studio Blueprint"
    schema["description"] = (
        "Event-driven production Blueprint. Generated from blueprint/models.py; "
        "do not edit by hand."
    )
    return schema


def schema_text() -> str:
    return json.dumps(generate_schema(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def write_schema(path: Path = SCHEMA_PATH) -> Path:
    path.write_text(schema_text(), encoding="utf-8")
    return path


def check_schema(path: Path = SCHEMA_PATH) -> bool:
    if not path.is_file():
        return False
    return path.read_text(encoding="utf-8") == schema_text()
