# PM_AGENT.md: entry point of the Software Factory project-management system

> **Read this first in every conversation.** It does two things: it tells you which skill to read for a request, and it holds the global rules.
> Details are in each skill's `SKILL.md` and `references/`; read them only when needed. For a step-by-step walkthrough of a whole session (change the `.db`, rebuild and republish the artifact, commit) read `instruction.md`.
> The live database is `software_factory.db` (the project name is in `pm/config.json`; the first requirement is R-1). The sample data (project "Order Notification Service") lives in `project_A.db`.

## 0. Before you start

Several `.db` files may exist in the repo. At the start of a session **list the available `.db` files and ask which one to use**, unless the user already said. `pm/config.json` (`db`) names the default.

## 1. Global rules (apply to every request)

1. Python 3 standard library only: no pip install, no network.
2. The database changes only through `apply_batch()` in `pm/lib/ops.py`. Do not write with sqlite3 directly. The CLIs (`crud.py`, `factory.py`, `feature.py`, `spec.py`, `arch.py`, ...) are single-op wrappers of it; the only exceptions are `init_db.py`, `pm/lib/sample.py` and tests.
3. HTML is produced only by `build_html.py`; never write it by hand. The view is read-only: edits on a page (a board drag-and-drop included) only become `pm-changes/1` JSON that is pasted back for you to apply. The Requirement Clarification page has no command basket at all: its steps are driven from the chat.
4. Before applying JSON, check the `batch_id`: do not apply a batch twice. If `expect` does not match, follow `--on-conflict` (default `skip`: skip the conflicting op, apply the rest) and tell the user about `skipped` and `retry`.
5. Text content (step documents, specs, reports) is **file-first**: the db keeps path, hash and status. `dist/` is derived and can be rebuilt.
6. Always compute hashes with `pm/skills/pm-handoff/scripts/hash.py`; do not write a second one.
7. The database does not use WAL; do not keep the `.db` in a OneDrive / Dropbox synced folder.
8. Say plainly what you cannot do and use the fallback; never pretend it worked.
9. Everything shipped in the repo (code, view strings, skills, references, docs, tests, sample data) is English. Only user data may be in another language (the project name, the requirement and its step documents). Talk to the user in the language they write in (usually Chinese); identifiers stay English.
10. View style and layout: warm-paper Ivory, header + left + centre + right columns; colors only from the `:root` tokens; no external fonts. The header reads "Software Factory: Project <name>, <phase>". Details in `pm/skills/pm-view/references/layout-rules.md`.
11. **Version control is the repo's git.** After a change that should be kept, rebuild the view, then commit the `.db`, the step documents, `dist/` and the code together on the branch you were given; push when asked or when the work is done. Never rewrite history.

## 2. Intent -> skill

| Category | What the user says | Read this skill | Main script |
|---|---|---|---|
| **A. Software Factory flow** | "Start Step N", "Q1 answer: ...", "Confirm AC-3", "Adopt suggestion 2", "Approve Final Spec", "New requirement: ..." | `pm-factory` (uses `grill-me`, `set-acceptance-criteria`, `elephant-goldfish-doc-reviewer`, `plan-system-design`, `diagram-design`) | `factory.py` |
| **A2. Code and learning** | "Develop F1-2", "Complete F1-2", "Repo = ...", "Walkthrough F1-2 / project", "Code map", "Red team F1-2 / project" (optional, only on request), "Comparison test" (optional; discuss in the chat), "Pack for on-prem" (Handoff page), a log pasted into the Debug with Log card, a pasted skill to diagnose | `pm-factory` (`references/code-pages.md`; uses `ryan-coding-skills`) | `factory.py` (`code-*`, `walkthrough-*`, `codegraph-*`, `debuglog-*`, `comparison-*`, `redteam-*`, `skilldiag-add`) |
| **B. Tasks and schedule** | A pasted `pm-changes/1` JSON; `T-106 -> doing`; add / delay / delete a task | `pm-crud` | `crud.py` |
| | Repeated paste, conflicts, how the basket works | `pm-basket` | `crud.py` (`basket.js` is the front end) |
| **C. View and report** | Update the view, rebuild and republish the artifact | `pm-view` | `build_html.py` |
| | Update the report, project progress, risks | `pm-report` | `report.py` |
| **D. Features, specs, architecture** | Feature Map, add a feature, build order, what is blocked, link tasks | `pm-feature` | `feature.py` |
| | Expand refactor, sync specs, adopt advice | `pm-spec` | `spec.py` |
| | Design / redraw the architecture, assess features, sync infra, pick the drawing or design skill | `pm-arch` | `arch.py` |
| **E. Handoff** | "Pack for on-prem", "handoff" (carry the codebase into the company network) | `pm-factory` (`references/code-pages.md`) + the `pack-deploy-to-onprem` skill | `factory.py pack-request / pack-save` |
| **E2. Packet handoff** (older path, no page) | Hand off, commit, push to Code; a pasted packet or report | `pm-handoff` | `handoff.py`, `hash.py` |
| **F. Environment** | Initialise, rebuild, upgrade the database; load sample data | `pm-db` | `init_db.py` |

**Existing skills used with a step:** clarify -> `grill-me`; acceptance criteria -> `set-acceptance-criteria`; design -> `plan-system-design`, `diagram-design`; spec written -> `elephant-goldfish-doc-reviewer`; build -> `ryan-coding-skills`; verification -> `code-sanity-security-check`; PR review of a finished feature -> `pr-diff-review`. Load them when that step starts, not all at once.

**When the category is unclear:** ask one line, "Do you want to move a requirement forward, change tasks, look at the view, or hand something off?", and do not guess.

## 3. Write path (one picture)

```
page action --> basket (localStorage) --> copy JSON --> paste to the agent
chat text   --> factory.py / crud.py parse --------------+
                                                         v
                                          ops.apply_batch()  <- the only write entry
                                           |  idempotent (batch_id), atomic, rev +1, writes events
                                           v
                                software_factory.db --> build_html.py --> dist/view.html --> artifact
```

- Ops come in three kinds: **W** (write), **R** (request: returns `agent_todo`, which you finish and write back with a new batch), **W+R**.
- Handoff is a separate path: `handoff.py` is self-contained and does not read the db. `crud.py export-items` supplies the data.
- After each write: `python pm/skills/pm-view/scripts/build_html.py`, then republish the **same** artifact (`factory.artifact.slug` in `pm/config.json`; see `pm-view`).

## 4. Folder map

| Path | Purpose |
|---|---|
| `software_factory.db` | The live database (written only through ops); `project_A.db` is the sample database |
| `instruction.md` | How a future session walks the flow, changes the `.db`, republishes the artifact and uses git |
| `pm/lib/` | Core logic (`ops.py`, `ops_factory.py`, `featuremap.py`, ...) |
| `pm/skills/<skill>/` | SKILL.md, scripts and references of every skill |
| `specs/factory/<R-id>/` | The documents of the 8 steps (`01-requirement.md` ... `06-final-spec.md`, `feature_list.json`) |
| `specs/openspec/<id>/spec.md` | OpenSpec specs |
| `specs/walkthroughs/<scope>.md` | Code Review with Eng. manuals (`F1-2.md`, `project.md`) |
| `specs/codegraph/code-graph.json` | Code Review with Eng. code map (output of the `understand-codebase` skill) |
| `specs/red-team/RT-n/` | Error Analysis, Red Team card: `report.md`, `fail_cases.json` |
| `specs/debug/DL-n/` | Error Analysis, Debug with Log: `log.txt` (git-ignored), `analysis.md` |
| `specs/comparisons/CP-n/report.md` | Error Analysis, Comparison Test report |
| `specs/skill-diagnoses/SD-n/` | Skills Diagnosis: `source.md` (verbatim) and `diagnosis.md` |
| `arch/` | `skills/` (the registered skills this flow uses, copied as they are), `reference/` (infra catalog, patterns), diagrams |
| `handoff/{inbox,outbox,archive}/` | Handoff packets, reports, `remotes.json` (older packet path; the Handoff page no longer uses it) |
| `specs/pack/PK-n/` | Handoff page: `<name>-package.md`, `expand_deploy.py`, `meta.json` (git-ignored: holds the whole codebase) |
| `dist/` | `view.html`, `report.*` (derived, can be rebuilt) |
| `backups/` | db backup before every batch (10 kept by default, not in version control) |

## 5. The 8 steps

Requirement Input -> Grill-me -> Acceptance Criteria (`/set-acceptance-criteria`) -> Spec -> Doc Review (repeat) -> Final Spec (**Approve** -> Feature Map) -> Architecture + Feature Map (**Approve** -> expand) -> Job Cards + Timeline.

- The page `#req` (Requirement Clarification) has one box per step, all "Not done yet" at first. When the user says "Start Step N" run `factory.py start --step N`.
- Every step is driven from the chat with `factory.py`; the page only shows the result. The stepper on top of every page follows the `.db`.
- Step 1 has no skill settings. Steps 4, 6 and 8 use no skill by default; Steps 4 and 6 write the spec from the spec template (`factory.spec_template` in `pm/config.json`; sections follow the `plan.md` of ryan-coding-skills). Approve in Steps 6 and 7 only comes from the user.
- Details: `pm/skills/pm-factory/SKILL.md`.

## 6. Current state

Database schema v6, ops registry, skills (SKILL.md + scripts), the view with eleven pages (Requirement Clarification, Feature Map, Architecture, Board, Timeline, Code, Code Review with Eng., Error Analysis, Skills Diagnosis, Report, Handoff) and the Step 1 - Step 8 stepper on every page. Automated tests: `python pm/tests/run_all.py`. Earlier versions' DAG, SDD, Dreaming and Request & Design parts were removed.
