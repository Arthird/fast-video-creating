# Troubleshooting

## `required executable not found`

The CLI reports the executable and an install hint. Set the matching override:

```bash
export STUDIO_BLENDER_BIN=/opt/blender/blender
export STUDIO_APPLIO_BIN=/opt/applio/applio
export STUDIO_WHISPERX_BIN=/opt/venv/bin/whisperx
export STUDIO_RHUBARB_BIN=/opt/rhubarb/rhubarb
export STUDIO_EDGE_TTS_BIN="$PWD/.venv/bin/edge-tts"
```

Check with `voice-pipeline check <project> --verify-tools`.

## `Blueprint validation failed`

Read the issue `code`, `path`, and `message`. Common causes:

- event typo or missing action (`unknown_event`),
- mutual dependencies (`event_cycle`),
- action on the wrong entity kind,
- asset ID/kind mismatch,
- undeclared expression,
- speech without audio (warning until the voice pipeline runs).

Run:

```bash
uv run blueprint validate <project>
uv run blueprint graph <project> --format mermaid
```

## `speech_audio_missing` warning

The speech action has no `data.audio` yet. Run the voice pipeline, register the
processed audio as an asset, and set the action's `audio` field. This is a
warning so the Blueprint can be authored before audio exists.

## Voice language mismatch

The voice name does not match the narration language. Choose a voice whose
primary subtag matches (e.g. `fr-FR-...` for French). Do not bypass the check
unless the provider's actual support has been verified.

## Applio language unverified

If `applio.enabled` is true, add the narration language to
`project.voice.applio.verified_languages` after confirming the RVC model supports
it. Applio cannot prove language compatibility.

## Edge TTS fails

- Check network access.
- Verify the voice name with the provider.
- Try a shorter text.
- Use a local Piper/eSpeak provider if the service is unavailable.

## Piper model not found

Set `project.voice.tts.model` to the `.onnx` path or set
`STUDIO_PIPER_VOICES_DIR`. The voice name must be language-tagged.

## WhisperX unsupported language

Provide `alignment.align_model` for a wav2vec2 model that supports the language,
or set `word_provider: "none"` and use Rhubarb phonetic visemes. Do not pretend
word alignment works when no model exists.

## Rhubarb produces no cues

- Verify the input is WAV/OGG.
- Check the recognizer (`pocketSphinx` for English, `phonetic` otherwise).
- Inspect the log; Rhubarb writes diagnostics to stderr.
- Ensure the audio is not silent.

## Blender fails or produces no file

- Check `logs/*_blender_*.log`.
- Verify `blender --version`.
- Confirm the character is `.glb`, `.gltf`, or `.fbx` (not `.blend`).
- Confirm the animation targets a compatible rig.
- Headless EEVEE may need a GL context; try Cycles CPU.
- Confirm the output path is writable and there is disk space.

## Blender shape keys not found

Expressions/lip sync are skipped with a log message. Verify the model's shape key
names and the character's `expressions`/`visemes` mapping. Do not rename keys in
the Blueprint without changing the model.

## Remotion: `node_modules` missing

```bash
cd remotion && npm install
```

## Remotion render fails

- Check network access for the Chrome Headless Shell download.
- Reduce `STUDIO_REMOTION_CONCURRENCY` (default 2).
- Check the props/public-dir paths.
- Verify all assets exist in the public dir.
- Check font files and family names.
- Run `npx tsc --noEmit` in `remotion/`.

## Video editor: scene render not found

Run:

```bash
uv run character-scene render <project> --scene <scene_id>
```

The expected file is `renders/scenes/<scene_id>.mp4` (or `.mov`/`.mkv`).

## Video editor: scene render shorter than Blueprint interval

Re-render the scene. The montage builder refuses to silently stretch a short
scene.

## FFmpeg final encode fails

- Check the intermediate has a video stream.
- Verify `libx264`/`aac` encoders exist.
- If the intermediate has no audio, the studio uses `-an`.
- Inspect `logs/*_ffmpeg_final.log`.

## Final video has no audio

- Check speech/music/SFX actions and their audio assets.
- Run `video-editor build --json` and inspect the audio clip count.
- Check the Remotion props/public dir.
- ffprobe the final file.

## Path safety error

Generated outputs must remain inside the project directory. Use a relative path
inside the project or a project-relative `--out`.

## Tests

```bash
uv run pytest -m "not integration and not remotion and not blender and not e2e"
uv run pytest -m integration
uv run pytest -m remotion
uv run pytest -m e2e
```

If a real-tool test is skipped, the application is not installed; that is not a
pass for the real integration.
