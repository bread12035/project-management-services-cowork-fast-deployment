---
name: pm-crud
description: Add, change, push back and delete tasks, and apply pm-changes JSON or short commands like "T-106 -> doing". Use when JSON changes are pasted or a task must change.
---

# pm-crud: tasks and batches

## Flow
1. The user pastes `pm-changes/1` JSON (usually from the view basket) or a short command ("T-105 delay 3 days").
2. Short commands: `crud.py parse "..."` turns them into ops; apply after checking.
3. Run `--dry-run` first (shows what would change, writes nothing), then the real `apply-batch`.
4. Report: what actually changed, **skipped conflicts**, and `agent_todo` (work the R-type ops leave for you).

> Rule: **every write goes through `ops.apply_batch`** (the scripts are single-op wrappers). Never run INSERT / UPDATE / DELETE against `project_A.db` directly.

## Commands
```
python pm/skills/pm-crud/scripts/crud.py apply-batch [--file F | stdin] [--dry-run] [--on-conflict skip|warn|abort] [--actor NAME]
python pm/skills/pm-crud/scripts/crud.py parse "T-105 delay 3 days"
python pm/skills/pm-crud/scripts/crud.py list [--status doing] [--stage Build] [--json]
python pm/skills/pm-crud/scripts/crud.py show T-106
python pm/skills/pm-crud/scripts/crud.py task add|set|shift|remove ...    dep add|remove TASK AFTER
python pm/skills/pm-crud/scripts/crud.py export-items --to code --task T-105 --kinds spec,features,tasks,decisions --out FILE
```
Exit codes: 0 ok, 1 validation failure (nothing written), 2 system error.

## Rules
- **Atomic batches**: if one op fails validation, nothing is written; the error names the op number.
- **Idempotent**: the same `batch_id` pasted again gives `already_applied` and changes nothing.
- **Conflicts**: `task.set` may carry `expect` (the old values the page showed). If the database differs, the default is `skip` (skip that op and report it); `warn` applies anyway with a warning; `abort` stops the whole batch. A board drag-and-drop arrives as a `task.set` with `expect`.
- **Cascading push-back**: `task.shift` cascades to following tasks along the prerequisite links by default; `cascaded` in the result lists them.
- **Delete** needs `confirm: true`; the text shortcut "remove T-x" only parses into a request that needs confirmation, so ask the user first.
- **R-type ops** (`spec.expand`, `view.refresh`, `report.refresh`, `handoff.commit`, `request.design`, `request.review`, `arch.design`, `arch.reassess`, `arch.redraw`) leave the database unchanged; the `agent_todo` in the result is the work for the agent.

See `references/ops-reference.md` (fields of every op) and `references/command-grammar.md` (text shortcuts).
