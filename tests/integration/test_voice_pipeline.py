from __future__ import annotations

import json
import shutil

import pytest

from blueprint.models import Blueprint
from studio.voice.pipeline import run_voice_pipeline


@pytest.mark.integration
def test_voice_pipeline_with_mock_providers(project, blueprint_dict) -> None:
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        pytest.skip("FFmpeg is not installed")
    blueprint_dict["project"]["voice"]["tts"] = {
        "provider": "mock",
        "voice": "mock",
    }
    blueprint_dict["project"]["voice"]["alignment"] = {
        "word_provider": "mock",
        "viseme_provider": "mock",
    }
    blueprint = Blueprint.model_validate(blueprint_dict)
    manifests = run_voice_pipeline(project, blueprint)
    assert len(manifests) == 2
    for manifest in manifests:
        processed = project.root / manifest.processed_wav
        alignment = project.root / manifest.alignment
        assert processed.is_file()
        assert alignment.is_file()
        data = json.loads(alignment.read_text())
        assert data["words"]
        assert data["visemes"]
        assert (project.root / manifest.tts_wav).is_file()
        assert (project.root / manifest.converted_wav).is_file()
