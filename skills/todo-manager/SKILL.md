---
name: todo-manager
description: Maintain the project TODO.md checklist with sequential IDs, verified results, visible unfinished work, and periodic compaction. Use throughout production.
---

# TODO Manager

`TODO.md` is the project's execution checklist. It is not a second production
plan; it tracks concrete, small, actionable tasks.

## Required format

```markdown
# TODO

- [ ] 001 Task title
  Result:

- [x] 002 Completed task title
  Result: Short, factual outcome.

- [ ] 003 Next task title
  Result:
```

## Rules

1. Every task has a unique sequential identifier (`001`, `002`, ...).
2. Every completed task has a short result.
3. Unfinished tasks remain visible; never delete them to make the file look tidy.
4. Tasks must be small and actionable.
5. Do not create duplicate tasks.
6. Do not mark a task complete until the work is performed and verified.
7. If a task is blocked, keep it open and state the blocker in the result or a
   detail line.
8. When a task becomes irrelevant, mark it complete with a result such as
   `Result: Not applicable — Applio conversion disabled.` rather than deleting
   its identifier.
9. Keep important decisions in the result, not only in chat history.

## Workflow

Before starting work:

1. Read `TODO.md`.
2. Add tasks for the next concrete units of work.
3. Run the relevant command or edit.
4. Verify the outcome (tests, validation, ffprobe, output existence).
5. Mark the task complete and write the result.
6. Add follow-up tasks if the work revealed new dependencies.

## Compaction

After roughly 50 newly completed tasks, compact old completed history:

- Preserve every unfinished task.
- Preserve task identifiers.
- Preserve important decisions and implementation outcomes.
- Replace verbose completed descriptions with a concise summary.
- Continue numbering from the latest identifier.
- Keep the file readable.

A helper library exists at `studio/todo.py`:

```bash
uv run python - <<'PY'
from pathlib import Path
from studio.todo import parse_todo, compact, render_todo

path = Path("TODO.md")
document = parse_todo(path.read_text())
compact(document, threshold=50, keep_recent=10)
path.write_text(render_todo(document))
PY
```

The compactor moves the oldest completed tasks into a `## Compacted History`
section as one line per task, preserving IDs and short results. Recent completed
tasks and all unfinished tasks remain in the main list.

There is intentionally no separate TODO CLI application.

## Examples

Good:

```markdown
- [x] 014 Validate the Blueprint after adding the gesture
  Result: `blueprint validate` passes; gesture starts at speech_002.start.
```

Bad:

```markdown
- [x] 014 Did stuff
  Result: done
```

Bad:

```markdown
- [ ] 014 Validate the Blueprint
- [ ] 014 Validate the Blueprint again
```

## Completion check

Before delivery, verify:

- All completed tasks have results.
- No task was marked complete without evidence.
- Remaining tasks are genuinely unfinished or explicitly not applicable.
- Numbering is sequential and unique.
