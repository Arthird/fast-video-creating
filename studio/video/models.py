"""Typed props passed to the Remotion composition."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class VideoModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SceneClip(VideoModel):
    id: str
    src: str
    start_frame: int = Field(ge=0)
    duration_in_frames: int = Field(gt=0)
    transition: str = "cut"
    transition_frames: int = Field(default=0, ge=0)


class OverlayClip(VideoModel):
    id: str
    kind: str
    src: str | None = None
    text: str | None = None
    font_family: str | None = None
    x: float = 0.5
    y: float = 0.5
    scale: float = 1.0
    opacity: float = 1.0
    max_width: float = 0.6
    font_size: int = 64
    color: str = "#FFFFFF"
    animation: str = "fade"
    start_frame: int = Field(ge=0)
    duration_in_frames: int = Field(gt=0)


class VideoInsertClip(VideoModel):
    id: str
    src: str
    start_frame: int = Field(ge=0)
    duration_in_frames: int = Field(gt=0)
    fit: str = "cover"
    volume: float = 1.0
    loop: bool = False


class EffectClip(VideoModel):
    id: str
    effect: str = "vignette"
    intensity: float = 0.5
    start_frame: int = Field(ge=0)
    duration_in_frames: int = Field(gt=0)


class AudioClip(VideoModel):
    id: str
    src: str
    start_frame: int = Field(ge=0)
    duration_in_frames: int = Field(gt=0)
    volume: float = 1.0
    fade_in_frames: int = Field(default=0, ge=0)
    fade_out_frames: int = Field(default=0, ge=0)
    loop: bool = False


class FontAsset(VideoModel):
    family: str
    src: str


class MainProps(VideoModel):
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: int = Field(gt=0)
    duration_in_frames: int = Field(gt=0)
    background: str = "#000000"
    scenes: list[SceneClip] = Field(default_factory=list)
    overlays: list[OverlayClip] = Field(default_factory=list)
    videos: list[VideoInsertClip] = Field(default_factory=list)
    effects: list[EffectClip] = Field(default_factory=list)
    audio: list[AudioClip] = Field(default_factory=list)
    fonts: list[FontAsset] = Field(default_factory=list)
