"""Language-aware word alignment and viseme extraction.

WhisperX supplies word timestamps for its supported languages.  Rhubarb Lip
Sync supplies mouth shapes and has a language-independent phonetic recognizer.
Neither tool is implemented here; both are external executables.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from blueprint.models import AlignmentConfig
from studio.config import require_tool, timeout_for
from studio.errors import AlignmentError, ConfigurationError
from studio.media import media_duration
from studio.paths import atomic_write_text, ensure_dir
from studio.process import run_process, which
from studio.text import primary_language
from studio.voice.models import AlignmentResult, VisemeCue, WordTiming

# Languages with a default WhisperX alignment model.  A custom align_model can
# extend this list; do not silently pretend an unsupported language works.
WHISPERX_ALIGN_LANGUAGES: frozenset[str] = frozenset(
    {
        "en",
        "fr",
        "de",
        "es",
        "it",
        "ja",
        "zh",
        "nl",
        "uk",
        "pt",
        "ar",
        "cs",
        "ru",
        "pl",
        "hu",
        "fi",
        "fa",
        "el",
        "tr",
        "da",
        "he",
        "vi",
        "ko",
        "ur",
        "te",
        "hi",
        "ca",
        "ml",
        "no",
        "nn",
        "sk",
        "sl",
        "hr",
        "ro",
        "eu",
        "gl",
        "ka",
        "lv",
        "tl",
        "sv",
        "id",
    }
)

_VISEME_BY_LETTER = {
    **{letter: "A" for letter in "pbm"},
    **{letter: "B" for letter in "kst"},
    **{letter: "C" for letter in "ehn"},
    **{letter: "D" for letter in "a"},
    **{letter: "E" for letter in "o"},
    **{letter: "F" for letter in "uw"},
    **{letter: "G" for letter in "fv"},
    **{letter: "H" for letter in "l"},
}


def check_alignment_configuration(
    config: AlignmentConfig,
    language: str,
    *,
    verify_tools: bool = False,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    primary = primary_language(language)

    if config.word_provider == "whisperx":
        if primary not in WHISPERX_ALIGN_LANGUAGES and not config.align_model:
            errors.append(
                f"WhisperX has no default alignment model for '{primary}'. "
                "Set project.voice.alignment.align_model to a wav2vec2 model for "
                "this language, or set word_provider to 'none' and use Rhubarb "
                "phonetic visemes."
            )
        if verify_tools:
            try:
                require_tool("whisperx")
            except Exception as exc:
                errors.append(str(exc))
    elif config.word_provider == "none":
        warnings.append("word timestamps are disabled; lip sync will use visemes only")

    if config.viseme_provider == "rhubarb":
        if verify_tools:
            try:
                require_tool("rhubarb")
            except Exception as exc:
                errors.append(str(exc))
        if primary != "en":
            warnings.append(
                f"Rhubarb will use its phonetic recognizer for '{primary}'; "
                "English uses PocketSphinx automatically"
            )
    elif config.viseme_provider == "none":
        warnings.append("viseme extraction is disabled; lip sync will be limited")

    if config.word_provider == "none" and config.viseme_provider == "none":
        warnings.append("no alignment provider is enabled")
    return errors, warnings


def resolve_device(config: AlignmentConfig) -> str:
    if config.device != "auto":
        return config.device
    return "cuda" if which("nvidia-smi") is not None else "cpu"


def align_audio(
    audio: Path,
    *,
    text: str,
    language: str,
    config: AlignmentConfig,
    output_path: Path,
    raw_dir: Path | None = None,
    log_path: Path | None = None,
) -> AlignmentResult:
    if not audio.is_file():
        raise AlignmentError(f"audio file does not exist: {audio}")
    duration = media_duration(audio)
    errors, warnings = check_alignment_configuration(config, language)
    if errors:
        raise ConfigurationError("\n".join(errors))

    words: list[WordTiming] = []
    visemes: list[VisemeCue] = []
    providers: list[str] = []

    if config.word_provider == "whisperx":
        words = run_whisperx(
            audio,
            language=language,
            config=config,
            output_dir=raw_dir or output_path.parent / "alignment_raw",
            log_path=log_path,
        )
        providers.append("whisperx")
    elif config.word_provider == "mock":
        words = mock_words(text, duration)
        providers.append("mock-words")

    if config.viseme_provider == "rhubarb":
        visemes = run_rhubarb(
            audio,
            text=text,
            language=language,
            output_path=output_path.with_suffix(".rhubarb.json"),
            log_path=log_path,
        )
        providers.append("rhubarb")
    elif config.viseme_provider == "mock":
        visemes = mock_visemes(text, duration)
        providers.append("mock-visemes")

    result = AlignmentResult(
        language=language,
        audio=str(audio),
        duration=duration,
        words=words,
        visemes=visemes,
        providers=providers,
    )
    write_alignment(result, output_path)
    if warnings and log_path is not None and log_path.is_file():
        log_path.write_text(
            log_path.read_text(encoding="utf-8") + "\n" + "\n".join(warnings) + "\n",
            encoding="utf-8",
        )
    return result


def run_whisperx(
    audio: Path,
    *,
    language: str,
    config: AlignmentConfig,
    output_dir: Path,
    log_path: Path | None,
) -> list[WordTiming]:
    ensure_dir(output_dir)
    args = [
        require_tool("whisperx"),
        str(audio),
        "--model",
        config.model,
        "--language",
        primary_language(language),
        "--output_format",
        "json",
        "--output_dir",
        str(output_dir),
        "--compute_type",
        config.compute_type,
    ]
    device = resolve_device(config)
    args.extend(["--device", device])
    if config.align_model:
        args.extend(["--align_model", config.align_model])
    for old in output_dir.glob("*.json"):
        old.unlink()
    run_process(args, timeout=timeout_for("whisperx"), log_path=log_path)
    candidates = sorted(output_dir.glob("*.json"))
    if not candidates:
        raise AlignmentError(f"WhisperX produced no JSON output in {output_dir}")
    data = json.loads(candidates[0].read_text(encoding="utf-8"))
    return parse_whisperx_words(data)


def parse_whisperx_words(data: dict[str, Any]) -> list[WordTiming]:
    raw_words: list[dict[str, Any]] = []
    top_level = data.get("word_segments")
    if isinstance(top_level, list):
        raw_words.extend(item for item in top_level if isinstance(item, dict))
    for segment in data.get("segments", []):
        if isinstance(segment, dict) and isinstance(segment.get("words"), list):
            raw_words.extend(item for item in segment["words"] if isinstance(item, dict))

    words: list[WordTiming] = []
    seen: set[tuple[str, float, float]] = set()
    for item in raw_words:
        text = str(item.get("word") or item.get("text") or "").strip()
        start = item.get("start")
        end = item.get("end")
        if not text or start is None or end is None:
            continue
        try:
            start_value = float(start)
            end_value = float(end)
        except (TypeError, ValueError):
            continue
        if start_value < 0 or end_value < start_value:
            continue
        key = (text, round(start_value, 4), round(end_value, 4))
        if key in seen:
            continue
        seen.add(key)
        score = item.get("score")
        words.append(
            WordTiming(
                word=text,
                start=start_value,
                end=end_value,
                score=float(score) if score is not None else None,
            )
        )
    words.sort(key=lambda word: (word.start, word.end))
    if not words:
        raise AlignmentError("WhisperX output contained no usable word timestamps")
    return words


def run_rhubarb(
    audio: Path,
    *,
    text: str,
    language: str,
    output_path: Path,
    log_path: Path | None,
) -> list[VisemeCue]:
    ensure_dir(output_path.parent)
    recognizer = "pocketSphinx" if primary_language(language) == "en" else "phonetic"
    args = [
        require_tool("rhubarb"),
        "-r",
        recognizer,
        "-f",
        "json",
        "-o",
        str(output_path),
        "--extendedShapes",
        "GHX",
        "--quiet",
    ]
    if text.strip():
        dialog_path = output_path.with_suffix(".dialog.txt")
        dialog_path.write_text(text, encoding="utf-8")
        args.extend(["-d", str(dialog_path)])
    args.append(str(audio))
    run_process(args, timeout=timeout_for("rhubarb"), log_path=log_path)
    if not output_path.is_file():
        raise AlignmentError(f"Rhubarb produced no output: {output_path}")
    data = json.loads(output_path.read_text(encoding="utf-8"))
    cues: list[VisemeCue] = []
    for cue in data.get("mouthCues", []):
        try:
            start = float(cue["start"])
            end = float(cue["end"])
            value = str(cue["value"])
        except (KeyError, TypeError, ValueError):
            continue
        if value and end >= start:
            cues.append(VisemeCue(viseme=value, start=start, end=end))
    if not cues:
        raise AlignmentError("Rhubarb output contained no mouth cues")
    cues.sort(key=lambda cue: (cue.start, cue.end))
    return cues


def mock_words(text: str, duration: float) -> list[WordTiming]:
    tokens = re.findall(r"\S+", text)
    if not tokens:
        return []
    step = duration / len(tokens)
    return [
        WordTiming(
            word=token,
            start=index * step,
            end=min(duration, (index + 1) * step),
            score=1.0,
        )
        for index, token in enumerate(tokens)
    ]


def mock_visemes(text: str, duration: float) -> list[VisemeCue]:
    words = mock_words(text, duration)
    if not words:
        return [VisemeCue(viseme="X", start=0.0, end=duration)]
    cues: list[VisemeCue] = []
    for word in words:
        letter = next((char.lower() for char in word.word if char.isalpha()), "a")
        viseme = _VISEME_BY_LETTER.get(letter, "C")
        cues.append(VisemeCue(viseme=viseme, start=word.start, end=word.end))
    return cues


def write_alignment(result: AlignmentResult, path: Path) -> Path:
    ensure_dir(path.parent)
    atomic_write_text(path, result.to_json())
    return path
