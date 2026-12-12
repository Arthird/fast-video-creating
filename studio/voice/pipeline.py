"""Voice pipeline orchestration: TTS -> Applio -> fixed processing -> alignment."""

from __future__ import annotations

import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from blueprint.models import Blueprint, SpeechAction
from studio.config import require_tool, timeout_for
from studio.errors import ConfigurationError, VoicePipelineError
from studio.media import media_duration
from studio.paths import atomic_write_text
from studio.process import run_process
from studio.project import ProjectPaths
from studio.text import prepare_speech_text
from studio.voice.alignment import align_audio, check_alignment_configuration
from studio.voice.audio import convert_to_wav, process_audio
from studio.voice.models import AlignmentResult, VoiceManifest
from studio.voice.providers import (
    TTSResult,
    check_tts_configuration,
    get_tts_provider,
    tts_output_suffix,
)


@dataclass(frozen=True)
class SpeechTarget:
    entity_id: str
    action: SpeechAction


def find_speech_targets(
    blueprint: Blueprint,
    action_ids: Iterable[str] | None = None,
) -> list[SpeechTarget]:
    wanted = set(action_ids) if action_ids else None
    targets: list[SpeechTarget] = []
    found: set[str] = set()
    for entity_id, entity in blueprint.entities.items():
        for action in entity.actions:
            if action.type != "speech":
                continue
            if wanted is None or action.id in wanted:
                targets.append(SpeechTarget(entity_id, action))
                found.add(action.id)
    if wanted is not None:
        missing = wanted - found
        if missing:
            raise VoicePipelineError(
                "requested action(s) are not speech actions: " + ", ".join(sorted(missing))
            )
    return targets


def check_voice_configuration(
    blueprint: Blueprint,
    *,
    project_root: Path | None = None,
    verify_tools: bool = False,
) -> tuple[list[str], list[str]]:
    language = blueprint.project.language.narration
    tts_errors, tts_warnings = check_tts_configuration(
        blueprint.project.voice.tts,
        language,
        project_root=project_root,
        verify_tools=verify_tools,
    )
    align_errors, align_warnings = check_alignment_configuration(
        blueprint.project.voice.alignment,
        language,
        verify_tools=verify_tools,
    )
    errors = [*tts_errors, *align_errors]
    warnings = [*tts_warnings, *align_warnings]

    applio = blueprint.project.voice.applio
    if applio.enabled:
        if project_root is not None and applio.model:
            try:
                _external_path(project_root, applio.model)
            except ConfigurationError as exc:
                errors.append(exc.message)
        if verify_tools:
            try:
                require_tool("applio")
            except Exception as exc:
                errors.append(str(exc))
    return errors, warnings


def synthesize_action(
    project: ProjectPaths,
    blueprint: Blueprint,
    target: SpeechTarget,
) -> TTSResult:
    config = blueprint.project.voice.tts
    text = prepare_speech_text(target.action.data.text)
    if not text:
        raise VoicePipelineError(f"speech action '{target.action.id}' has empty text")
    directory = project.audio_action_dir(target.action.id)
    raw = directory / f"01_tts_raw{tts_output_suffix(config.provider)}"
    provider = get_tts_provider(config)
    result = provider.synthesize(
        text,
        raw,
        config,
        blueprint.project.language.narration,
        project_root=project.root,
        log_path=project.log_path(f"tts_{target.action.id}"),
    )
    convert_to_wav(
        result.path,
        directory / "01_tts.wav",
        log_path=project.log_path(f"tts_wav_{target.action.id}"),
    )
    return result


def convert_action(
    project: ProjectPaths,
    blueprint: Blueprint,
    target: SpeechTarget,
    *,
    source: Path | None = None,
) -> Path:
    directory = project.audio_action_dir(target.action.id)
    source = source or directory / "01_tts.wav"
    destination = directory / "02_converted.wav"
    config = blueprint.project.voice.applio
    if not source.is_file():
        raise VoicePipelineError(
            f"cannot convert '{target.action.id}': TTS audio not found at {source}"
        )
    if not config.enabled:
        shutil.copy2(source, destination)
        return destination
    model = _external_path(project.root, config.model or "")
    index = _external_path(project.root, config.index) if config.index else None
    args = [
        require_tool("applio"),
        "infer",
        "--input-path",
        str(source),
        "--output-path",
        str(destination),
        "--pth-path",
        str(model),
        "--index-path",
        str(index) if index is not None else "",
        "--pitch",
        str(config.pitch),
        "--f0-method",
        config.f0_method,
        "--index-rate",
        str(config.index_rate),
        "--embedder-model",
        config.embedder_model,
    ]
    run_process(
        args,
        timeout=timeout_for("applio"),
        log_path=project.log_path(f"applio_{target.action.id}"),
    )
    if not destination.is_file() or destination.stat().st_size == 0:
        raise VoicePipelineError(f"Applio did not produce output: {destination}")
    return destination


def process_action(
    project: ProjectPaths,
    target: SpeechTarget,
    *,
    source: Path | None = None,
) -> Path:
    directory = project.audio_action_dir(target.action.id)
    source = source or directory / "02_converted.wav"
    if not source.is_file():
        raise VoicePipelineError(
            f"cannot process '{target.action.id}': converted audio not found at {source}"
        )
    return process_audio(
        source,
        directory / "03_processed.wav",
        log_path=project.log_path(f"audio_process_{target.action.id}"),
    )


def align_action(
    project: ProjectPaths,
    blueprint: Blueprint,
    target: SpeechTarget,
    *,
    audio: Path | None = None,
) -> AlignmentResult:
    directory = project.audio_action_dir(target.action.id)
    audio = audio or directory / "03_processed.wav"
    return align_audio(
        audio,
        text=prepare_speech_text(target.action.data.text),
        language=blueprint.project.language.narration,
        config=blueprint.project.voice.alignment,
        output_path=project.alignment_path(target.action.id),
        raw_dir=directory / "alignment_raw",
        log_path=project.log_path(f"alignment_{target.action.id}"),
    )


def run_voice_action(
    project: ProjectPaths,
    blueprint: Blueprint,
    target: SpeechTarget,
) -> VoiceManifest:
    errors, warnings = check_voice_configuration(blueprint, project_root=project.root)
    if errors:
        raise ConfigurationError("\n".join(errors))

    tts_result = synthesize_action(project, blueprint, target)
    converted = convert_action(project, blueprint, target)
    processed = process_action(project, target)
    align_action(project, blueprint, target, audio=processed)
    duration = media_duration(processed)

    directory = project.audio_action_dir(target.action.id)
    manifest = VoiceManifest(
        action_id=target.action.id,
        text=prepare_speech_text(target.action.data.text),
        language=blueprint.project.language.narration,
        tts_provider=blueprint.project.voice.tts.provider,
        tts_voice=blueprint.project.voice.tts.voice,
        applio_enabled=blueprint.project.voice.applio.enabled,
        applio_model=blueprint.project.voice.applio.model,
        alignment_word_provider=blueprint.project.voice.alignment.word_provider,
        alignment_viseme_provider=blueprint.project.voice.alignment.viseme_provider,
        raw_tts=project.relative(tts_result.path),
        tts_wav=project.relative(directory / "01_tts.wav"),
        converted_wav=project.relative(converted),
        processed_wav=project.relative(processed),
        alignment=project.relative(project.alignment_path(target.action.id)),
        duration=duration,
        warnings=[*tts_result.warnings, *warnings],
    )
    atomic_write_text(
        directory / "manifest.json",
        manifest.model_dump_json(indent=2) + "\n",
    )
    return manifest


def run_voice_pipeline(
    project: ProjectPaths,
    blueprint: Blueprint,
    action_ids: Iterable[str] | None = None,
) -> list[VoiceManifest]:
    targets = find_speech_targets(blueprint, action_ids)
    if not targets:
        raise VoicePipelineError("no speech actions found in the Blueprint")
    errors, _ = check_voice_configuration(blueprint, project_root=project.root, verify_tools=True)
    if errors:
        raise ConfigurationError("\n".join(errors))
    manifests: list[VoiceManifest] = []
    for target in targets:
        manifests.append(run_voice_action(project, blueprint, target))
    return manifests


def _external_path(root: Path, value: str) -> Path:
    if not value:
        raise ConfigurationError("a required Applio model path is empty")
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = root / path
    if not path.is_file():
        raise ConfigurationError(
            f"Applio file not found: {path}",
            hint="put the .pth/.index file in the project or use an absolute path",
        )
    return path
