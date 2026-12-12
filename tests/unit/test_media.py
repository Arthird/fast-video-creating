from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from studio import media
from studio.errors import MediaError


def _result(payload: dict):
    return SimpleNamespace(stdout=json.dumps(payload))


def test_ffprobe_json_parses(monkeypatch, tmp_path) -> None:
    path = tmp_path / "a.mp4"
    path.write_bytes(b"x")
    monkeypatch.setattr(media, "require_tool", lambda name: "/usr/bin/ffprobe")
    monkeypatch.setattr(media, "run_process", lambda args, **kwargs: _result({"format": {}}))
    assert media.ffprobe_json(path) == {"format": {}}


def test_ffprobe_json_missing_file(tmp_path) -> None:
    with pytest.raises(MediaError):
        media.ffprobe_json(tmp_path / "missing.mp4")


def test_ffprobe_json_invalid_json(monkeypatch, tmp_path) -> None:
    path = tmp_path / "a.mp4"
    path.write_bytes(b"x")
    monkeypatch.setattr(media, "require_tool", lambda name: "ffprobe")
    monkeypatch.setattr(
        media,
        "run_process",
        lambda args, **kwargs: SimpleNamespace(stdout="not json"),
    )
    with pytest.raises(MediaError):
        media.ffprobe_json(path)


def test_media_duration_prefers_format(monkeypatch, tmp_path) -> None:
    path = tmp_path / "a.wav"
    path.write_bytes(b"x")
    monkeypatch.setattr(
        media,
        "ffprobe_json",
        lambda path, log_path=None: {"format": {"duration": "2.5"}},
    )
    assert media.media_duration(path) == 2.5


def test_media_duration_falls_back_to_stream(monkeypatch, tmp_path) -> None:
    path = tmp_path / "a.wav"
    path.write_bytes(b"x")
    monkeypatch.setattr(
        media,
        "ffprobe_json",
        lambda path, log_path=None: {
            "format": {},
            "streams": [{"duration": "3.0"}],
        },
    )
    assert media.media_duration(path) == 3.0


def test_media_duration_unknown(monkeypatch, tmp_path) -> None:
    path = tmp_path / "a.wav"
    path.write_bytes(b"x")
    monkeypatch.setattr(media, "ffprobe_json", lambda path, log_path=None: {})
    with pytest.raises(MediaError):
        media.media_duration(path)


def test_audio_duration_requires_audio_stream(monkeypatch, tmp_path) -> None:
    path = tmp_path / "a.mp4"
    path.write_bytes(b"x")
    monkeypatch.setattr(
        media,
        "ffprobe_json",
        lambda path, log_path=None: {"streams": [{"codec_type": "video"}]},
    )
    with pytest.raises(MediaError):
        media.audio_duration(path)


def test_video_info(monkeypatch, tmp_path) -> None:
    path = tmp_path / "a.mp4"
    path.write_bytes(b"x")
    monkeypatch.setattr(
        media,
        "ffprobe_json",
        lambda path, log_path=None: {
            "format": {"duration": "2.0"},
            "streams": [
                {
                    "codec_type": "video",
                    "width": 640,
                    "height": 360,
                    "codec_name": "h264",
                    "avg_frame_rate": "30/1",
                },
                {"codec_type": "audio"},
            ],
        },
    )
    info = media.video_info(path)
    assert info["width"] == 640
    assert info["height"] == 360
    assert info["fps"] == 30
    assert info["has_audio"] is True


def test_video_info_requires_video_stream(monkeypatch, tmp_path) -> None:
    path = tmp_path / "a.wav"
    path.write_bytes(b"x")
    monkeypatch.setattr(
        media,
        "ffprobe_json",
        lambda path, log_path=None: {"streams": [{"codec_type": "audio"}]},
    )
    with pytest.raises(MediaError):
        media.video_info(path)


def test_run_ffmpeg_uses_argument_list(monkeypatch, tmp_path) -> None:
    captured: dict = {}
    monkeypatch.setattr(media, "require_tool", lambda name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(
        media,
        "run_process",
        lambda args, **kwargs: captured.update(args=list(args)) or SimpleNamespace(),
    )
    media.run_ffmpeg(["-i", "in.wav", "out.wav"], log_path=tmp_path / "log")
    assert captured["args"][:3] == ["/usr/bin/ffmpeg", "-hide_banner", "-y"]
