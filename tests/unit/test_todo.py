from __future__ import annotations

from studio.todo import (
    add_task,
    compact,
    complete_task,
    parse_todo,
    render_todo,
    validate_todo,
)

TODO_TEXT = """# TODO

- [ ] 001 First task
  Result:

- [x] 002 Second task
  Result: Implemented and tested.

- [ ] 003 Third task
  Result:
"""


def test_parse_and_render_roundtrip() -> None:
    document = parse_todo(TODO_TEXT)
    assert [task.id for task in document.tasks] == [1, 2, 3]
    assert document.tasks[1].completed
    assert document.tasks[1].result == "Implemented and tested."
    assert parse_todo(render_todo(document)).tasks == document.tasks


def test_add_task_uses_next_identifier() -> None:
    document = parse_todo(TODO_TEXT)
    task = add_task(document, "Fourth task")
    assert task.id == 4
    assert document.next_id == 5
    assert validate_todo(document) == []


def test_complete_task_requires_result() -> None:
    document = parse_todo(TODO_TEXT)
    complete_task(document, 1, "Done.")
    assert document.tasks[0].completed
    assert document.tasks[0].result == "Done."
    try:
        complete_task(document, 3, "")
    except ValueError:
        pass
    else:
        raise AssertionError("empty result must be rejected")


def test_validation_reports_missing_result() -> None:
    document = parse_todo(TODO_TEXT)
    document.tasks[1].result = ""
    assert any("must have a result" in error for error in validate_todo(document))


def test_validation_reports_duplicate_and_order() -> None:
    document = parse_todo(TODO_TEXT)
    document.tasks[2].id = 2
    errors = validate_todo(document)
    assert any("unique" in error for error in errors)


def test_compaction_preserves_unfinished_tasks_and_ids() -> None:
    lines = ["# TODO", ""]
    for index in range(1, 61):
        lines.extend([f"- [x] {index:03d} Completed task {index}", f"  Result: Result {index}", ""])
    lines.extend(
        [
            "- [ ] 061 Unfinished task",
            "  Result:",
            "",
            "- [ ] 062 Another unfinished task",
            "  Result:",
            "",
        ]
    )
    document = parse_todo("\n".join(lines))
    changed = compact(document, threshold=50, keep_recent=10)
    assert changed
    assert [task.id for task in document.tasks] == list(range(51, 63))
    assert [task.id for task in document.tasks if not task.completed] == [61, 62]
    assert document.history_ids == list(range(1, 51))
    assert document.next_id == 63
    assert validate_todo(document) == []
    rendered = render_todo(document)
    assert "Compacted History" in rendered
    assert "- 001 —" in rendered
    assert "Result: Result 1" in rendered


def test_compaction_does_not_run_below_threshold() -> None:
    document = parse_todo(TODO_TEXT)
    assert not compact(document, threshold=50)
    assert len(document.tasks) == 3


def test_compaction_preserves_important_result_text() -> None:
    lines = ["# TODO", ""]
    for index in range(1, 61):
        result = "Decision: keep the event graph acyclic" if index == 7 else f"Result {index}"
        lines.extend([f"- [x] {index:03d} Task {index}", f"  Result: {result}", ""])
    document = parse_todo("\n".join(lines))
    compact(document, threshold=50, keep_recent=10)
    rendered = render_todo(document)
    assert "Decision: keep the event graph acyclic" in rendered
