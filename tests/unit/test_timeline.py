from __future__ import annotations

import pytest

from blueprint.graph import GraphError
from blueprint.models import Blueprint
from blueprint.timeline import TimelineError, resolve_timeline, seconds_to_frames


def test_resolve_uses_real_durations(blueprint: Blueprint) -> None:
    timeline = resolve_timeline(
        blueprint,
        {"speech_001": 2.0, "speech_002": 2.0, "sfx_001": 0.5},
    )
    assert timeline.total_duration == pytest.approx(4.0)
    assert timeline.timing("speech_001").start == pytest.approx(0.0)
    assert timeline.timing("speech_001").end == pytest.approx(2.0)
    assert timeline.timing("speech_002").start == pytest.approx(2.0)
    assert timeline.timing("gesture_001").start == pytest.approx(2.0)
    assert timeline.timing("expression_001").end == pytest.approx(4.0)


def test_sequential_speech_has_no_gap(blueprint: Blueprint) -> None:
    timeline = resolve_timeline(blueprint, {"speech_001": 1.5, "speech_002": 2.5})
    assert timeline.timing("speech_001").end == timeline.timing("speech_002").start


def test_actions_may_overlap(blueprint: Blueprint) -> None:
    timeline = resolve_timeline(blueprint, {"speech_001": 2.0, "speech_002": 2.0})
    expression = timeline.timing("expression_001")
    speech = timeline.timing("speech_001")
    assert expression.start == speech.start
    assert expression.end > speech.end


def test_looping_music_is_derived_from_events(blueprint: Blueprint) -> None:
    timeline = resolve_timeline(blueprint, {"speech_001": 2.0, "speech_002": 2.0})
    music = timeline.timing("music_001")
    assert not music.intrinsic
    assert music.start == 0
    assert music.end == pytest.approx(4.0)


def test_no_intrinsic_duration_is_an_error(blueprint: Blueprint) -> None:
    with pytest.raises(TimelineError):
        resolve_timeline(blueprint, {})


def test_unknown_duration_key_is_an_error(blueprint: Blueprint) -> None:
    with pytest.raises(TimelineError):
        resolve_timeline(blueprint, {"missing": 1.0})


@pytest.mark.parametrize("duration", [0.0, -1.0, float("nan"), float("inf")])
def test_invalid_durations_are_rejected(blueprint: Blueprint, duration: float) -> None:
    with pytest.raises(TimelineError):
        resolve_timeline(blueprint, {"speech_001": duration})


def test_event_times_are_exposed(blueprint: Blueprint) -> None:
    timeline = resolve_timeline(blueprint, {"speech_001": 1.0, "speech_002": 1.0})
    assert timeline.event_time("start") == 0
    assert timeline.event_time("speech_001.end") == pytest.approx(1.0)
    assert timeline.event_time("end") == pytest.approx(2.0)


def test_frames_are_rounded_from_seconds() -> None:
    assert seconds_to_frames(0.0, 24) == 0
    assert seconds_to_frames(0.5, 24) == 12
    assert seconds_to_frames(1.0 / 3.0, 30) == 10
    with pytest.raises(ValueError):
        seconds_to_frames(1.0, 0)


def test_timeline_json_is_stable(blueprint: Blueprint) -> None:
    timeline = resolve_timeline(blueprint, {"speech_001": 1.0, "speech_002": 1.0})
    data = timeline.to_dict()
    assert data["total_duration"] == 2.0
    assert data["total_frames"] == 60
    assert {action["id"] for action in data["actions"]} == set(timeline.timings)


def test_cyclic_blueprint_cannot_be_scheduled(blueprint_dict: dict) -> None:
    actions = blueprint_dict["entities"]["main_character"]["actions"]
    actions[0]["start"] = "speech_002.end"
    actions[1]["start"] = "speech_001.end"
    blueprint = Blueprint.model_validate(blueprint_dict)
    with pytest.raises(GraphError):
        resolve_timeline(blueprint, {"speech_001": 1.0, "speech_002": 1.0})
