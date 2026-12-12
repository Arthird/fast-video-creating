"""Strict, typed models for the production Blueprint.

The models in this module are the single source of truth for the Blueprint
format.  ``blueprint/schema.json`` is generated from them; it is never edited
by hand.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

SCHEMA_VERSION = "1.0"

Id = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z][A-Za-z0-9_-]*$",
    ),
]

EventRef = Annotated[
    str,
    StringConstraints(
        pattern=r"^(start|end|[A-Za-z][A-Za-z0-9_-]*\.(start|end))$",
    ),
]

LanguageCode = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$"),
]

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")]


class StrictModel(BaseModel):
    """Base model: unknown fields are always rejected."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class AssetSource(StrictModel):
    """Provenance for an asset.  Required for externally sourced material."""

    url: str | None = None
    author: str | None = None
    license: str | None = None
    attribution: str | None = None
    notes: str | None = None


class Asset(StrictModel):
    """A local file plus the information needed to credit it."""

    kind: Literal[
        "model",
        "image",
        "video",
        "audio",
        "music",
        "sfx",
        "animation",
        "font",
        "other",
    ]
    path: str = Field(min_length=1, max_length=512)
    source: AssetSource = Field(default_factory=AssetSource)

    @field_validator("path")
    @classmethod
    def _path_must_be_relative_posix(cls, value: str) -> str:
        if value.startswith("/") or value.startswith("\\"):
            raise ValueError("asset path must be relative to the project directory")
        if "\\" in value:
            raise ValueError("asset path must use '/' separators")
        parts = value.split("/")
        if any(part in {"", ".", ".."} for part in parts):
            raise ValueError("asset path must not contain empty, '.' or '..' components")
        return value


class LanguageConfig(StrictModel):
    narration: LanguageCode
    on_screen_text: LanguageCode | None = None
    subtitles: LanguageCode | None = None


class TTSConfig(StrictModel):
    """Language-aware TTS selection.  The provider is an external executable."""

    provider: Literal["edge-tts", "piper", "espeak-ng", "mock"] = "edge-tts"
    voice: str = Field(min_length=1, max_length=200)
    model: str | None = Field(default=None, max_length=512)
    rate: str | None = Field(default=None, max_length=32)
    pitch: str | None = Field(default=None, max_length=32)


class ApplioConfig(StrictModel):
    """Voice conversion settings.

    ``verified_languages`` is an explicit, human-verified statement that the
    chosen RVC model is suitable for those languages.  Applio itself cannot
    prove language compatibility.
    """

    enabled: bool = False
    model: str | None = Field(default=None, max_length=512)
    index: str | None = Field(default=None, max_length=512)
    pitch: int = Field(default=0, ge=-24, le=24)
    f0_method: str = Field(default="rmvpe", min_length=1, max_length=32)
    index_rate: float = Field(default=0.5, ge=0.0, le=1.0)
    embedder_model: str = Field(default="contentvec", min_length=1, max_length=64)
    verified_languages: list[LanguageCode] = Field(default_factory=list)

    @model_validator(mode="after")
    def _enabled_model_required(self) -> ApplioConfig:
        if self.enabled and not self.model:
            raise ValueError("applio.model is required when applio.enabled is true")
        return self


class AlignmentConfig(StrictModel):
    """Word alignment and viseme extraction providers.

    ``word_provider`` supplies word timestamps.  ``viseme_provider`` supplies
    mouth shapes for lip sync.  They are separate because WhisperX is
    multilingual but does not export phones in its JSON, while Rhubarb exports
    mouth shapes and has a language-independent phonetic recognizer.
    """

    word_provider: Literal["whisperx", "mock", "none"] = "whisperx"
    viseme_provider: Literal["rhubarb", "mock", "none"] = "rhubarb"
    model: str = Field(default="small", min_length=1, max_length=64)
    align_model: str | None = Field(default=None, max_length=256)
    device: Literal["auto", "cpu", "cuda"] = "auto"
    compute_type: str = Field(default="int8", min_length=1, max_length=32)


class VoiceConfig(StrictModel):
    tts: TTSConfig
    applio: ApplioConfig = Field(default_factory=ApplioConfig)
    alignment: AlignmentConfig = Field(default_factory=AlignmentConfig)


class OutputSettings(StrictModel):
    width: int = Field(default=1920, ge=64, le=7680)
    height: int = Field(default=1080, ge=64, le=4320)
    fps: int = Field(default=30, ge=1, le=120)
    character_fps: int = Field(default=24, ge=1, le=120)
    container: Literal["mp4", "mov", "mkv"] = "mp4"
    video_codec: str = Field(default="libx264", min_length=1, max_length=64)
    audio_codec: str = Field(default="aac", min_length=1, max_length=64)
    audio_sample_rate: int = Field(default=48000, ge=8000, le=192000)
    audio_bitrate: str = Field(default="192k", min_length=2, max_length=16)
    pixel_format: str = Field(default="yuv420p", min_length=1, max_length=32)
    crf: int = Field(default=18, ge=0, le=51)


class Project(StrictModel):
    id: Id
    title: str = Field(min_length=1, max_length=200)
    language: LanguageConfig
    voice: VoiceConfig
    output: OutputSettings = Field(default_factory=OutputSettings)


class SpeechData(StrictModel):
    text: str = Field(min_length=1)
    audio: Id | None = None
    voice: str | None = Field(default=None, max_length=200)


class AnimationData(StrictModel):
    animation: Id
    intensity: float = Field(default=0.7, ge=0.0, le=1.0)
    loop: bool = False


class GestureData(AnimationData):
    pass


class BodyAnimationData(AnimationData):
    pass


class ExpressionData(StrictModel):
    expression: str = Field(min_length=1, max_length=128)
    intensity: float = Field(default=1.0, ge=0.0, le=1.0)


class CameraData(StrictModel):
    framing: Literal["wide", "medium", "close_up"] = "medium"
    target: Id | None = None
    fov: float = Field(default=50.0, ge=10.0, le=120.0)


class OverlayData(StrictModel):
    asset: Id | None = None
    text: str | None = Field(default=None, max_length=2000)
    font: Id | None = None
    x: float = Field(default=0.5, ge=0.0, le=1.0)
    y: float = Field(default=0.5, ge=0.0, le=1.0)
    scale: float = Field(default=1.0, gt=0.0, le=4.0)
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)
    max_width: float = Field(default=0.6, gt=0.0, le=1.0)
    font_size: int = Field(default=64, ge=8, le=300)
    color: HexColor = "#FFFFFF"
    animation: Literal["none", "fade", "pop"] = "fade"

    @model_validator(mode="after")
    def _exactly_one_content(self) -> OverlayData:
        has_asset = self.asset is not None
        has_text = self.text is not None and self.text.strip() != ""
        if has_asset == has_text:
            raise ValueError("overlay must contain exactly one of 'asset' or non-empty 'text'")
        if self.font is not None and not has_text:
            raise ValueError("overlay.font is only valid for text overlays")
        return self


class VideoInsertData(StrictModel):
    asset: Id
    fit: Literal["cover", "contain"] = "cover"
    volume: float = Field(default=1.0, ge=0.0, le=1.0)
    loop: bool = False


class SoundEffectData(StrictModel):
    asset: Id
    volume: float = Field(default=1.0, ge=0.0, le=1.0)


class MusicData(StrictModel):
    asset: Id
    volume: float = Field(default=0.7, ge=0.0, le=1.0)
    fade_in: float = Field(default=0.0, ge=0.0)
    fade_out: float = Field(default=0.0, ge=0.0)
    loop: bool = False


class BackgroundData(StrictModel):
    asset: Id
    fit: Literal["cover", "contain"] = "cover"
    blur: float = Field(default=0.0, ge=0.0, le=50.0)


class EffectData(StrictModel):
    effect: Literal["vignette", "flash", "blur"] = "vignette"
    intensity: float = Field(default=0.5, ge=0.0, le=1.0)


class ActionBase(StrictModel):
    id: Id
    start: EventRef
    end: EventRef


class SpeechAction(ActionBase):
    type: Literal["speech"]
    data: SpeechData


class GestureAction(ActionBase):
    type: Literal["gesture"]
    data: GestureData


class ExpressionAction(ActionBase):
    type: Literal["expression"]
    data: ExpressionData


class BodyAnimationAction(ActionBase):
    type: Literal["body_animation"]
    data: BodyAnimationData


class CameraAction(ActionBase):
    type: Literal["camera"]
    data: CameraData


class OverlayAction(ActionBase):
    type: Literal["overlay"]
    data: OverlayData


class VideoInsertAction(ActionBase):
    type: Literal["video_insert"]
    data: VideoInsertData


class SoundEffectAction(ActionBase):
    type: Literal["sound_effect"]
    data: SoundEffectData


class MusicAction(ActionBase):
    type: Literal["music"]
    data: MusicData


class BackgroundAction(ActionBase):
    type: Literal["background"]
    data: BackgroundData


class EffectAction(ActionBase):
    type: Literal["effect"]
    data: EffectData


Action = Annotated[
    SpeechAction
    | GestureAction
    | ExpressionAction
    | BodyAnimationAction
    | CameraAction
    | OverlayAction
    | VideoInsertAction
    | SoundEffectAction
    | MusicAction
    | BackgroundAction
    | EffectAction,
    Field(discriminator="type"),
]


class EntityBase(StrictModel):
    name: str | None = Field(default=None, max_length=200)
    actions: list[Action] = Field(default_factory=list)


class CharacterEntity(EntityBase):
    kind: Literal["character"]
    model: Id
    rig: Id | None = None
    expressions: list[str] = Field(default_factory=list)
    visemes: dict[str, str] = Field(default_factory=dict)
    cel_shading: bool = True
    outline: bool = True


class CameraEntity(EntityBase):
    kind: Literal["camera"]
    default_framing: Literal["wide", "medium", "close_up"] = "medium"


class EnvironmentEntity(EntityBase):
    kind: Literal["environment"]
    background: Id | None = None


class AudioEntity(EntityBase):
    kind: Literal["audio"]
    role: Literal["voice", "music", "sfx"] = "voice"


class OverlayEntity(EntityBase):
    kind: Literal["overlay"]


Entity = Annotated[
    CharacterEntity | CameraEntity | EnvironmentEntity | AudioEntity | OverlayEntity,
    Field(discriminator="kind"),
]


class Scene(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    characters: list[Id] = Field(default_factory=list)
    environment: Id | None = None
    camera: Id | None = None
    start: EventRef = "start"
    end: EventRef = "end"


class Blueprint(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    project: Project
    assets: dict[Id, Asset] = Field(default_factory=dict)
    entities: dict[Id, Entity] = Field(default_factory=dict)
    scenes: dict[Id, Scene] = Field(default_factory=dict)


def primary_language(language: str) -> str:
    """Return the primary language subtag, lower-cased (``en-US`` -> ``en``)."""

    return language.replace("_", "-").split("-", 1)[0].lower()
