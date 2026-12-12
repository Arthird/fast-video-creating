"""Small, language-neutral text preparation for TTS.

This is deliberately not a TTS model or a pronunciation engine.  Provider
specific normalization stays in the provider adapter.  In particular, this
module never adds punctuation to a speech fragment, because splitting a
sentence for synchronization must not introduce an artificial pause.
"""

from __future__ import annotations

import re

_WHITESPACE = re.compile(r"\s+")
_MARKDOWN_MARKS = re.compile(r"(\*\*|__|`)")


def prepare_speech_text(text: str) -> str:
    """Normalize script text without changing its meaning or pacing."""

    value = text.replace("\u00a0", " ").replace("\u200b", "")
    value = _MARKDOWN_MARKS.sub("", value)
    lines: list[str] = []
    for line in value.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            stripped = stripped.lstrip("#").strip()
        if stripped.startswith(("- ", "* ", "> ")):
            stripped = stripped[2:].strip()
        if stripped:
            lines.append(stripped)
    value = " ".join(lines)
    return _WHITESPACE.sub(" ", value).strip()


def normalize_language_tag(language: str) -> str:
    return language.replace("_", "-").strip()


def primary_language(language: str) -> str:
    return normalize_language_tag(language).split("-", 1)[0].lower()


def language_matches(expected: str, actual: str) -> bool:
    return primary_language(expected) == primary_language(actual)
