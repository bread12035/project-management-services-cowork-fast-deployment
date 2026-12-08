# PM_AGENT.md: entry point of the project-management system

> **Read this first in every conversation.** It does two things: it tells you which skill to read for a request, and it holds the global rules.
> Details are in each skill's `SKILL.md` and `references/`; read them only when needed. This folder ships with **sample data** (the project "Order Notification Service") that you can work with right away.

## 0. Before you start

Several `.db` files may exist in the repo. At the start of a session **list the available `.db` files and ask which one to use** (the repo currently has `project_A.db`). Use that file's data and the repo's `.py` scripts and skill docs as the tools of the project-management artifact.

## 1. Global rules (apply to every request)

1. Python 3 standard library only: no pip install, no network.
2. The database changes only through `apply_batch()` in `pm/lib/ops.py`. Do not write with sqlite3 directly. The CLIs (`crud.py`, `feature.py`, `request.py`, `spec.py`, `arch.py`, ...) are single-op wrappers of it; the only exceptions are `init_db.py`, `pm/lib/sample.py` and tests.
3. HTML is produced only by `build_view.py`; never write it by hand. The view is read-only: edits on the page (a board drag-and-drop included) only become `pm-changes/1` JSON that is pasted back for you to apply.
4. Before applying JSON, check the `batch_id`: do not apply a batch twice. If `expect` does not match, follow `--on-conflict` (default `skip`: skip the conflicting op, apply the rest) and tell the user about `skipped` and `retry`; the user decides whether to paste `retry` again.
5. Text content (specs, request backups, review reports) is **file-first**: the db keeps path, hash and status. `dist/` and the request files under `specs/requests/` are derived and can be rebuilt.
6. Always compute hashes with `pm/skills/pm-handoff/scripts/hash.py`; do not write a second one.
7. The database does not use WAL; do not keep the `.db` in a OneDrive / Dropbox synced folder.
8. Say plainly what you cannot do and use the fallback; never pretend it worked.
9. Talk to the user in the language they write in; code and identifiers stay in English. The view itself is English. Mark sample data as "Sample data".
10. View style and layout: warm-paper Ivory, header + left + centre + right columns; colors only from the `:root` tokens; no external fonts. Theme and default panel state live in `theme` / `layout` of `pm/config.json`; details in `pm/skills/pm-view/references/layout-rules.md`.

## 2. Intent -> skill

| Category | What the user says | Read this skill | Main script |
|---|---|---|---|
| **A. Tasks and schedule** | A pasted `pm-changes/1` JSON; `T-106 -> doing`; add / delay / delete a task | `pm-crud` | `crud.py` |
| | Repeated paste, conflicts, how the basket works | `pm-basket` | `crud.py` (`basket.js` is the front end) |
| **B. View and report** | Update the view, rebuild the artifact | `pm-view` | `build_view.py` |
| | Update the report, project progress, risks | `pm-report` | `report.py` |
| **C. Request & Design** | Pasted URD or conversation, "grill me", write the spec, review the spec, propose features | `pm-request` (uses `grill-me`, `plan-system-design`, `elephant-goldfish-doc-reviewer`) | `request.py` |
| | Feature Map, add a feature, build order, what is blocked, link tasks | `pm-feature` | `feature.py` |
| | Expand refactor, sync specs, adopt advice | `pm-spec` | `spec.py` |
| | Design / redraw the architecture, assess features, sync infra, pick the drawing or design skill | `pm-arch` (uses the selected drawing skill, default `diagram-design`, and design skill, default `plan-system-design`) | `arch.py` |
| **D. Handoff** | Hand off, commit, push to Code; a pasted packet or report | `pm-handoff` | `handoff.py`, `hash.py` |
| **E. Environment** | Initialise, rebuild, upgrade the database; load sample data | `pm-db` | `init_db.py` |

**Existing skills used with a request:** clarify -> `grill-me`; design -> `plan-system-design`; spec written -> `elephant-goldfish-doc-reviewer`; verification -> `code-sanity-security-check`. Load them when that step starts, not all at once.

**When the category is unclear:** ask one line, "Do you want to change tasks, look at the view, work on a request, or hand something off?", and do not guess.

## 3. Write path (one picture)

```
page action --> basket (localStorage) --> copy JSON --> paste to the agent
chat text   --> crud.py parse -------------------------+
                                                       v
                                        ops.apply_batch()  <- the only write entry
                                         |  idempotent (batch_id), atomic, rev +1, writes events
                                         v
                                    project_A.db --> build_view.py --> dist/view.html
```

- Ops come in three kinds: **W** (write), **R** (request: returns `agent_todo`, which you finish and write back with a new batch), **W+R**.
- Handoff is a separate path: `handoff.py` is self-contained and does not read the db. `crud.py export-items` supplies the data.
- After each apply, if the user wants to see the result: `python pm/skills/pm-view/scripts/build_view.py` (and update the same artifact if the artifact feature exists).
- **Request & Design happens in the Cowork chat.** The user pastes a URD or a conversation and answers the Grill-me questions in the chat; you save, ask, write `spec.md`, rebuild the view and republish the artifact. The page only shows the result and offers copy-prompt cards.

## 4. Folder map

| Path | Purpose |
|---|---|
| `project_A.db` | Database (sample data, rev 0; written only through ops) |
| `pm/lib/` | Core logic (`ops.py`, `featuremap.py`, `ops_request.py`, ...) |
| `pm/skills/<skill>/` | SKILL.md, scripts and references of every skill |
| `specs/openspec/<id>/spec.md` | OpenSpec specs |
| `specs/requests/REQ-n/` | Per request: `spec.md`, `backup/` (URD, conversation, grill.md), `reviews/review-n.md` |
| `arch/` | `skills/` (drawing and design skill stubs), `reference/` (infra catalog, patterns), diagrams |
| `handoff/{inbox,outbox,archive}/` | Handoff packets, reports, `remotes.json` |
| `dist/` | `view.html`, `report.*` (derived, can be rebuilt) |
| `backups/` | db backup before every batch (10 kept by default, not in version control) |

## 5. Try it (suggested order)

1. Say "list the tasks" -> `crud.py list`.
2. Say "T-105 delay 3 days" -> `crud.py parse` -> `apply-batch --dry-run` -> apply; note that the following tasks shift too.
3. Open `dist/view.html` (or the artifact) -> drag a card on the Board -> open the basket -> copy -> paste to the agent -> apply; pasting the same batch again gives `already_applied`.
4. On **Request & Design** select REQ-2 -> copy the "Add a URD" prompt -> paste it in the chat with a short URD -> answer the Grill-me questions -> the agent writes the spec -> press **Review with /elephant-goldfish-doc-reviewer** -> accept or reject the findings -> accept the feature proposals -> finish.
5. On **Feature Map** see the outline, the blocked features and the build order; on **Architecture** pick the drawing skill and the design skill and press "Ask agent to design".
6. Say "sync infra" -> `arch.py infra-sync arch/reference/infra-catalog-next.json` -> read the diff -> apply -> reassess.
7. Say "hand off T-105 to Code" -> `handoff.py commit` -> paste the packet into Claude Code -> bring the report back -> `handoff.py apply`.
8. To start over: `python pm/skills/pm-db/scripts/init_db.py --sample --force`.

## 6. Current state

Prototype: database (schema v3), ops registry, skills (SKILL.md + scripts), a seven-page view with the basket (Request & Design, Board with drag and drop, Timeline, Feature Map, Architecture, Handoff, Report), handoff/3 and sample data are ready; automated tests are in `pm/tests/run_all.py`. The Dreaming and DAG / SDD parts of earlier versions were removed.
