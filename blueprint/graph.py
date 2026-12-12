"""Event dependency graph for a Blueprint.

Only two reserved events exist: ``start`` and ``end``.  Every action exposes
``<action_id>.start`` and ``<action_id>.end``.  Actions are nodes in the graph
through those events; array order is never a temporal dependency.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

from blueprint.models import Action, Blueprint


class GraphError(ValueError):
    """Raised when the event graph cannot be built or contains a cycle."""

    def __init__(self, message: str, cycle: list[str] | None = None) -> None:
        super().__init__(message)
        self.cycle = cycle or []


@dataclass(frozen=True)
class ActionLocation:
    action_id: str
    entity_id: str
    action: Action
    declaration_index: int


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    kind: Literal["start_ref", "duration", "end_ref", "project_end"]
    action_id: str | None = None
    weight: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "target": self.target,
            "kind": self.kind,
            "action": self.action_id,
        }


@dataclass
class EventGraph:
    actions: dict[str, ActionLocation] = field(default_factory=dict)
    nodes: list[str] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    _node_index: dict[str, int] = field(default_factory=dict)

    @classmethod
    def from_blueprint(cls, blueprint: Blueprint) -> EventGraph:
        graph = cls()
        graph._add_node("start")
        graph._add_node("end")

        for entity_id, entity in blueprint.entities.items():
            for action in entity.actions:
                if action.id in graph.actions:
                    other = graph.actions[action.id]
                    raise GraphError(
                        f"duplicate action id '{action.id}' in entities "
                        f"'{other.entity_id}' and '{entity_id}'"
                    )
                graph.actions[action.id] = ActionLocation(
                    action_id=action.id,
                    entity_id=entity_id,
                    action=action,
                    declaration_index=len(graph.actions),
                )
                graph._add_node(f"{action.id}.start")
                graph._add_node(f"{action.id}.end")

        for location in graph.actions.values():
            action = location.action
            graph._add_edge(Edge(action.start, f"{action.id}.start", "start_ref", action.id))
            graph._add_edge(
                Edge(f"{action.id}.start", f"{action.id}.end", "duration", action.id, 1.0)
            )
            graph._add_edge(Edge(f"{action.id}.end", action.end, "end_ref", action.id))
            graph._add_edge(Edge(f"{action.id}.end", "end", "project_end", action.id))

        return graph

    def _add_node(self, name: str) -> None:
        if name not in self._node_index:
            self._node_index[name] = len(self.nodes)
            self.nodes.append(name)

    def _add_edge(self, edge: Edge) -> None:
        if edge.source not in self._node_index:
            raise GraphError(f"edge references unknown event '{edge.source}'")
        if edge.target not in self._node_index:
            raise GraphError(f"edge references unknown event '{edge.target}'")
        self.edges.append(edge)

    def known_events(self) -> set[str]:
        return set(self.nodes)

    def find_cycle(self) -> list[str] | None:
        """Return a concrete cycle path, or ``None`` for a DAG."""

        adjacency: dict[str, list[str]] = {node: [] for node in self.nodes}
        for edge in self.edges:
            adjacency[edge.source].append(edge.target)

        state: dict[str, int] = {node: 0 for node in self.nodes}
        stack: list[str] = []
        stack_index: dict[str, int] = {}

        def visit(node: str) -> list[str] | None:
            state[node] = 1
            stack_index[node] = len(stack)
            stack.append(node)
            for neighbour in adjacency[node]:
                if state[neighbour] == 1:
                    start = stack_index[neighbour]
                    return [*stack[start:], neighbour]
                if state[neighbour] == 0:
                    found = visit(neighbour)
                    if found is not None:
                        return found
            stack.pop()
            stack_index.pop(node)
            state[node] = 2
            return None

        for node in self.nodes:
            if state[node] == 0:
                found = visit(node)
                if found is not None:
                    return found
        return None

    def topological_order(self) -> list[str]:
        cycle = self.find_cycle()
        if cycle is not None:
            raise GraphError("event dependency cycle: " + " -> ".join(cycle), cycle)

        indegree = {node: 0 for node in self.nodes}
        adjacency: dict[str, list[str]] = {node: [] for node in self.nodes}
        for edge in self.edges:
            adjacency[edge.source].append(edge.target)
            indegree[edge.target] += 1

        heap: list[tuple[int, str]] = [
            (self._node_index[node], node) for node, degree in indegree.items() if degree == 0
        ]
        heapq.heapify(heap)
        order: list[str] = []
        while heap:
            _, node = heapq.heappop(heap)
            order.append(node)
            for neighbour in adjacency[node]:
                indegree[neighbour] -= 1
                if indegree[neighbour] == 0:
                    heapq.heappush(heap, (self._node_index[neighbour], neighbour))
        if len(order) != len(self.nodes):
            cycle = self.find_cycle()
            raise GraphError(
                "event dependency cycle: " + " -> ".join(cycle or []),
                cycle,
            )
        return order

    def action_order(self) -> list[str]:
        """Actions ordered by the topological position of their start events.

        Actions that share a start event keep declaration order.  This ordering
        is a deterministic execution order; it does not add constraints.
        """

        order = self.topological_order()
        position = {node: index for index, node in enumerate(order)}
        return sorted(
            self.actions,
            key=lambda action_id: (
                position[f"{action_id}.start"],
                self.actions[action_id].declaration_index,
            ),
        )

    def execution_levels(self) -> list[list[str]]:
        """Group actions by topological level of their start event."""

        order = self.topological_order()
        level: dict[str, int] = {}
        for node in order:
            level[node] = 0
        for edge in self.edges:
            level[edge.target] = max(level[edge.target], level[edge.source] + 1)

        grouped: dict[int, list[str]] = {}
        for action_id in self.action_order():
            grouped.setdefault(level[f"{action_id}.start"], []).append(action_id)
        return [grouped[key] for key in sorted(grouped)]

    def dependencies(self, action_id: str) -> dict[str, list[str]]:
        location = self.actions[action_id]
        start_after: list[str] = []
        if location.action.start != "start":
            start_after.append(location.action.start)
        end_before: list[str] = []
        if location.action.end != "end":
            end_before.append(location.action.end)
        blocked_by: list[str] = []
        for event in start_after:
            if event.endswith(".end"):
                blocked_by.append(event[: -len(".end")])
            elif event.endswith(".start"):
                blocked_by.append(event[: -len(".start")])
        return {
            "start_after": start_after,
            "end_before": end_before,
            "blocked_by": sorted(set(blocked_by)),
        }

    def to_dict(self) -> dict[str, Any]:
        order = self.action_order()
        return {
            "project_id": None,
            "events": self.nodes,
            "actions": [
                {
                    "id": action_id,
                    "entity": self.actions[action_id].entity_id,
                    "type": self.actions[action_id].action.type,
                    "start": self.actions[action_id].action.start,
                    "end": self.actions[action_id].action.end,
                    **self.dependencies(action_id),
                }
                for action_id in order
            ],
            "order": order,
            "levels": self.execution_levels(),
            "edges": [edge.to_dict() for edge in self.edges],
        }

    def mermaid(self) -> str:
        lines = ["flowchart TD"]
        labels = {node: node for node in self.nodes}
        for node in self.nodes:
            lines.append(f'    "{node}"["{labels[node]}"]')
        for edge in self.edges:
            if edge.kind == "duration":
                lines.append(f'    "{edge.source}" -->|"action"| "{edge.target}"')
            else:
                lines.append(f'    "{edge.source}" --> "{edge.target}"')
        return "\n".join(lines) + "\n"

    def dot(self) -> str:
        lines = ["digraph blueprint {", "  rankdir=LR;"]
        for node in self.nodes:
            lines.append(f'  "{node}";')
        for edge in self.edges:
            lines.append(f'  "{edge.source}" -> "{edge.target}";')
        lines.append("}")
        return "\n".join(lines) + "\n"


def action_locations(blueprint: Blueprint) -> Iterable[ActionLocation]:
    for entity_id, entity in blueprint.entities.items():
        for action in entity.actions:
            yield ActionLocation(
                action_id=action.id,
                entity_id=entity_id,
                action=action,
                declaration_index=0,
            )
