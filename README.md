# Project management x Cowork (PoC, with sample data)

Use this folder as the **working folder of Cowork** and manage a project by conversation: Request & Design, task board, timeline, Feature Map, architecture, handoff and report.
All data is in `project_A.db` (SQLite); the view is the read-only `dist/view.html`. Edits on the page go into the "basket" first; copy it and paste it to Claude to apply.

> Sample data is included (the project "Order Notification Service": 10 tasks, a Feature Map with 11 features, 2 requests, an architecture diagram). To start over: `python pm/skills/pm-db/scripts/init_db.py --sample --force`. The sample treats 2026-12-07 as "today"; to see exactly the same risks and numbers later, set the environment variable `PM_TODAY=2026-12-07` before running.

## Getting started

1. Make this repo the working folder of Cowork (or `git clone` it and pick the folder).
2. First sentence: **"Please read PM_AGENT.md"**. Claude then finds the right skill for what you ask. If the repo has several `.db` files, Claude lists them and asks which one to use.
3. Only Python 3 is needed (standard library, nothing to install).

## The seven pages

| Page | What it is for |
|---|---|
| **Request & Design** (first) | Paste a URD or a conversation in the Cowork chat, clarify it with Grill-me, get `spec.md` with traceability (URD, conversation and Q&A kept as backups), review it with `/elephant-goldfish-doc-reviewer` and get a review report with suggested changes, design with `/plan-system-design`, accept feature proposals |
| **Board** | Kanban; **drag a card** to another column to change its status (or stage); changes wait in the basket |
| **Timeline** | Table plus Gantt computed from dates and prerequisites |
| **Feature Map** | Feature-first: nested features, build-order dependencies, progress rolled up from tasks, blocked features, build-order layers |
| **Architecture** | Designed and drawn by the agent; you choose the drawing skill and the system-design skill (default `/plan-system-design`) |
| **Handoff** | Hand a task or a feature to Claude Code or a colleague as a handoff/3 packet |
| **Report** | Completion, stage progress, risks, next steps |

## Try it (about 15 minutes)

| You say / do | What happens |
|---|---|
| "list the tasks", "show T-106" | `crud.py list` / `show` (read-only) |
| "T-105 delay 3 days" | Parsed, previewed with `--dry-run`, then applied; following tasks shift with it |
| "update the view" -> open `dist/view.html` | Seven pages in the warm-paper Ivory three-column layout (panels collapse, focus mode) |
| Drag a card on the Board -> Basket -> Copy for Cowork -> paste | Several changes to one task merge; items the database changed meanwhile are **skipped and reported**; the same batch again is `already_applied` |
| On Request & Design pick REQ-2 -> "Copy prompt for Cowork" -> paste with a URD | The agent saves the URD as a backup, asks Grill-me questions one at a time, writes `specs/requests/REQ-2/spec.md` and republishes the page |
| "Review with /elephant-goldfish-doc-reviewer" | The agent runs the reviewer, writes `reviews/review-n.md`; you accept or reject each finding |
| "update the report" | Completion 36%, 2 risks (T-103 waiting for approval for 2 days; T-104 / T-105 changing the same spec) |
| "sync infra" | Reads `arch/reference/infra-catalog-next.json` -> diff -> apply -> affected assessments become stale -> reassess |
| "hand off T-105 to Code" | A handoff/3 packet in one code block; Claude Code verifies, applies, builds and returns a report |

### Handoff (Cowork <-> Claude Code)

```bash
python pm/skills/pm-crud/scripts/crud.py export-items --to code --task T-105 --kinds spec,features,tasks,decisions --out /tmp/items.json
python pm/skills/pm-handoff/scripts/handoff.py commit --items /tmp/items.json --to code --message "Hand off T-105"
python pm/skills/pm-handoff/scripts/handoff.py bundle      # prints the scripts and notes to paste into Claude Code
```
A packet is just text: no shared file system. It has a `body_hash` (tampering or a missed paste is rejected) and `stream.parent` (a missing previous packet is rejected); if the receiver's spec was changed the packet gets `base_mismatch` instead of overwriting it.

## Folders

```
PM_AGENT.md            entry: intent -> skill, global rules
project_A.db           database (sample data; written only through ops)
pm/lib/                core: ops.py (the only write entry), featuremap, ops_*.py per domain
pm/skills/<10>/        SKILL.md + scripts + references
specs/  arch/  handoff/    content files and handoff data (specs/requests/REQ-n/ holds each request)
dist/                  view.html, report.* (derived, can be rebuilt)
backups/               db backup before every batch (not in version control)
pm/tests/run_all.py    acceptance tests (about a minute)
```

## For developers

- Run the tests: `python pm/tests/run_all.py` (runs on a temporary copy, never touches `project_A.db`).
- Rebuild the view: `python pm/skills/pm-view/scripts/build_view.py`.
- Design rules: standard library only; every write goes through `ops.apply_batch` (atomic batches, idempotent `batch_id`, `meta.rev` +1 only on a real change, one `events` row per change); `pm-handoff/scripts/` is self-contained and can be pasted as it is into Claude Code.
