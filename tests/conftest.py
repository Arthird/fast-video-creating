from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from blueprint.models import Blueprint
from studio.project import ProjectPaths

VALID_BLUEPRINT: dict = {
    "schema_version": "1.0",
    "project": {
        "id": "example_project",
        "title": "Example Video",
        "language": {"narration": "en-US"},
        "voice": {
            "tts": {"provider": "edge-tts", "voice": "en-US-AriaNeural"},
            "applio": {"enabled": False},
            "alignment": {
                "word_provider": "whisperx",
                "viseme_provider": "rhubarb",
            },
        },
        "output": {
            "width": 1280,
            "height": 720,
            "fps": 30,
            "character_fps": 24,
        },
    },
    "assets": {
        "char_model": {"kind": "model", "path": "assets/char.glb"},
        "bg_room": {"kind": "image", "path": "assets/bg.png"},
        "speech_001_audio": {"kind": "audio", "path": "assets/speech_001.wav"},
        "speech_002_audio": {"kind": "audio", "path": "assets/speech_002.wav"},
        "anim_wave": {"kind": "animation", "path": "assets/anim_wave.glb"},
        "music_theme": {"kind": "music", "path": "assets/music_theme.wav"},
        "overlay_title": {"kind": "image", "path": "assets/overlay_title.png"},
        "font_main": {"kind": "font", "path": "assets/font_main.ttf"},
        "sfx_whoosh": {"kind": "sfx", "path": "assets/sfx_whoosh.wav"},
        "video_clip": {"kind": "video", "path": "assets/video_clip.mp4"},
    },
    "entities": {
        "main_character": {
            "kind": "character",
            "model": "char_model",
            "expressions": ["neutral", "curious", "happy"],
            "visemes": {
                "A": "mouth_A",
                "B": "mouth_B",
                "C": "mouth_C",
                "D": "mouth_D",
                "E": "mouth_E",
                "F": "mouth_F",
                "G": "mouth_G",
                "H": "mouth_H",
                "X": "mouth_X",
            },
            "actions": [
                {
                    "id": "speech_001",
                    "type": "speech",
                    "start": "start",
                    "end": "speech_002.start",
                    "data": {
                        "text": "This technology has an important advantage.",
                        "audio": "speech_001_audio",
                    },
                },
                {
                    "id": "speech_002",
                    "type": "speech",
                    "start": "speech_001.end",
                    "end": "end",
                    "data": {
                        "text": "And that is its simplicity.",
                        "audio": "speech_002_audio",
                    },
                },
                {
                    "id": "gesture_001",
                    "type": "gesture",
                    "start": "speech_002.start",
                    "end": "speech_002.end",
                    "data": {"animation": "anim_wave", "intensity": 0.7},
                },
                {
                    "id": "expression_001",
                    "type": "expression",
                    "start": "speech_001.start",
                    "end": "speech_002.end",
                    "data": {"expression": "curious"},
                },
            ],
        },
        "camera_main": {
            "kind": "camera",
            "default_framing": "medium",
            "actions": [
                {
                    "id": "camera_001",
                    "type": "camera",
                    "start": "start",
                    "end": "end",
                    "data": {"framing": "medium", "target": "main_character", "fov": 50},
                }
            ],
        },
        "studio": {
            "kind": "environment",
            "background": "bg_room",
            "actions": [
                {
                    "id": "background_001",
                    "type": "background",
                    "start": "start",
                    "end": "end",
                    "data": {"asset": "bg_room"},
                }
            ],
        },
        "audio_bed": {
            "kind": "audio",
            "role": "music",
            "actions": [
                {
                    "id": "music_001",
                    "type": "music",
                    "start": "start",
                    "end": "end",
                    "data": {
                        "asset": "music_theme",
                        "volume": 0.6,
                        "fade_in": 0.5,
                        "fade_out": 1.0,
                        "loop": True,
                    },
                }
            ],
        },
        "overlay_title": {
            "kind": "overlay",
            "actions": [
                {
                    "id": "overlay_001",
                    "type": "overlay",
                    "start": "start",
                    "end": "speech_001.end",
                    "data": {
                        "text": "An important advantage",
                        "font": "font_main",
                        "x": 0.5,
                        "y": 0.18,
                        "animation": "pop",
                    },
                },
                {
                    "id": "effect_001",
                    "type": "effect",
                    "start": "speech_002.start",
                    "end": "speech_002.end",
                    "data": {"effect": "vignette", "intensity": 0.5},
                },
            ],
        },
        "sfx_entity": {
            "kind": "audio",
            "role": "sfx",
            "actions": [
                {
                    "id": "sfx_001",
                    "type": "sound_effect",
                    "start": "speech_002.start",
                    "end": "speech_002.end",
                    "data": {"asset": "sfx_whoosh", "volume": 0.4},
                }
            ],
        },
        "video_entity": {
            "kind": "overlay",
            "actions": [
                {
                    "id": "video_001",
                    "type": "video_insert",
                    "start": "start",
                    "end": "speech_001.end",
                    "data": {"asset": "video_clip", "fit": "cover", "volume": 0.0},
                }
            ],
        },
    },
    "scenes": {
        "scene_01": {
            "name": "Main scene",
            "characters": ["main_character"],
            "environment": "studio",
            "camera": "camera_main",
            "start": "start",
            "end": "end",
        }
    },
}

ASSET_FILES = [
    "assets/char.glb",
    "assets/bg.png",
    "assets/speech_001.wav",
    "assets/speech_002.wav",
    "assets/anim_wave.glb",
    "assets/music_theme.wav",
    "assets/overlay_title.png",
    "assets/font_main.ttf",
    "assets/sfx_whoosh.wav",
    "assets/video_clip.mp4",
]


@pytest.fixture
def blueprint_dict() -> dict:
    return deepcopy(VALID_BLUEPRINT)


@pytest.fixture
def blueprint(blueprint_dict: dict) -> Blueprint:
    return Blueprint.model_validate(blueprint_dict)


@pytest.fixture
def project(tmp_path: Path, blueprint_dict: dict) -> ProjectPaths:
    root = tmp_path / "project"
    root.mkdir()
    for name in ("assets", "audio", "animation", "scenes", "renders", "output", "logs"):
        (root / name).mkdir()
    for relative in ASSET_FILES:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"placeholder")
    (root / "blueprint.json").write_text(
        json.dumps(blueprint_dict, indent=2) + "\n",
        encoding="utf-8",
    )
    return ProjectPaths(root)


@pytest.fixture
def write_blueprint(project: ProjectPaths):
    def _write(data: dict) -> Blueprint:
        (project.root / "blueprint.json").write_text(
            json.dumps(data, indent=2) + "\n",
            encoding="utf-8",
        )
        return Blueprint.model_validate(data)

    return _write
