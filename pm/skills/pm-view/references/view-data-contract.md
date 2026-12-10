# pm-data fields (`viewdata.build_data`)

| Key | Content |
|---|---|
| `project`, `rev`, `today`, `db_name`, `sample`, `generated_at` | Basics; `rev` is written into the basket's `base_rev` |
| `applied_batches` | Recently applied batch ids, so the basket can detect "already applied" |
| `tasks[]` | Tasks (with `deps[]`, `workdays`) |
| `events[]`, `feature_events[]` | Recent change log; the feature part of it |
| `specs[]`, `advice[]`, `expand_draft(s)` | Specs (`changed` = content hash differs from the last handoff) and design advice |
| `features` | `nodes[]` (feature fields + `depth`, `children`, `deps`, `needed_by`, `layer`, `blocked_by`, `open_n`, `own_tasks`, `task_ids`, `progress`, `n_tasks`, `n_done`, `n_doing`), `roots[]`, `order[]`, `deps[]` (pairs `[feature, needs]`), `layers[]`, `blocked[]` |
| `arch` | `diagrams[]` (nodes, edges, assessments), `infra[]`, `infra_updates[]`, `assets[]` (+ `drawing_skills[]`, `design_skills[]`, `references[]`, each with `selected`), `last_sync` |
| `report` | `kpi` (also `completion_average`, `completion_weighted`), `stages[]` (also `pct_average`, `pct_weighted`), `risks[]`, `reminders[]`, `advice[]`, `next[]` |
| `config` | `theme`, `layout{left,right}`, `completion_method` (from `pm/config.json`) |
| `factory` | `meta` (`header_prefix`, `phase`, `steps[8]`, `skill_catalog[]`, `max_criteria`), `requirements[]` (each with `steps[8]`, `current`, `done_n`, `docs{n}`, `qa[]`, `criteria[]`, `reviews[]`, `features[]`, `diagrams[]`, `jobs[]`, `spec`), `code` (`default_repo`, `min_coverage`, `features[]` with `leaf`, `lock`, `deps[]`, `tasks[]`, `ac[]`, `run`, `upstream_changed`; `runs[]` with parsed `results`; `walkthroughs[]` with `text`, `modified`, `stale`; `codegraph` (null or the trimmed code-graph/1: `project`, `nodes[]`, `edges[]`, `layers[]`, `tour[]`, `cycles[]`, `entry[]`), `pack` (`runs[]` newest first, each with `id`, `name`, `package_file`, `tool_file`, `sha256`, `tool_sha256`, `md_bytes`, `files`, `excluded`, `redacted`, `db`, `steps`, `warnings`; only runs[0] has `package` / `expand` text), `debuglogs[]` (`log`, `analysis`, `cause`, `exists`), `comparisons[]` (`report`, `status`, `verdict`, `version`, `exists`), `redteam[]` with `report`, `cases`, `failure_types`, `reruns`; `diagnoses[]` with `source`, `diagnosis`) |
| `handoff` | `log[]`, `remotes`, `outbox_unacked[]`, `remote_status`, `scenarios{task,feature}`, `receivers[]` |

Feature layers, roll-up progress and blocking are computed in Python (`featuremap`); the page only draws.
