# R-1 acceptance criteria -> where each one is implemented and checked

Run `python pm/tests/run_all.py` (52 tests, all pass). "UI e2e" is `pm/tests/ui_code.js` (Code pages) or `pm/tests/ui_factory.js` (Requirement Clarification), driven by `t64` / `t56`.

| AC | Implemented in | Checked by |
|---|---|---|
| AC-1 Code page lists features, dependencies, job cards, AC; locked until Steps 1-8 are done | `ops_code.code_start` (gate), `factorycore.code_data`, `CODE` page in `app.js` | t60 (gate before Step 8 done), t64 UI e2e |
| AC-2 one feature at a time; unfinished dependencies block and are named | `ops_code.code_start`, `selCode` | t60, t64 |
| AC-3 default repo in the db, per-run override, ask back when none | `factory.code.repo.set`, `meta` key `code.default_repo`, `agent_todo` `factory.code.repo` | t60, t63 |
| AC-4 stages 3-5 of ryan-coding-skills on the selected feature; run state, repo, feature, verification path recorded | `cf_code_runs`, `factory.code.start` (`agent_todo` with `load_skills`) | t60 (the agent hand-off only; running ryan-coding-skills itself is not tested, see Known limits) |
| AC-5 verification result in the db; a failing result blocks completion | `factory.code.verify`, `factory.code.complete` | t60 |
| AC-6 completing writes job cards and the feature; board, timeline, Feature Map update | `ops_code.code_complete` (calls `ops_task.task_set`, `ops_feature.feature_set`) | t60, t64 |
| AC-7 walkthrough per feature or project, saved as a file with hash and version | `factory.walkthrough.request` / `save`, `cf_walkthroughs`, `WALK` page | t61, t64 |
| AC-8 engineers add notes; the page runs no tests | notes are edits to the walkthrough file (Final Spec 5.2 changed "stored in the db" to "hash-tracked file"); hand edits are flagged | t61 (`--force` guard), t64 (hand-edit flag) |
| AC-9 page name is "Code Review with Eng." everywhere | `PAGES`, docs, skills | t45 (repo-wide scan), t64 (page text) |
| AC-10 Skills Diagnosis: one record per diagnosis, history, no adopt / dismiss | `factory.skilldiag.add`, `DIAG` page | t62, t64 |
| AC-11 independent of requirements; original skill never modified | no `req_id` column; ops write only `specs/skill-diagnoses/` | t62 (bytes and hash unchanged) |
| AC-12 Requirement Clarification first; Feature Map page and draggable board; Dreaming removed | merge `af75b00`, `PAGES` | t44, t45, t55 |
| AC-13 Step 7 writes the v3 model; DAG, pm-request, request tables removed | `factory.map.set`, schema v4 | t46, t47, t51 |
| AC-14 the 8-step flow is unchanged; stepper on every page | `ops_factory.py`, `stepperHtml()` | t50-t54, t56, t64 (stepper on all 10 pages) |
| AC-15 both ways (page -> basket -> chat, or chat) write the db | `basket.js` KEYS, `factory.py code-*`, `walkthrough-*`, `skilldiag-add` | t63, t64 (basket checks), t60-t62 (CLI path) |
| AC-16 all writes through `ops.apply_batch`; new ops registered | `ops_code.py` registered in `ops.load_all` | t41, t63 |
| AC-17 everything English | all shipped files | t45 |
| AC-18 single-file read-only HTML, tokens only, no JS errors on empty and sample data | `style.css`, `app.js` | t44, t44b, t64 (empty and full db) |
| AC-19 all tests pass; migration keeps R-1 data | `init_db.py --migrate` | t47, full run 52/52 |
| AC-20 merge into the working branch; v3 branch and main untouched; PR after tests | merge commit `af75b00` (second parent = v3 `323fed9`) | git history |

## Known limits
- `factory.code.verify` is self-reported: the op applies the pass rules to numbers the agent reports.
- Semgrep and the security review were not run for the features of this requirement in this environment (Semgrep is not installed here); the feature statuses were set with `feature.set` after the whole suite passed, not through a Code-page run.
- `ryan-coding-skills` accepting spoken input for stages 3-5 (Final Spec section 12) is untested here.
- `init_db.py --migrate` rebuilds the `tasks` table once to map old stage names to English (a documented deviation from "additive only").
