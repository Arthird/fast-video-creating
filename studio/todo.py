"""Parser, validator, and compactor for the project TODO.md checklist.

This is a library used by tests and by the TODO Manager Skill.  It is
intentionally not a separate CLI application.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import pairwise

_TASK = re.compile(r"^- \[( |x|X)\] (\d{3,}) (.+)$")
_RESULT = re.compile(r"^\s+Result:\s*(.*)$")
_HISTORY = re.compile(r"^- (\d{3,}) — (.+?) — Result: (.*)$")


@dataclass
class TodoTask:
    id: int
    title: str
    completed: bool = False
    result: str = ""
    details: list[str] = field(default_factory=list)


@dataclass
class TodoDocument:
    preamble: list[str] = field(default_factory=list)
    tasks: list[TodoTask] = field(default_factory=list)
    trailing: list[str] = field(default_factory=list)
    history_ids: list[int] = field(default_factory=list)

    @property
    def next_id(self) -> int:
        ids = [task.id for task in self.tasks] + self.history_ids
        return (max(ids) if ids else 0) + 1


def parse_todo(text: str) -> TodoDocument:
    document = TodoDocument()
    lines = text.splitlines()
    index = 0
    in_tasks = False
    current: TodoTask | None = None
    trailing_started = False

    while index < len(lines):
        line = lines[index]
        match = _TASK.match(line)
        if match and not trailing_started:
            in_tasks = True
            current = TodoTask(
                id=int(match.group(2)),
                title=match.group(3).strip(),
                completed=match.group(1).lower() == "x",
            )
            document.tasks.append(current)
            index += 1
            continue

        if line.startswith("## ") and in_tasks:
            trailing_started = True
            current = None
            document.trailing.append(line)
            index += 1
            continue

        if trailing_started:
            document.trailing.append(line)
            history = _HISTORY.match(line)
            if history:
                document.history_ids.append(int(history.group(1)))
            index += 1
            continue

        if current is not None:
            result_match = _RESULT.match(line)
            if result_match:
                current.result = result_match.group(1).strip()
                index += 1
                continue
            if line.startswith((" ", "\t")) and line.strip():
                current.details.append(line.rstrip())
                index += 1
                continue
            if not line.strip():
                index += 1
                continue
            current = None

        if not in_tasks:
            document.preamble.append(line)
        else:
            document.trailing.append(line)
        index += 1

    return document


def render_todo(document: TodoDocument) -> str:
    lines = list(document.preamble)
    if lines and lines[-1].strip():
        lines.append("")
    for task in document.tasks:
        marker = "x" if task.completed else " "
        lines.append(f"- [{marker}] {task.id:03d} {task.title}")
        lines.append(f"  Result: {task.result}")
        for detail in task.details:
            lines.append(detail)
        lines.append("")
    if document.trailing:
        while lines and not lines[-1].strip():
            lines.pop()
        lines.append("")
        lines.extend(document.trailing)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines) + "\n"


def validate_todo(document: TodoDocument) -> list[str]:
    errors: list[str] = []
    ids = [task.id for task in document.tasks]
    all_ids = ids + document.history_ids
    if len(all_ids) != len(set(all_ids)):
        errors.append("task identifiers must be unique")
    if ids != sorted(ids):
        errors.append("tasks must be ordered by increasing identifier")
    sequential = sorted(all_ids)
    if len(sequential) > 1:
        gaps = [(left, right) for left, right in pairwise(sequential) if right != left + 1]
        if gaps:
            errors.append(
                "task identifiers must be sequential; gaps: "
                + ", ".join(f"{left}->{right}" for left, right in gaps)
            )
    for task in document.tasks:
        if task.completed and not task.result.strip():
            errors.append(f"completed task {task.id:03d} must have a result")
        if not task.title.strip():
            errors.append(f"task {task.id:03d} must have a title")
    return errors


def add_task(document: TodoDocument, title: str) -> TodoTask:
    title = title.strip()
    if not title:
        raise ValueError("task title must not be empty")
    task = TodoTask(id=document.next_id, title=title)
    document.tasks.append(task)
    return task


def complete_task(document: TodoDocument, task_id: int, result: str) -> TodoTask:
    result = result.strip()
    if not result:
        raise ValueError("a completed task requires a short result")
    for task in document.tasks:
        if task.id == task_id:
            task.completed = True
            task.result = result
            return task
    raise KeyError(f"task {task_id} not found")


def compact(document: TodoDocument, *, threshold: int = 50, keep_recent: int = 10) -> bool:
    """Compact old completed tasks, preserving IDs, unfinished work, and results.

    Returns ``True`` when the document changed.
    """

    completed = [task for task in document.tasks if task.completed]
    if len(completed) <= threshold:
        return False

    compact_count = max(0, len(completed) - keep_recent)
    if compact_count == 0:
        return False
    to_compact = completed[:compact_count]
    compact_ids = {task.id for task in to_compact}
    if not compact_ids:
        return False

    history_lines: list[str] = []
    for task in to_compact:
        title = _shorten(task.title, 120)
        result = _shorten(task.result, 240)
        history_lines.append(f"- {task.id:03d} — {title} — Result: {result}")
        document.history_ids.append(task.id)

    document.tasks = [task for task in document.tasks if task.id not in compact_ids]

    heading = "## Compacted History"
    if heading in document.trailing:
        position = document.trailing.index(heading) + 1
        document.trailing[position:position] = history_lines
    else:
        if document.trailing and document.trailing[-1].strip():
            document.trailing.append("")
        document.trailing.extend([heading, "", *history_lines])

    document.history_ids = sorted(set(document.history_ids))
    return True


def _shorten(value: str, limit: int) -> str:
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "…"
