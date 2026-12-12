"""Execution-time timeline resolution.

The Blueprint contains no absolute times.  A timeline is resolved only when
real media durations are known.  Start references are exact event times; end
references are upper bounds.  Actions without an intrinsic media duration
(gestures, expressions, camera, backgrounds, text overlays) occupy the interval
between their start and end events.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from blueprint.graph import EventGraph
from blueprint.models import Blueprint


class TimelineError(ValueError):
    """Raised when durations make the event constraints unsatisfiable."""


class _UnionFind:
    def __init__(self, items: Iterable[str]) -> None:
        self.parent = {item: item for item in items}
        self.rank = {item: 0 for item in items}

    def find(self, item: str) -> str:
        parent = self.parent[item]
        if parent != item:
            self.parent[item] = self.find(parent)
        return self.parent[item]

    def union(self, left: str, right: str) -> None:
        root_left = self.find(left)
        root_right = self.find(right)
        if root_left == root_right:
            return
        if self.rank[root_left] < self.rank[root_right]:
            root_left, root_right = root_right, root_left
        self.parent[root_right] = root_left
        if self.rank[root_left] == self.rank[root_right]:
            self.rank[root_left] += 1


@dataclass(frozen=True)
class ActionTiming:
    action_id: str
    entity_id: str
    action_type: str
    start_event: str
    end_event: str
    start: float
    end: float
    intrinsic: bool

    @property
    def duration(self) -> float:
        return self.end - self.start

    def to_dict(self, fps: int) -> dict[str, Any]:
        return {
            "id": self.action_id,
            "entity": self.entity_id,
            "type": self.action_type,
            "start_event": self.start_event,
            "end_event": self.end_event,
            "start": round(self.start, 6),
            "end": round(self.end, 6),
            "duration": round(self.duration, 6),
            "intrinsic_duration": self.intrinsic,
            "start_frame": seconds_to_frames(self.start, fps),
            "end_frame": seconds_to_frames(self.end, fps),
        }


@dataclass
class TimelineResult:
    timings: dict[str, ActionTiming]
    event_times: dict[str, float]
    total_duration: float
    fps: int
    character_fps: int
    order: list[str] = field(default_factory=list)

    def timing(self, action_id: str) -> ActionTiming:
        try:
            return self.timings[action_id]
        except KeyError as exc:
            raise TimelineError(f"unknown action id '{action_id}'") from exc

    def event_time(self, event: str) -> float:
        try:
            return self.event_times[event]
        except KeyError as exc:
            raise TimelineError(f"unknown event '{event}'") from exc

    def to_dict(self) -> dict[str, Any]:
        return {
            "fps": self.fps,
            "character_fps": self.character_fps,
            "total_duration": round(self.total_duration, 6),
            "total_frames": seconds_to_frames(self.total_duration, self.fps),
            "events": {event: round(time, 6) for event, time in sorted(self.event_times.items())},
            "actions": [
                self.timings[action_id].to_dict(self.fps)
                for action_id in self.order
                if action_id in self.timings
            ],
        }


def seconds_to_frames(seconds: float, fps: int) -> int:
    if fps <= 0:
        raise ValueError("fps must be positive")
    return round(seconds * fps)


def resolve_timeline(
    blueprint: Blueprint,
    durations: Mapping[str, float],
) -> TimelineResult:
    """Resolve event times using intrinsic media durations.

    ``durations`` maps action IDs to positive durations in seconds.  Actions not
    present are derived from their start and end events.  Callers should omit
    looping actions and actions without intrinsic media.
    """

    graph = EventGraph.from_blueprint(blueprint)
    graph.topological_order()

    for action_id, duration in durations.items():
        if action_id not in graph.actions:
            raise TimelineError(f"duration supplied for unknown action '{action_id}'")
        if not math.isfinite(duration) or duration <= 0:
            raise TimelineError(
                f"duration for action '{action_id}' must be a positive finite number"
            )

    events = set(graph.nodes)
    uf = _UnionFind(events)

    for action_id, location in graph.actions.items():
        action = location.action
        uf.union(f"{action_id}.start", action.start)
        if action_id not in durations:
            uf.union(f"{action_id}.end", action.end)

    adjacency: dict[str, list[tuple[str, float]]] = {event: [] for event in events}
    indegree: dict[str, int] = {event: 0 for event in events}

    def add_edge(source: str, target: str, weight: float) -> None:
        source_root = uf.find(source)
        target_root = uf.find(target)
        if source_root == target_root:
            if weight > 0:
                raise TimelineError(
                    "positive-duration action collapsed onto a single event; "
                    "check for an impossible start/end relationship"
                )
            return
        adjacency[source_root].append((target_root, weight))
        indegree[target_root] += 1

    for action_id, location in graph.actions.items():
        action = location.action
        if action_id in durations:
            add_edge(f"{action_id}.start", f"{action_id}.end", durations[action_id])
        add_edge(f"{action_id}.end", action.end, 0.0)
        add_edge(f"{action_id}.end", "end", 0.0)

    roots = {uf.find(event) for event in events}
    root_indegree = {root: 0 for root in roots}
    for source in adjacency:
        for target, _ in adjacency[source]:
            root_indegree[target] = root_indegree.get(target, 0) + 1

    ready = [root for root, degree in root_indegree.items() if degree == 0]
    order: list[str] = []
    while ready:
        root = ready.pop()
        order.append(root)
        for target, _ in adjacency[root]:
            root_indegree[target] -= 1
            if root_indegree[target] == 0:
                ready.append(target)
    if len(order) != len(roots):
        raise TimelineError(
            "duration constraints contain a cycle; the event graph is not schedulable"
        )

    distance: dict[str, float] = {root: 0.0 for root in roots}
    for root in order:
        for target, weight in adjacency[root]:
            candidate = distance[root] + weight
            if candidate > distance[target]:
                distance[target] = candidate

    event_times = {event: distance[uf.find(event)] for event in events}
    total = distance[uf.find("end")]
    if total <= 0:
        raise TimelineError(
            "the project has no positive intrinsic duration; provide speech, music, "
            "sound-effect, or video-insert media durations"
        )

    timings: dict[str, ActionTiming] = {}
    for action_id, location in graph.actions.items():
        action = location.action
        start = event_times[f"{action_id}.start"]
        if action_id in durations:
            end = start + durations[action_id]
            bound = event_times[action.end]
            if end > bound + 1e-6:
                raise TimelineError(
                    f"action '{action_id}' ends at {end:.3f}s but its end event "
                    f"'{action.end}' is constrained to {bound:.3f}s"
                )
            if end > total + 1e-6:
                raise TimelineError(f"action '{action_id}' extends past project end")
        else:
            end = event_times[f"{action_id}.end"]
        if end < start - 1e-6:
            raise TimelineError(
                f"action '{action_id}' ends before it starts ({start:.3f}s -> {end:.3f}s)"
            )
        timings[action_id] = ActionTiming(
            action_id=action_id,
            entity_id=location.entity_id,
            action_type=action.type,
            start_event=action.start,
            end_event=action.end,
            start=start,
            end=end,
            intrinsic=action_id in durations,
        )

    return TimelineResult(
        timings=timings,
        event_times=event_times,
        total_duration=total,
        fps=blueprint.project.output.fps,
        character_fps=blueprint.project.output.character_fps,
        order=graph.action_order(),
    )
