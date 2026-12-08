---
name: pm-feature
description: Manage the Feature Map: features nested under parents, build-order dependencies, links to tasks, roll-up progress and blockers. Use for "add a feature", "what blocks F2", "build order", "link T-105 to F1-2".
---

# pm-feature: the Feature Map

The Feature Map starts from **what the product does**. A feature has a parent (epic > feature > sub-feature, ids like `F1`, `F1-3`, `F1-2-1`), can need other features (**build this first**; cycles are rejected), and is linked to tasks. Progress rolls up from the linked tasks (a parent also counts its sub-features); a feature is **blocked** while a feature it needs is not done. Layers show the build order.

## Commands
```
python pm/skills/pm-feature/scripts/feature.py show [--json]       outline with progress and blockers
python pm/skills/pm-feature/scripts/feature.py order               build order (layers)
python pm/skills/pm-feature/scripts/feature.py add --title T [--parent F1] [--summary S] [--status todo] [--needs F1-1,F1-2] [--request REQ-1] [--tasks T-101,T-102]
python pm/skills/pm-feature/scripts/feature.py set F1-3 [--title T] [--summary S] [--status doing] [--parent P|none] [--spec-id S]
python pm/skills/pm-feature/scripts/feature.py needs F1-3 F1-1 | unneeds F1-3 F1-1
python pm/skills/pm-feature/scripts/feature.py tasks F1-3 [--add T-1,T-2] [--remove T-3]
python pm/skills/pm-feature/scripts/feature.py remove F1-3 --confirm
```

## Rules
- Features normally arrive from **Request & Design**: accepted proposals become features on `request.finish`. Add by hand only for something outside a request.
- Status: `todo`, `draft` (written by a request, not built), `doing`, `review`, `done`.
- Removing needs `--confirm` and is refused while sub-features or dependents exist.
- Moving a feature under its own descendant is rejected.
- Handoff of a feature (`handoff.commit` with the feature scenario) packs the Feature Map slice, its spec and its tasks; see pm-handoff.
- The history of feature changes comes from the event log (`feature_events` in the view data); there is no separate version graph.
