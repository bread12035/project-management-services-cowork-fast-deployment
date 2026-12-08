# Expanding sub-tasks

1. Read `specs/openspec/<id>/spec.md` and list steps that can be accepted on their own (1 to 5 working days each).
2. For each step choose a `stage` (Requirements / Design / Build / Refactor / Test / Verify) and the working days; the order = the prerequisite links.
3. Write `expand-draft.json`: `{"spec": "...", "parent_task": "T-107", "note": "...", "steps": [{"title": "...", "stage": "Refactor", "workdays": 2}]}`.
4. Show it to the user; after approval write it with the batch op `task.add` (`parent_id`, `spec_id`, `note: "estimated N working days"`), plus `dep.add` where needed.
5. Do not schedule dates yourself; adjust dates with `task.shift` / `task.set` after approval.
