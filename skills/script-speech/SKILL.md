---
name: script-speech
description: Write or revise the script, split it into speech actions, prepare language-aware TTS text, and drive the voice pipeline. Use when creating narration or changing spoken content.
---

# Script & Speech

You own the spoken content: script, segmentation, pronunciation-sensitive text,
and the speech actions in the Blueprint. You do not implement TTS or voice
conversion; you prepare text and coordinate the Voice Pipeline CLI.

## 1. Write the script for the chosen format

- Match the narration language and audience.
- Prefer short, speakable sentences with natural punctuation.
- Read the result aloud mentally: if a sentence is hard to breathe through, split
  it at a natural clause boundary.
- Keep terminology consistent across the project.
- Do not add stage directions, markdown emphasis, or camera notes to the spoken
  text.
- If the user supplied a script, preserve their wording unless a change is
  needed for pronunciation or timing. Ask before rewriting substantially.

## 2. Split into speech actions

Each speech action is one contiguous spoken unit. A speech action becomes one TTS
request and one audio file.

### Synchronization rule

If another action (gesture, expression, cut, overlay, B-roll) must occur in the
middle of a sentence, split that sentence into multiple speech actions.

Do **not** add word markers, offsets, or hidden trigger points.

Example:

```text
speech_001: "This technology has an important advantage."
speech_002: "And that is its simplicity."
gesture_001: start = speech_002.start, end = speech_002.end
```

### No automatic pause

Consecutive speech actions may have zero silence between them. Splitting a
sentence does not mean inserting a pause. Connect them with events:

```json
speech_001: start = "start",          end = "speech_002.start"
speech_002: start = "speech_001.end", end = "end"
```

The alignment/audio pipeline processes each segment. Do not add punctuation
merely to force a pause unless the performance genuinely needs one.

## 3. Prepare text for TTS

Use `studio/text.py::prepare_speech_text` through the pipeline. It:

- normalizes whitespace and non-breaking spaces,
- removes simple markdown emphasis/backticks,
- strips leading heading/bullet markers,
- does **not** add terminal punctuation automatically.

Provider-specific normalization stays in the provider adapter. Do not write a
custom pronunciation model. For names, acronyms, or unusual words:

- Prefer a phonetic respelling in the script if the user approves it.
- Use SSML/provider features only if the selected provider supports them and the
  adapter exposes them.
- Keep a note in the project brief for recurring pronunciations.

## 4. Language and voice selection

Before generating audio:

1. Read `project.language.narration` in the Blueprint.
2. If it is missing, ask the user. Do not default to English.
3. Select a TTS provider and voice that support that language.
4. Run:

```bash
uv run voice-pipeline check projects/<id> --verify-tools
```

The CLI checks the voice's primary language subtag against the narration
language and refuses obvious mismatches. It cannot judge artistic quality; listen
to a short sample before producing the full script.

Record the selected provider/voice in `project.voice.tts` (Blueprint Manager
Skill).

## 5. Generate speech and align it

```bash
uv run voice-pipeline plan projects/<id>
uv run voice-pipeline run projects/<id>
```

The pipeline:

```text
TTS -> canonical WAV -> Applio (or copy) -> fixed FFmpeg chain -> alignment
```

Outputs per action:

- `audio/<action_id>/01_tts.wav`
- `audio/<action_id>/02_converted.wav`
- `audio/<action_id>/03_processed.wav`
- `animation/alignment/<action_id>.json`
- `audio/<action_id>/manifest.json`

Alignment runs on the final processed audio.

After the pipeline:

1. Register the processed audio as an asset in the Blueprint:

```json
"speech_001_audio": {
  "kind": "audio",
  "path": "audio/speech_001/03_processed.wav"
}
```

2. Set `data.audio` on the speech action.
3. Validate the Blueprint.

Do not overwrite original source recordings. Generated artifacts live in the
project's designated directories.

## 6. Review the speech

- Listen to each segment.
- Check pronunciation, missing words, clicks, and unnatural pauses.
- Check that consecutive segments connect without an unintended gap.
- Re-run only the affected action if one segment is wrong.
- If a segment is regenerated, re-run alignment and re-render scenes that use it.

## 7. Speech action checklist

- [ ] One clear spoken unit per action.
- [ ] Unique action ID.
- [ ] Text is in the narration language.
- [ ] Start/end events express the intended sequence.
- [ ] No word markers or absolute times.
- [ ] Audio asset registered and assigned.
- [ ] Alignment artifact exists.
- [ ] Blueprint validates.
- [ ] Audio reviewed by a human.
