# Schema summary (v3)

| Table | Purpose | Notes |
|---|---|---|
| `meta` | `rev`, `schema_version` (=3), `project_name`, `sample` | `rev` only goes up on a real change |
| `tasks` | Tasks | `T-<number>`; stage: Requirements / Design / Build / Refactor / Test / Verify; status: backlog / todo / doing / review / done |
| `task_deps` | Task prerequisites | no self-dependency, no cycles; a shift cascades along this table |
| `specs` | Spec files | `version` and `hash` are updated by `spec.sync` and by request ops; kind: plan / openspec / request / design / other |
| `features` | **Feature Map** nodes | `parent_id` hierarchy (epic > feature > sub-feature); ids look like `F1`, `F1-3`, `F1-2-1` |
| `feature_deps` | Feature build-order dependencies | no cycles |
| `feature_tasks` | Feature ↔ task links | a feature's progress is rolled up from its tasks |
| `requests` | Request & Design workspaces | `status`: intake → clarifying → spec → review → done; holds the agent-written `spec_body` |
| `request_sources` | Pasted URDs and conversations | each one is backed up as a file under `specs/requests/<id>/backup/` |
| `request_questions` | Grill-me Q&A | backed up as `grill.md` |
| `request_items` | Goals / decisions / open questions | feed the spec and the handoff |
| `request_proposals` | Features a request proposes | accepted ones become features when the request finishes |
| `request_skills` | Skill per role (clarify / design / review) | defaults come from `pm/config.json` |
| `doc_reviews`, `review_findings` | Doc-review runs and their findings | report is also written to `reviews/review-<n>.md` |
| `design_advice` | Design advice drafts | `approved=1` means adopted; may link to a request |
| `arch_*`, `infra_*` | Architecture diagrams, assessments, infra reference, pending updates | agent-drawn; assessments have a `stale` flag; `arch_assets.selected` marks the chosen drawing / design skill |
| `events` | One row per real change | only written when something actually changed |
| `applied_batches` | Applied `batch_id`s | re-pasting a batch reports `already_applied` |

Full SQL: `../assets/schema.sql`. A v2 database cannot be migrated in place; rebuild with `init_db.py --force`.
