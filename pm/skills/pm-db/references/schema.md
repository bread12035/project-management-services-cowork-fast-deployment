# Schema summary (v6)

| Table | Purpose | Notes |
|---|---|---|
| `meta` | `rev`, `schema_version` (=4), `project_name`, `sample` | `rev` only goes up on a real change |
| `tasks` | Tasks | `T-<number>`; stage: Requirements / Design / Build / Refactor / Test / Verify; status: backlog / todo / doing / review / done |
| `task_deps` | Task prerequisites | no self-dependency, no cycles; a shift cascades along this table |
| `specs` | Spec files | `version` and `hash` are updated by `spec.sync` and by the factory approve op; kind: plan / openspec / design / other |
| `features` | **Feature Map** nodes | `parent_id` hierarchy (epic > feature > sub-feature); ids look like `F1`, `F1-3`, `F1-2-1` |
| `feature_deps` | Feature build-order dependencies | no cycles |
| `feature_tasks` | Feature ↔ task links | a feature's progress is rolled up from its tasks |
| `design_advice` | Design advice drafts | `approved=1` means adopted; may link to a task or a spec |
| `arch_*`, `infra_*` | Architecture diagrams, assessments, infra reference, pending updates | agent-drawn; assessments have a `stale` flag; `arch_assets.selected` marks the chosen drawing / design skill |
| `events` | One row per real change | only written when something actually changed |
| `applied_batches` | Applied `batch_id`s | re-pasting a batch reports `already_applied` |

Full SQL: `../assets/schema.sql`. An older database is upgraded in place with `init_db.py --migrate` (additive; see that script for the one table it rebuilds). Tables of removed features (`feature_edges`, `requests`, `request_*`, `dag_commits`, `sdd_*`, `dream_*`, `notes`, `wiki_*` ...) are never created in a new database and are left untouched in an old one.

## Software Factory tables
| Table | Content |
|---|---|
| `cf_requirements` | Requirement `R-n`, title, status (active / done / archived) |
| `cf_steps` | 8 rows per requirement: `step` 1-8, `status` (todo / doing / done / stale), `skills` (JSON), `path` / `hash` / `version` of the step document, start and finish times |
| `cf_qa` | Step 2 grill-me Q&A (`status` open / answered / skipped; `recommend` is Claude's suggested answer) |
| `cf_criteria` | Step 3 acceptance criteria `F01` / `S01` (older rows `AC-n`; `kind` functional / system, plus `steps`, `checker`, `rubric`, `source` = `from` of /set-acceptance-criteria, `status` proposed / confirmed / dropped; at most 20 per requirement) |
| `cf_reviews` | Step 5 Doc Review suggestions (`round`, `severity` must / should / nit, `status` open / adopted / applied / dismissed) |
| `cf_links` | Outputs of steps 6-8 linked back to the requirement: `kind` feature / diagram / task / spec; `meta` holds the key and the matching ACs |

Step order is enforced by ops: the previous step must be `done`; changing upstream content turns later finished steps `stale`.

## Code, Code Review with Eng. and Skills Diagnosis tables
| Table | Content |
|---|---|
| `cf_code_runs` | One development run of one leaf feature: `repo`, `status` (running / passed), `results` (JSON, self-reported by Claude), `verification_path`; at most one `running` run per feature (`ux_code_running`) |
| `cf_walkthroughs` | One codebase walkthrough per scope: `path` (`specs/walkthroughs/<scope>.md`), `hash`, `version`, `repo`, `repo_commit` |
| `cf_red_team` | One row per Error Analysis, Red Team card: one run `RT-n`: `scope`, `repo`, `repo_commit`, `total`, `failed`, `test_command`, `failure_types`, `reruns`, `report_path`, `report_hash`, `cases_path` (self-reported test results; report under `specs/red-team/<id>/`) |
| `cf_debug_logs` | Error Analysis, Debug with Log: one row per pasted log `DL-n`: `title`, `repo`, `repo_commit`, `log_path` (git-ignored), `log_hash`, `log_chars`, `cause`, `analysis_path`, `analysis_hash`, `analyzed_at` |
| `cf_comparisons` | Error Analysis, Comparison Test: one row per comparison report `CP-n`: `title`, `repo`, `repo_commit`, `status` (draft/final), `verdict`, `report_path`, `report_hash`, `version` |
| `cf_skill_diagnoses` | One row per Skills Diagnosis `SD-n`: `name`, `source_hash`, `diagnosis_hash`, `path` (`specs/skill-diagnoses/<id>/`); the original skill is never modified |

`meta` also holds the key `code.default_repo` (the repository the Code page uses unless a run names another one).
