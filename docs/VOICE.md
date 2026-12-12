# Language-Aware Voice Production

Voice production is selected after the narration language is known. Do not
assume English or use one toolchain for every language.

## Decision order

1. Establish `project.language.narration`.
2. Evaluate TTS language support, pronunciation, prosody, and voice availability.
3. Evaluate text normalization and pronunciation handling for the language.
4. Evaluate Applio/RVC model compatibility with the voice and language.
5. Evaluate alignment language support and phoneme/viseme capability.
6. Check hardware, installation complexity, and cost.
7. Record the selected providers and settings in the Blueprint.
8. Run `voice-pipeline check --verify-tools`.
9. Generate a short sample and listen before producing the full script.

If the narration language is missing, ask the user. Do not proceed with an
unverified or incompatible configuration.

## TTS providers

| Provider | Type | Language coverage | Quality | Notes |
|---|---|---|---|---|
| Edge TTS | Online, free | Broad, many locales | Good | Requires internet; text sent to remote service |
| Piper | Local, free | Many languages via voice models | Good, model-dependent | Requires matching `.onnx` voice |
| eSpeak NG | Local, free | Very broad | Robotic fallback | Offline only |
| mock | Local test adapter | Any | Test tone, not speech | CI/tests only |

The adapter checks the primary language subtag of the voice against the
narration language. This catches obvious mismatches; it does not judge artistic
quality.

### Edge TTS

```bash
edge-tts --voice en-US-AriaNeural --text "..." --write-media raw.mp3
```

Voice names carry the locale (`en-US-...`, `fr-FR-...`). Use `--rate` and
`--pitch` only when the adapter exposes them and the provider supports them.

### Piper

```bash
piper --model /path/to/voice.onnx --output_file raw.wav
```

Text is supplied on stdin. Set `voice.tts.model` or
`STUDIO_PIPER_VOICES_DIR`. Use a language-tagged voice name.

### eSpeak NG

```bash
espeak-ng -v en-us -w raw.wav --stdin
```

Use only when offline/low-resource operation matters more than quality.

## Applio voice conversion

Applio applies an RVC model to the TTS audio. It changes timbre, not
pronunciation or timing.

- The model, index, and embedder must match.
- The model must be compatible with the narration language and voice.
- Applio cannot prove language compatibility automatically. If enabled,
  `project.voice.applio.verified_languages` must include the narration language
  after human verification. The Blueprint validator rejects enabled, unverified
  models.
- Do not use voice models or source recordings without permission.

Current CLI shape:

```bash
applio infer \
  --input-path input.wav \
  --output-path converted.wav \
  --pth-path model.pth \
  --index-path model.index \
  --pitch 0 \
  --f0-method rmvpe \
  --index-rate 0.5 \
  --embedder-model contentvec
```

Standalone Applio may use `python core.py infer ...`; expose a wrapper via
`STUDIO_APPLIO_BIN`. See `tools/applio/SKILL.md`.

## Alignment and lip sync

Two providers serve different purposes:

| Provider | Output | Language support |
|---|---|---|
| WhisperX | Word timestamps | Default align models for a finite language set; custom `align_model` otherwise |
| Rhubarb Lip Sync | Mouth shapes A–H/X | English via PocketSphinx; other languages via phonetic recognizer |

WhisperX default align languages in the adapter:

```text
en fr de es it ja zh nl uk pt ar cs ru pl hu fi fa el tr da he vi ko ur te hi
ca ml no nn sk sl hr ro eu gl ka lv tl sv id
```

Other languages require `alignment.align_model`, or disable word alignment and
rely on Rhubarb phonetic visemes.

Rhubarb JSON:

```json
{
  "metadata": {"duration": 1.2},
  "mouthCues": [
    {"start": 0.0, "end": 0.2, "value": "A"},
    {"start": 0.2, "end": 0.5, "value": "C"}
  ]
}
```

Normalized alignment artifact:

```json
{
  "schema_version": "1.0",
  "language": "en-US",
  "audio": "/abs/path/03_processed.wav",
  "duration": 3.5,
  "words": [{"word": "Hello", "start": 0.0, "end": 0.4, "score": 0.9}],
  "phonemes": [],
  "visemes": [{"viseme": "A", "start": 0.0, "end": 0.2}],
  "providers": ["whisperx", "rhubarb"]
}
```

WhisperX's JSON does not export phone-level segments; the MVP uses word timings
plus Rhubarb visemes. Do not claim phonemes exist when they do not.

## Pipeline

```text
text preparation
  -> TTS raw audio
  -> canonical 48 kHz mono PCM WAV
  -> Applio conversion (or copy if disabled)
  -> fixed FFmpeg chain (highpass 80, lowpass 12000, loudnorm -16 LUFS)
  -> alignment on the final audio
  -> manifest + alignment JSON
```

The fixed chain is a constant in `studio/voice/audio.py`. Do not rewrite it per
action during ordinary production.

## Commands

```bash
uv run voice-pipeline check projects/<id> --verify-tools
uv run voice-pipeline plan projects/<id>
uv run voice-pipeline run projects/<id>
uv run voice-pipeline run projects/<id> --action speech_001
uv run voice-pipeline tts projects/<id> --action speech_001
uv run voice-pipeline convert projects/<id> --action speech_001
uv run voice-pipeline process projects/<id> --action speech_001
uv run voice-pipeline align projects/<id> --action speech_001
```

## Outputs

```text
audio/<action_id>/
  01_tts_raw.*
  01_tts.wav
  02_converted.wav
  03_processed.wav
  manifest.json
animation/alignment/<action_id>.json
```

After the pipeline, register the processed audio as a Blueprint asset and set
the speech action's `data.audio`. The CLI does not silently rewrite creative
data.

## Review

- Listen to every segment.
- Check pronunciation, missing words, clicks, and unnatural pauses.
- Verify consecutive speech connects without an unintended gap.
- Re-run only the affected action when possible.
- Re-align and re-render scenes if audio changes.
