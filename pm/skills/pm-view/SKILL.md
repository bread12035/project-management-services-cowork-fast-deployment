---
name: pm-view
description: Rebuild the project-management view (Requirement Clarification, Feature Map, Architecture, Board, Timeline, Code, Code Review with Eng., Error Analysis, Skills Diagnosis, Report, Handoff) and update the artifact. Use when the user says "update the view".
---

# pm-view: the view

The view is a **read-only snapshot** with eleven pages: Requirement Clarification (first), Feature Map, Architecture, Board, Timeline, Code, Code Review with Eng., Error Analysis, Skills Diagnosis, Report, Handoff. A stepper (Step 1 - Step 8) sits on top of every page. The shell is the warm-paper Ivory three-column layout: left (navigation + view settings of the page), centre, right (details). To change anything the user acts on the page; the change goes into the **basket**, the user copies the JSON back to Cowork, and pm-crud applies it.

## Flow
1. `python pm/skills/pm-view/scripts/build_html.py` -> `dist/view.html` (one file, data embedded in `<script id="pm-data">`; a size warning appears above ~1.5 MB, `--split` also saves `dist/view-data.json` for inspection).
2. If the artifact feature exists, publish `dist/view.html` as the artifact (update the same one, do not open a new one). Otherwise hand the file to the user to open in a browser.
3. Report the `rev` and the build time; remind the user that the page is a snapshot of rev N.

## When to rebuild
- After any apply-batch, when the user wants to see the result.
- After the agent finishes factory work (a step written, a run verified, a walkthrough or diagnosis saved): the batch's `agent_todo` says so.
- When the user says "update the view".

## Pages
- **Requirement Clarification**: one box per step (8 steps), read-only, no basket; every step is driven from the chat.
- **Code**: pick one leaf feature, start / resume / complete a development run; shows dependencies, job cards, repo and the self-reported verification result. Buttons only add ops to the basket.
- **Code Review with Eng.**: a *Code map* box (layered import diagram, what each .py file does, reading path; from `specs/codegraph/code-graph.json`) and the codebase walkthrough per feature or for the project (reading order, files, data flow, tests, trade-offs); shows version, repo commit, hand-edit and stale flags.
- **Error Analysis**: three cards in this order. *Debug with Log* (paste a log + repo, shows the likely cause and the analysis; `DL-n`), *Red Team* (optional; scope, runs `RT-n` with self-reported test results, failure types, report, re-runs) and *Comparison Test* (optional; the work happens in the chat, the card shows the report; `CP-n`, draft or final).
- **Skills Diagnosis**: copy-prompt card and the history of read-only diagnoses (`SD-n`).
- **Board**: kanban with drag and drop. A drop only adds a `task.set` to the basket (the card shows a "pending" mark; dropping back removes it).
- **Timeline**: table plus Gantt computed from dates and prerequisites.
- **Feature Map**: feature-first tree (parent / sub-feature), build-order dependencies, roll-up progress, blocked features, "Build order" layers.
- **Architecture**: the agent designs and draws it; the page only lets the user pick the drawing skill and the system-design skill (default `/plan-system-design`) and ask for a design, redraw or reassessment.
- **Handoff**: pack the codebase with the `pack-deploy-to-onprem` skill. A card to start it (project folder), and the two output files (`<name>-package.md`, `expand_deploy.py`) in boxes with Copy buttons, the sha256 values, what was excluded or masked and the commands for the company network. Only the newest package carries the file texts; the page warns that it must not be shared. **Report** shows the report.

## Rules
- The page reads only the result of `viewdata.build_data()`; it never queries or writes the database.
- Routes are `#req`, `#features`, `#arch`, `#main`, `#timeline`, `#code`, `#walk`, `#err`, `#diag`, `#report`, `#handoff` (artifact sandboxes only allow a plain `#name`).
- Layout and theme rules: `references/layout-rules.md`; theme and default left/right panel state come from `theme` / `layout` in `pm/config.json` (only `ivory` is implemented).
- "How to look" settings (grouping, filters, collapsing) are browser prefs only (`pm:<project>:prefs`): no db write, no op, rev unchanged. Buttons that change data only put ops (with `expect`) into the basket.
- No `alert` / `prompt`; copy calls the clipboard only inside a click handler and falls back to a selectable text box.
- Basket merging, conflicts and "already applied" detection: see `pm-basket`. The pm-data fields: `references/view-data-contract.md`.
