"""Execution artifact passed from Python to Blender."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class BlenderModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BlenderActionSpec(BlenderModel):
    id: str
    type: str
    start_frame: int = Field(ge=0)
    end_frame: int = Field(ge=0)
    text: str | None = None
    audio: str | None = None
    alignment: str | None = None
    animation: str | None = None
    expression: str | None = None
    intensity: float = 1.0
    loop: bool = False


class BlenderCharacterSpec(BlenderModel):
    id: str
    model: str
    rig: str | None = None
    expressions: list[str] = Field(default_factory=list)
    visemes: dict[str, str] = Field(default_factory=dict)
    cel_shading: bool = True
    outline: bool = True
    actions: list[BlenderActionSpec] = Field(default_factory=list)


class BlenderCameraSpec(BlenderModel):
    framing: str = "medium"
    target: str | None = None
    fov: float = 50.0


class BlenderSceneSpec(BlenderModel):
    schema_version: str = "1.0"
    project_id: str
    scene_id: str
    output: str
    width: int
    height: int
    fps: int
    frame_start: int = 0
    frame_end: int
    background: str | None = None
    background_fit: str = "cover"
    background_blur: float = 0.0
    characters: list[BlenderCharacterSpec] = Field(default_factory=list)
    camera: BlenderCameraSpec = Field(default_factory=BlenderCameraSpec)
    warnings: list[str] = Field(default_factory=list)
