"""Static Markdown templates and minimal project initialization."""

from __future__ import annotations

import json
from pathlib import Path

from blueprint.models import Blueprint
from studio.paths import atomic_write_text, ensure_dir

PROJECT_BRIEF_TEMPLATE = """# Project Brief

## Character
(Optional)

## Voice
(Optional)

## Background
(Optional)

## Script
(Optional)

## Sources
(Optional)

Include URLs to:
- Fonts
- Videos
- Music
- Images
- 3D models
- Animations
- Other resources

## Visual Style
(Optional)

## Output Settings
(Optional)

- Resolution:
- Final FPS:
- Character animation FPS:
- Container:
- Video codec:
- Audio codec:
- Other requirements:

## Content Language
- Language of narration:
- Language of on-screen text (optional):
- Language of subtitles (optional):

## Additional Notes
(Optional)
"""

PRODUCTION_PLAN_TEMPLATE = """# Production Plan

- [ ] 01. Analyze project brief
- [ ] 02. Prepare script
- [ ] 03. Structure speech actions
- [ ] 04. Prepare TTS input
- [ ] 05. Generate speech
- [ ] 06. Apply voice conversion
- [ ] 07. Perform audio alignment
- [ ] 08. Prepare character actions
- [ ] 09. Acquire required assets
- [ ] 10. Assemble character scenes
- [ ] 11. Render character scenes
- [ ] 12. Prepare montage
- [ ] 13. Render final video
- [ ] 14. Human review
- [ ] 15. Deliver project
"""

TODO_TEMPLATE = """# TODO

- [ ] 001 Analyze the project brief and confirm missing decisions
  Result:

- [ ] 002 Prepare the script and split it into speech actions
  Result:

- [ ] 003 Create or update the Blueprint
  Result:

- [ ] 004 Validate the Blueprint
  Result:

- [ ] 005 Select and verify voice tools for the narration language
  Result:

- [ ] 006 Generate speech and align it
  Result:

- [ ] 007 Prepare character performance actions
  Result:

- [ ] 008 Acquire and register assets with provenance
  Result:

- [ ] 009 Render character scenes
  Result:

- [ ] 010 Build and render the montage
  Result:

- [ ] 011 Encode and review the final video
  Result:
"""


def initial_blueprint(
    project_id: str,
    title: str,
    language: str,
    voice: str,
    *,
    tts_provider: str = "edge-tts",
) -> Blueprint:
    return Blueprint.model_validate(
        {
            "schema_version": "1.0",
            "project": {
                "id": project_id,
                "title": title,
                "language": {"narration": language},
                "voice": {
                    "tts": {
                        "provider": tts_provider,
                        "voice": voice,
                    }
                },
            },
            "assets": {},
            "entities": {},
            "scenes": {},
        }
    )


def initialize_project(
    root: Path,
    *,
    project_id: str,
    title: str,
    language: str,
    voice: str,
    tts_provider: str = "edge-tts",
    force: bool = False,
) -> Blueprint:
    root = root.expanduser().resolve()
    if root.exists() and any(root.iterdir()) and not force:
        raise FileExistsError(f"project directory is not empty: {root}")
    ensure_dir(root)
    for name in ("assets", "audio", "animation", "scenes", "renders", "output", "logs"):
        ensure_dir(root / name)

    blueprint = initial_blueprint(
        project_id,
        title,
        language,
        voice,
        tts_provider=tts_provider,
    )
    brief = PROJECT_BRIEF_TEMPLATE.replace(
        "- Language of narration:",
        f"- Language of narration: {language}",
    )
    atomic_write_text(root / "blueprint.json", blueprint.model_dump_json(indent=2) + "\n")
    atomic_write_text(root / "PROJECT_BRIEF.md", brief)
    atomic_write_text(root / "PRODUCTION_PLAN.md", PRODUCTION_PLAN_TEMPLATE)
    atomic_write_text(root / "TODO.md", TODO_TEMPLATE)
    return blueprint


def write_blueprint(root: Path, blueprint: Blueprint) -> Path:
    path = root / "blueprint.json"
    atomic_write_text(path, blueprint.model_dump_json(indent=2) + "\n")
    return path


def load_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))
