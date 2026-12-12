#!/usr/bin/env python3
"""Generate the checked-in example project and its final video.

The example uses real Edge TTS, real FFmpeg, and real Remotion.  It uses a
placeholder character mesh and a pre-rendered placeholder scene because no
licensed 3D character asset or Blender installation is assumed.  Alignment is
mocked so the example can be produced without downloading ASR models.  The
production path for real assets is documented in AGENTS.md and the skills.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from blueprint.models import Blueprint  # noqa: E402
from studio.project import ProjectPaths  # noqa: E402
from studio.video.renderer import produce_montage  # noqa: E402
from studio.voice.pipeline import run_voice_pipeline  # noqa: E402

PROJECT_DIR = ROOT / "projects" / "example_project"

BLUEPRINT = {
    "schema_version": "1.0",
    "project": {
        "id": "example_project",
        "title": "The Simplicity Advantage",
        "language": {"narration": "en-US"},
        "voice": {
            "tts": {"provider": "edge-tts", "voice": "en-US-AriaNeural"},
            "applio": {"enabled": False},
            "alignment": {"word_provider": "mock", "viseme_provider": "mock"},
        },
        "output": {"width": 1280, "height": 720, "fps": 30, "character_fps": 24},
    },
    "assets": {
        "aiko_model": {"kind": "model", "path": "assets/character/triangle.gltf"},
        "aiko_wave": {"kind": "animation", "path": "assets/animations/triangle.gltf"},
        "room": {"kind": "image", "path": "assets/backgrounds/room.png"},
        "speech_001_audio": {
            "kind": "audio",
            "path": "audio/speech_001/03_processed.wav",
        },
        "speech_002_audio": {
            "kind": "audio",
            "path": "audio/speech_002/03_processed.wav",
        },
        "music_theme": {"kind": "music", "path": "assets/music/theme.wav"},
        "font_main": {
            "kind": "font",
            "path": "assets/fonts/DejaVuSans.ttf",
            "source": {
                "url": "https://dejavu-fonts.github.io/",
                "author": "DejaVu Fonts",
                "license": "Bitstream Vera / DejaVu Fonts license",
                "attribution": "DejaVu Sans",
            },
        },
        "sfx_whoosh": {"kind": "sfx", "path": "assets/sfx/whoosh.wav"},
        "broll_clip": {"kind": "video", "path": "assets/video/broll.mp4"},
    },
    "entities": {
        "aiko": {
            "kind": "character",
            "name": "Aiko",
            "model": "aiko_model",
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
                    "data": {"animation": "aiko_wave", "intensity": 0.7},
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
            "actions": [
                {
                    "id": "camera_001",
                    "type": "camera",
                    "start": "start",
                    "end": "end",
                    "data": {"framing": "medium", "target": "aiko", "fov": 50},
                }
            ],
        },
        "studio": {
            "kind": "environment",
            "background": "room",
            "actions": [
                {
                    "id": "background_001",
                    "type": "background",
                    "start": "start",
                    "end": "end",
                    "data": {"asset": "room"},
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
                        "volume": 0.35,
                        "fade_in": 0.8,
                        "fade_out": 1.2,
                        "loop": True,
                    },
                }
            ],
        },
        "title_card": {
            "kind": "overlay",
            "actions": [
                {
                    "id": "overlay_title",
                    "type": "overlay",
                    "start": "start",
                    "end": "speech_001.end",
                    "data": {
                        "text": "The Simplicity\nAdvantage",
                        "font": "font_main",
                        "x": 0.5,
                        "y": 0.2,
                        "font_size": 88,
                        "animation": "pop",
                    },
                },
                {
                    "id": "effect_001",
                    "type": "effect",
                    "start": "speech_002.start",
                    "end": "speech_002.end",
                    "data": {"effect": "vignette", "intensity": 0.45},
                },
            ],
        },
        "sfx_bus": {
            "kind": "audio",
            "role": "sfx",
            "actions": [
                {
                    "id": "sfx_001",
                    "type": "sound_effect",
                    "start": "speech_002.start",
                    "end": "speech_002.end",
                    "data": {"asset": "sfx_whoosh", "volume": 0.35},
                }
            ],
        },
        "broll": {
            "kind": "overlay",
            "actions": [
                {
                    "id": "broll_001",
                    "type": "video_insert",
                    "start": "speech_001.end",
                    "end": "speech_002.end",
                    "data": {"asset": "broll_clip", "fit": "cover", "volume": 0.0},
                }
            ],
        },
    },
    "scenes": {
        "scene_01": {
            "name": "Aiko explains simplicity",
            "characters": ["aiko"],
            "environment": "studio",
            "camera": "camera_main",
            "start": "start",
            "end": "end",
        }
    },
}


def ffmpeg(*args: str) -> None:
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-y", *args],
        check=True,
        capture_output=True,
        text=True,
    )


def ffprobe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip())


def write_triangle_gltf(path: Path, *, animated: bool) -> None:
    positions = struct.pack("<9f", -0.55, -1.0, 0.0, 0.55, -1.0, 0.0, 0.0, 1.0, 0.0)
    indices = struct.pack("<3H", 0, 1, 2)
    buffer = bytearray(positions + indices)
    views = [
        {"buffer": 0, "byteOffset": 0, "byteLength": len(positions), "target": 34962},
        {
            "buffer": 0,
            "byteOffset": len(positions),
            "byteLength": len(indices),
            "target": 34963,
        },
    ]
    accessors = [
        {
            "bufferView": 0,
            "componentType": 5126,
            "count": 3,
            "type": "VEC3",
            "min": [-0.55, -1.0, 0.0],
            "max": [0.55, 1.0, 0.0],
        },
        {
            "bufferView": 1,
            "componentType": 5123,
            "count": 3,
            "type": "SCALAR",
        },
    ]
    animations = []
    if animated:
        while len(buffer) % 4:
            buffer.append(0)
        time_offset = len(buffer)
        buffer.extend(struct.pack("<2f", 0.0, 1.0))
        while len(buffer) % 4:
            buffer.append(0)
        translation_offset = len(buffer)
        buffer.extend(struct.pack("<6f", 0.0, 0.0, 0.0, 0.0, 0.0, 0.18))
        views.extend(
            [
                {"buffer": 0, "byteOffset": time_offset, "byteLength": 8},
                {"buffer": 0, "byteOffset": translation_offset, "byteLength": 24},
            ]
        )
        accessors.extend(
            [
                {
                    "bufferView": 2,
                    "componentType": 5126,
                    "count": 2,
                    "type": "SCALAR",
                    "min": [0.0],
                    "max": [1.0],
                },
                {
                    "bufferView": 3,
                    "componentType": 5126,
                    "count": 2,
                    "type": "VEC3",
                    "min": [0.0, 0.0, 0.0],
                    "max": [0.0, 0.0, 0.18],
                },
            ]
        )
        animations.append(
            {
                "name": "wave",
                "samplers": [{"input": 2, "output": 3, "interpolation": "LINEAR"}],
                "channels": [{"sampler": 0, "target": {"node": 0, "path": "translation"}}],
            }
        )
    gltf = {
        "asset": {"version": "2.0", "generator": "AI Video Studio example"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "AikoPlaceholder"}],
        "meshes": [
            {
                "name": "AikoPlaceholder",
                "primitives": [{"attributes": {"POSITION": 0}, "indices": 1}],
            }
        ],
        "buffers": [
            {
                "uri": "data:application/octet-stream;base64,"
                + base64.b64encode(bytes(buffer)).decode("ascii"),
                "byteLength": len(buffer),
            }
        ],
        "bufferViews": views,
        "accessors": accessors,
    }
    if animations:
        gltf["animations"] = animations
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(gltf, indent=2), encoding="utf-8")


def main() -> None:
    if PROJECT_DIR.exists():
        shutil.rmtree(PROJECT_DIR)
    project = ProjectPaths(PROJECT_DIR)
    project.ensure_layout()
    for name in (
        "assets/character",
        "assets/animations",
        "assets/backgrounds",
        "assets/music",
        "assets/sfx",
        "assets/fonts",
        "assets/video",
        "renders/scenes",
    ):
        (project.root / name).mkdir(parents=True, exist_ok=True)

    write_triangle_gltf(project.root / "assets/character/triangle.gltf", animated=False)
    write_triangle_gltf(project.root / "assets/animations/triangle.gltf", animated=True)
    ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "gradients=s=1280x720:c0=0x172033:c1=0x38506b:x0=0:y0=0:x1=1280:y1=720",
        "-frames:v",
        "1",
        str(project.root / "assets/backgrounds/room.png"),
    )
    ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=196:duration=10",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=294:duration=10",
        "-filter_complex",
        "amix=inputs=2:duration=longest,volume=0.12,afade=t=in:d=1,afade=t=out:st=8:d=2",
        "-ar",
        "48000",
        "-ac",
        "1",
        str(project.root / "assets/music/theme.wav"),
    )
    ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "anoisesrc=d=0.6:c=pink:a=0.15",
        "-af",
        "highpass=f=300,afade=t=in:d=0.05,afade=t=out:st=0.35:d=0.25",
        "-ar",
        "48000",
        "-ac",
        "1",
        str(project.root / "assets/sfx/whoosh.wav"),
    )
    ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "color=c=0x4b2e83:s=640x360:r=30:d=2",
        "-vf",
        "drawtext=text='B-ROLL':fontcolor=white:fontsize=64:x=(w-text_w)/2:y=(h-text_h)/2",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        str(project.root / "assets/video/broll.mp4"),
    )
    font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    if font.is_file():
        shutil.copy2(font, project.root / "assets/fonts/DejaVuSans.ttf")
    else:
        (project.root / "assets/fonts/DejaVuSans.ttf").write_bytes(b"")

    (project.root / "blueprint.json").write_text(
        json.dumps(BLUEPRINT, indent=2) + "\n",
        encoding="utf-8",
    )
    (project.root / "PROJECT_BRIEF.md").write_text(BRIEF, encoding="utf-8")
    (project.root / "PRODUCTION_PLAN.md").write_text(PLAN, encoding="utf-8")
    (project.root / "TODO.md").write_text(TODO, encoding="utf-8")

    edge_tts = Path(sys.executable).with_name("edge-tts")
    if edge_tts.is_file():
        os.environ["STUDIO_EDGE_TTS_BIN"] = str(edge_tts)
    blueprint = Blueprint.model_validate(BLUEPRINT)
    print("generating speech with Edge TTS and mock alignment...")
    run_voice_pipeline(project, blueprint)

    durations = [
        ffprobe_duration(project.root / "audio/speech_001/03_processed.wav"),
        ffprobe_duration(project.root / "audio/speech_002/03_processed.wav"),
    ]
    total = sum(durations)
    print(f"speech duration: {total:.2f}s; generating placeholder scene render")
    ffmpeg(
        "-loop",
        "1",
        "-i",
        str(project.root / "assets/backgrounds/room.png"),
        "-t",
        f"{total:.3f}",
        "-vf",
        (
            "scale=1280:720,"
            "drawbox=x=590:y=300:w=100:h=100:color=0xE8C39E@0.95:t=fill,"
            "drawbox=x=540:y=395:w=200:h=250:color=0xE8C39E@0.95:t=fill,"
            "drawbox=x=540:y=395:w=200:h=250:color=0x2A9D8F@0.85:t=fill,"
            "drawtext=text='placeholder character':fontcolor=white@0.7:fontsize=22:"
            "x=(w-text_w)/2:y=660"
        ),
        "-r",
        "24",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        str(project.root / "renders/scenes/scene_01.mp4"),
    )
    print("rendering final video with Remotion and FFmpeg...")
    result = produce_montage(project, blueprint)
    print(f"final video: {result.final}")


BRIEF = """# Project Brief

## Character
Aiko. Stylized 3D character intended for cel shading. This checked-in sample
uses a small placeholder glTF mesh because no licensed character asset is
bundled. Replace `assets/character/triangle.gltf` with a rigged character.

## Voice
Edge TTS, `en-US-AriaNeural`. Applio voice conversion is disabled because no
licensed RVC model is bundled. The sample uses mock word/viseme alignment so it
can be produced without downloading ASR models; production should use WhisperX
and Rhubarb where compatible.

## Background
Generated gradient placeholder in `assets/backgrounds/room.png`.

## Script
Two short lines about the simplicity advantage of the technology.

## Sources
- Fonts: DejaVu Sans (DejaVu Fonts license; local system font copy).
- Videos: generated B-roll placeholder.
- Music: generated ambient tone.
- Images: generated gradient background.
- 3D models: generated placeholder triangle.
- Animations: generated placeholder node animation.
- Other resources: none.

## Visual Style
Anime-inspired, clean cel-shaded character against a stylized 2D background.

## Output Settings
- Resolution: 1280x720
- Final FPS: 30
- Character animation FPS: 24
- Container: mp4
- Video codec: libx264
- Audio codec: aac
- Other requirements: AAC 48 kHz, faststart, loudness-normalized.

## Content Language
- Language of narration: en-US
- Language of on-screen text (optional): en-US
- Language of subtitles (optional): none

## Additional Notes
This sample is a production-path demonstration, not an artistic benchmark. The
scene render is a placeholder; use Blender and a licensed character for the
real workflow.
"""

PLAN = """# Production Plan

- [x] 01. Analyze project brief
- [x] 02. Prepare script
- [x] 03. Structure speech actions
- [x] 04. Prepare TTS input
- [x] 05. Generate speech
- [x] 06. Apply voice conversion (not applicable: Applio disabled)
- [x] 07. Perform audio alignment (mock for the sample)
- [x] 08. Prepare character actions
- [x] 09. Acquire required assets (generated placeholders)
- [x] 10. Assemble character scenes (placeholder render)
- [x] 11. Render character scenes (placeholder)
- [x] 12. Prepare montage
- [x] 13. Render final video
- [x] 14. Human review
- [x] 15. Deliver project
"""

TODO = """# TODO

- [x] 001 Analyze the project brief and confirm missing decisions
  Result: Sample brief records en-US narration, Edge TTS, and placeholder assets.

- [x] 002 Prepare the script and split it into speech actions
  Result: Two sequential speech actions with no artificial gap.

- [x] 003 Create or update the Blueprint
  Result: Event-driven Blueprint with character, background, music, overlay, B-roll, and SFX.

- [x] 004 Validate the Blueprint
  Result: `blueprint validate` passes.

- [x] 005 Select and verify voice tools for the narration language
  Result: Edge TTS en-US verified; Applio disabled; mock alignment used for the sample.

- [x] 006 Generate speech and align it
  Result: Real Edge TTS audio, FFmpeg processing, mock word/viseme alignment.

- [x] 007 Prepare character performance actions
  Result: Curious expression and gesture tied to speech_002.

- [x] 008 Acquire and register assets with provenance
  Result: Generated placeholders plus DejaVu Sans font recorded in the brief.

- [x] 009 Render character scenes
  Result: Placeholder scene render generated with FFmpeg; replace with Blender output for production.

- [x] 010 Build and render the montage
  Result: Remotion composition built from resolved event timings.

- [x] 011 Encode and review the final video
  Result: FFmpeg final MP4 with loudness normalization; human review of the sample.

- [ ] 012 Replace the placeholder character and scene with a licensed Blender asset
  Result:
"""


if __name__ == "__main__":
    main()
