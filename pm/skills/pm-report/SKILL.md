---
name: pm-report
description: Compute completion, stage progress, risks and next steps, and output the project report and design advice. Use for "update the report" or "project progress".
---

# pm-report: report

The script computes the **facts** (completion, stage progress, risks, expected finish date); **advice** is written by you (the agent) as `design_advice`, not by the script.

## Flow
1. `python pm/skills/pm-report/scripts/report.py` (`--print` only prints the Markdown) -> `dist/report.json`, `dist/report.md`.
2. Read the result and tell the user: completion, whether the expected finish date is on time, the risks (one sentence each plus the next step).
3. If a design suggestion is worth adopting, write it with `advice.add` (`body`, `source_skill`, `task` / `spec` / `request`); the user decides on the Request & Design page (or the Report page) whether to adopt it (`advice.adopt`).

## Rules
- `report.py` only reads the db.
- Completion defaults to a simple average (`completion_method: average`); `weighted` (by working days) is also available.
- Risk rules: `references/risk-rules.md`; every risk has `rule`, `tasks`, `title`, `detail`. Reminders (blocked features, requests with open questions, ...) are listed separately and are not counted as risks.
