from __future__ import annotations

from copy import deepcopy

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from blueprint.graph import EventGraph, GraphError
from blueprint.models import Blueprint
from tests.conftest import VALID_BLUEPRINT


def _blueprint(actions: list[dict]) -> Blueprint:
    data = deepcopy(VALID_BLUEPRINT)
    data["entities"] = {
        "main_character": {
            "kind": "character",
            "model": "char_model",
            "expressions": ["curious"],
            "actions": actions,
        }
    }
    data["scenes"] = {}
    return Blueprint.model_validate(data)


def test_action_order_contains_every_action(blueprint: Blueprint) -> None:
    graph = EventGraph.from_blueprint(blueprint)
    order = graph.action_order()
    assert set(order) == set(graph.actions)
    assert len(order) == len(graph.actions)


def test_shared_trigger_does_not_create_dependency(blueprint_dict: dict) -> None:
    blueprint_dict["entities"]["main_character"]["actions"][2]["start"] = "start"
    blueprint = Blueprint.model_validate(blueprint_dict)
    graph = EventGraph.from_blueprint(blueprint)
    deps = graph.dependencies("gesture_001")
    assert "speech_001" not in deps["blocked_by"]
    assert graph.find_cycle() is None


def test_cross_entity_dependency(blueprint: Blueprint) -> None:
    graph = EventGraph.from_blueprint(blueprint)
    assert graph.dependencies("overlay_001")["end_before"] == ["speech_001.end"]


def test_array_order_does_not_create_temporal_dependency(blueprint_dict: dict) -> None:
    original = Blueprint.model_validate(blueprint_dict)
    reversed_data = deepcopy(blueprint_dict)
    for entity in reversed_data["entities"].values():
        entity["actions"].reverse()
    reversed_blueprint = Blueprint.model_validate(reversed_data)
    original_graph = EventGraph.from_blueprint(original)
    reversed_graph = EventGraph.from_blueprint(reversed_blueprint)
    assert {
        action_id: original_graph.dependencies(action_id) for action_id in original_graph.actions
    } == {action_id: reversed_graph.dependencies(action_id) for action_id in reversed_graph.actions}
    assert original_graph.find_cycle() is None
    assert reversed_graph.find_cycle() is None


def test_overlapping_actions_are_allowed(blueprint: Blueprint) -> None:
    graph = EventGraph.from_blueprint(blueprint)
    edges = {(edge.source, edge.target) for edge in graph.edges}
    assert ("expression_001.start", "gesture_001.start") not in edges
    assert ("gesture_001.start", "expression_001.start") not in edges


def test_cycle_is_reported_with_path(blueprint_dict: dict) -> None:
    actions = blueprint_dict["entities"]["main_character"]["actions"]
    actions[0]["start"] = "speech_002.end"
    actions[1]["start"] = "speech_001.end"
    graph = EventGraph.from_blueprint(Blueprint.model_validate(blueprint_dict))
    cycle = graph.find_cycle()
    assert cycle is not None
    assert cycle[0] == cycle[-1]
    with pytest.raises(GraphError):
        graph.topological_order()


def test_graph_json_is_deterministic(blueprint: Blueprint) -> None:
    graph = EventGraph.from_blueprint(blueprint)
    first = graph.to_dict()
    second = graph.to_dict()
    assert first == second
    assert first["order"] == second["order"]
    assert first["levels"]


def test_mermaid_and_dot_output(blueprint: Blueprint) -> None:
    graph = EventGraph.from_blueprint(blueprint)
    assert graph.mermaid().startswith("flowchart TD")
    assert graph.dot().startswith("digraph blueprint")


@settings(max_examples=60, deadline=None)
@given(
    action_count=st.integers(min_value=1, max_value=10),
    raw_starts=st.lists(st.integers(min_value=0, max_value=30), min_size=10, max_size=10),
)
def test_generated_acyclic_graphs_always_resolve(
    action_count: int,
    raw_starts: list[int],
) -> None:
    actions: list[dict] = []
    known = ["start"]
    for index in range(action_count):
        action_id = f"a{index}"
        start = known[raw_starts[index] % len(known)]
        actions.append(
            {
                "id": action_id,
                "type": "speech",
                "start": start,
                "end": "end",
                "data": {"text": f"line {index}"},
            }
        )
        known.extend([f"{action_id}.start", f"{action_id}.end"])
    graph = EventGraph.from_blueprint(_blueprint(actions))
    assert graph.find_cycle() is None
    order = graph.topological_order()
    assert len(order) == 2 + 2 * action_count
    assert len(graph.action_order()) == action_count


def test_mutual_end_start_is_a_cycle() -> None:
    actions = [
        {
            "id": "a",
            "type": "speech",
            "start": "b.end",
            "end": "end",
            "data": {"text": "a"},
        },
        {
            "id": "b",
            "type": "speech",
            "start": "a.end",
            "end": "end",
            "data": {"text": "b"},
        },
    ]
    graph = EventGraph.from_blueprint(_blueprint(actions))
    assert graph.find_cycle() is not None


@settings(max_examples=40, deadline=None)
@given(action_count=st.integers(min_value=2, max_value=8))
def test_generated_cyclic_graphs_are_rejected(action_count: int) -> None:
    actions = []
    for index in range(action_count):
        next_index = (index + 1) % action_count
        actions.append(
            {
                "id": f"a{index}",
                "type": "speech",
                "start": f"a{next_index}.end",
                "end": "end",
                "data": {"text": f"line {index}"},
            }
        )
    graph = EventGraph.from_blueprint(_blueprint(actions))
    cycle = graph.find_cycle()
    assert cycle is not None
    with pytest.raises(GraphError):
        graph.topological_order()
