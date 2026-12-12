"""Typed execution artifacts for the voice pipeline."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WordTiming(StrictArtifact):
    word: str
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)
    score: float | None = None

    @model_validator(mode="after")
    def _ordered(self) -> WordTiming:
        if self.end < self.start:
            raise ValueError("word end must not be before start")
        return self


class PhonemeTiming(StrictArtifact):
    phoneme: str
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)


class VisemeCue(StrictArtifact):
    viseme: str
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)

    @model_validator(mode="after")
    def _ordered(self) -> VisemeCue:
        if self.end < self.start:
            raise ValueError("viseme end must not be before start")
        return self


class AlignmentResult(StrictArtifact):
    schema_version: str = "1.0"
    language: str
    audio: str
    duration: float = Field(gt=0.0)
    words: list[WordTiming] = Field(default_factory=list)
    phonemes: list[PhonemeTiming] = Field(default_factory=list)
    visemes: list[VisemeCue] = Field(default_factory=list)
    providers: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _within_duration(self) -> AlignmentResult:
        tolerance = 0.25
        for word in self.words:
            if word.end > self.duration + tolerance:
                raise ValueError(
                    f"word ends at {word.end:.3f}s beyond duration {self.duration:.3f}s"
                )
        for phoneme in self.phonemes:
            if phoneme.end > self.duration + tolerance:
                raise ValueError(
                    f"phoneme ends at {phoneme.end:.3f}s beyond duration {self.duration:.3f}s"
                )
        for cue in self.visemes:
            if cue.end > self.duration + tolerance:
                raise ValueError(
                    f"viseme ends at {cue.end:.3f}s beyond duration {self.duration:.3f}s"
                )
        return self

    def to_json(self) -> str:
        return self.model_dump_json(indent=2) + "\n"


class VoiceManifest(StrictArtifact):
    schema_version: str = "1.0"
    action_id: str
    text: str
    language: str
    tts_provider: str
    tts_voice: str
    applio_enabled: bool
    applio_model: str | None = None
    alignment_word_provider: str
    alignment_viseme_provider: str
    raw_tts: str
    tts_wav: str
    converted_wav: str
    processed_wav: str
    alignment: str
    duration: float
    warnings: list[str] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")
