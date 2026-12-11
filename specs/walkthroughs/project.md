# Project walkthrough: Software Factory x Cowork

Audience: an engineer new to this repo. Scope: the whole project (all features F1-F5 of requirement R-1). Repo: `bread12035/project-management-services-cowork-fast-deployment`.
Python 3 standard library only, SQLite, one hand-written JavaScript view. No build step, no dependencies.

## 1. The idea in one minute
A person talks to Claude in a chat. Claude changes a SQLite database (`software_factory.db`) only through a small set of **ops**, then rebuilds a single read-only HTML page (`dist/view.html`) that shows the result. The page can propose changes (a "basket" of JSON), but it never writes. Everything that can change the data goes through one function, `apply_batch`.

```
chat text  -> factory.py / crud.py / feature.py ... -+
page click -> basket (localStorage) -> JSON -> chat -+--> ops.apply_batch --> software_factory.db --> build_html.py --> dist/view.html
```

## 2. Suggested reading order
1. `PM_AGENT.md`, then `instruction.md` (rules and the session loop; 10 minutes).
2. `pm/lib/ops.py` - the write path. Read `apply_batch` fully; everything else plugs into it.
3. `pm/skills/pm-db/assets/schema.sql` - the tables, grouped as below.
4. `pm/lib/ops_task.py` and `pm/lib/ops_feature.py` - the smallest op modules; copy their style for new ops.
5. `pm/lib/ops_factory.py` - the 8-step flow (largest module).
6. `pm/lib/ops_code.py` - Code, Code Review with Eng., Skills Diagnosis ops (newest, a good second example).
7. `pm/lib/viewdata.py`, `pm/lib/factorycore.py` - what the page receives.
8. `pm/skills/pm-view/assets/app.js`, `style.css`, `pm/skills/pm-basket/assets/basket.js` - the page.
9. `pm/skills/pm-factory/scripts/factory.py` - the CLI the chat uses.
10. `pm/tests/run_all.py` - the behaviour, written as tests.

## 3. The write path (`pm/lib/ops.py`)
- `@op(name, kind)` registers a handler in the `OPS` dict. Kind `W` writes; kind `R` is a request that only returns `agent_todo` (work for Claude) and logs a `<op>.requested` event. `load_all()` imports every `ops_*` module so the registry is complete. A new op module must be added there.
- `apply_batch(cx, batch, actor, dry_run, on_conflict, ...)`:
  - a `batch_id` already in `applied_batches` returns `already_applied` (idempotent);
  - `BEGIN IMMEDIATE`, then one `SAVEPOINT one_op` per op, so a conflict can roll back one op without losing the others;
  - `check_expect(ctx, o, row)` compares the old values the page saw (`expect`) with the database. `on_conflict` is `skip` (default; the op is skipped and returned in `retry`), `warn` or `abort` (whole batch rolls back);
  - any `OpError` or sqlite error rolls everything back (atomic);
  - on success `rev` goes up by 1 only when something really changed, one `events` row per change, and `ctx["after_commit"]` callbacks run (this is how files are written, so a rolled-back batch never leaves files behind);
  - the result carries `changes`, `warnings`, `skipped`, `retry`, `agent_todo`, `outputs`.
- Helpers: `chg(...)` builds a change record, `need(o, keys)` checks required fields, `OpError` is the normal refusal.
- `pm/lib/common.py` holds the plumbing: `connect()` (foreign keys on, no WAL), `run_ops`/`cli_op` (a CLI command is a batch of one op, with a db backup first), `text_hash`/`file_hash` (delegating to `pm/skills/pm-handoff/scripts/hash.py`, the only hash algorithm), `config()`, `abspath()`.

## 4. The data (`schema.sql`, schema version 4)
| Group | Tables | Notes |
|---|---|---|
| core | `meta`, `specs`, `tasks`, `task_deps`, `events`, `applied_batches` | `meta` holds `rev`, `schema_version`, `project_name`, `code.default_repo`. `events` is the audit log |
| Feature Map | `features` (tree via `parent_id`), `feature_deps` (build order), `feature_tasks` | status: todo, draft, doing, review, done |
| architecture | `arch_diagrams`, `arch_nodes`, `arch_edges`, `arch_assessments`, `arch_assets`, `infra_*`, `design_advice` | drawn by the agent, shown on the Architecture page |
| Software Factory | `cf_requirements`, `cf_steps`, `cf_qa`, `cf_criteria`, `cf_reviews`, `cf_links` | one requirement, eight steps; `cf_links` attaches the Feature Map, diagrams, tasks and spec to a requirement |
| after the 8 steps | `cf_code_runs` (+ unique index `ux_code_running`), `cf_walkthroughs`, `cf_skill_diagnoses` | Code, Code Review with Eng., Skills Diagnosis |

Text lives in files, the database keeps path, hash, version, status (step documents in `specs/factory/<R>/`, walkthroughs in `specs/walkthroughs/`, diagnoses in `specs/skill-diagnoses/SD-n/`). Upgrading an old database: `pm/skills/pm-db/scripts/init_db.py --migrate` (additive, plus one rebuild of `tasks` to map old Chinese stage names to English).

## 5. The 8-step flow (`pm/lib/ops_factory.py`)
- `STEPS`, `HOW`, `DOC_FILES` at the top define the steps and the instructions handed to Claude as `agent_todo`.
- Order is enforced in `step_start` / `_gate`; changing an upstream document calls `_invalidate`, which marks done later steps `stale`.
- Steps 6 and 7 finish only through `approve` (the user's decision, never Claude's). Approving the spec registers `specs.factory-<R>` and starts Step 7; approving the design starts Step 8.
- Step 7 writes the Feature Map with `map_set` (parent / needs, AC links) and the diagram with `arch_set`; Step 8 expands job cards with `jobs_set` (prerequisites, working days, schedule).
- Document writes use `_queue` + `_flush` (after commit) and `_doc` for hash/version bookkeeping. `factorycore.context_md` builds the material for each step.

## 6. Code, Code Review with Eng., Skills Diagnosis (`pm/lib/ops_code.py`)
- `code_repo_set` stores the default repo in `meta`. `code_start` refuses non-leaf features, requirements not at Step 8 done, and unfinished dependencies; it resumes the running run if there is one, asks for a repo through `agent_todo` when none is set, otherwise inserts a `cf_code_runs` row and sets the feature to `doing`.
- `code_verify` records agent-reported numbers and applies the pass rules (`MIN_COVERAGE`); failures keep the run `running` and return a fix list. `code_complete` calls `ops_task.task_set` and `ops_feature.feature_set` directly in the same op.
- `walkthrough_request` (kind R) returns the instructions; `walkthrough_save` writes `specs/walkthroughs/<scope>.md`, bumps `cf_walkthroughs.version`, and refuses to overwrite a hand-edited file unless `force` is set (hash comparison).
- `skilldiag_add` writes `source.md` verbatim and `diagnosis.md` under `specs/skill-diagnoses/SD-n/`. The pasted skill is treated as data and the original skill file is never touched.

## 7. The page
- `pm/skills/pm-view/scripts/build_html.py` calls `viewdata.build_data` and inlines the JSON plus `app.js`, `style.css` and `basket.js` into one HTML file (`shell.html` is the template).
- `app.js` is one IIFE: helpers, prefs (`localStorage`, view-only), then one object per page (`REQ`, `FEATURES`, `BOARD`, `TIMELINE`, `CODE`, `WALK`, `DIAG`, `ARCH`, `REPORT`, `HAND`) with `head/left/center/right`, registered in `PG`; `PAGES` is the navigation order; `ACT` holds the click handlers (`data-act`); `draw()` re-renders. Buttons call `add(op, label)`, which only fills the basket.
- `basket.js`: merges and cancels ops in the basket; `KEYS` says which fields identify "the same target" for each op (add new ops there).
- Colours come only from the `:root` tokens in `style.css`; the Requirement Clarification page has no basket by design.

## 8. Which feature lives where
| Feature | Where to look |
|---|---|
| F1 integrate v3, English only, schema 4 | `ops_factory.py` (`map_set`), `init_db.py` (`migrate_v4`), `ops_feature.py`, `featuremap.py`; test t45, t46, t47 |
| F2 Code | `ops_code.py` (`code_*`), `factorycore.code_data`, `CODE` in `app.js`; tests t60, t63, t64 |
| F3 Code Review with Eng. | `ops_code.py` (`walkthrough_*`), `WALK` in `app.js`; tests t61, t64 |
| F4 Skills Diagnosis | `ops_code.py` (`skilldiag_add`), `DIAG` in `app.js`; tests t62, t64 |
| F5 stepper, basket, quality gates, docs | `stepperHtml()` in `app.js`, `basket.js` `KEYS`, `factory.py` (`code-*`, `walkthrough-*`, `skilldiag-add`, `parse`); t41, t44, t45 |

## 9. Tests (`pm/tests/run_all.py`)
`python pm/tests/run_all.py` runs everything (about a minute); `-k t60` runs one group. Each test copies the repo to a temp folder (`fresh()` for the sample project, `fresh_factory()` for an empty Software Factory, `built_factory()` for one that completed all 8 steps). t41 checks that only ops write the database; t45 checks English-only text and the page name; t31c covers basket merging; t51-t54 the 8-step flow; t60-t63 the Code/walkthrough/diagnosis ops; t44, t44b, t56, t64 the page (node + playwright UI scripts `ui_factory.js`, `ui_code.js`).

## 10. Known trade-offs
- `code_verify` is self-reported: the op stores and judges numbers the agent supplies; nothing re-runs the tests.
- Walkthrough notes are edits to the markdown file, not database rows; the hash guard only detects "edited", not who or what.
- The view is a snapshot of one `rev`; it is stale the moment something changes until `build_html.py` runs again.
- The database is not WAL and must not sit in a synced folder (OneDrive, Dropbox).
- `--migrate` rebuilds `tasks` once; every other upgrade step is additive.
- Semgrep and a security review have not been run on this code base in the environment where it was built.
