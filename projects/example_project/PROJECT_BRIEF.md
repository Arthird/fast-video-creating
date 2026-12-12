# Project Brief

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
