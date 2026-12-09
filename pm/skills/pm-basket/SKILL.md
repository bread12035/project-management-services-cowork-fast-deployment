---
name: pm-basket
description: Handle change JSON the user copied from the view: format, conflicts, repeated pastes. Use when pm-changes is pasted or the basket is mentioned.
---

# pm-basket: the change basket

Edits made on the page are never written directly. They go into the "basket", which produces a `pm-changes/1` JSON that the user copies and pastes to you. Dragging a card on the Board is such an edit too.

## When something is pasted
1. Extract the JSON (surrounding text or a code fence is fine).
2. `crud.py apply-batch --dry-run` first, to see what would change.
3. If fine, apply for real and report: what changed, skipped conflicts, `agent_todo`.
4. The same `batch_id` pasted again: report `already_applied` and do nothing. The basket the user sees empties itself after the next view rebuild (it detects the applied batch).
5. R-type ops (`request.design`, `request.review`, `arch.design`, ...) leave work in `agent_todo`: do it, then rebuild the view and republish the artifact.

## Format
```json
{"format": "pm-changes/1", "batch_id": "B-20261207-175020-od9t", "base_rev": 0,
 "note": "built from the view basket", "on_conflict": "skip",
 "ops": [{"op": "task.shift", "id": "T-105", "days": 3},
         {"op": "task.set", "id": "T-106", "status": "doing", "expect": {"status": "todo"}}]}
```
- `base_rev` is the version of the snapshot on screen. If the database is already newer, only the ops whose `expect` no longer matches are skipped; the rest apply normally.
- `on_conflict`: `skip` (default) / `warn` / `abort`; the command-line `--on-conflict` wins.

## Basket merge rules (page side)
Several `task.set` on one task merge into one (the earliest seen old value is kept as `expect`); a board drag followed by another drag leaves one `task.set`, and dragging back to the saved value removes the field; `task.shift` days add up (zero removes it); `dep.add` and `dep.remove`, `feature.dep.add` and `feature.dep.remove` cancel each other; `asset.select` keeps one drawing skill and one system-design skill (the later choice wins, references toggle by id); any other op on the same target is replaced by the later one.

## Telling the user about a conflict
List the skipped items: "T-106's status was changed to doing after you opened the page (you saw todo), so it was not applied. Overwrite with your value?" To overwrite, regenerate the op without `expect`.

Details: `references/basket-format.md`.
