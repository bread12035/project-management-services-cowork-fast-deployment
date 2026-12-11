# Software Factory x Cowork (project-management PoC)

Use this folder as the **working folder of Cowork** and manage a Software Factory project by talking to it: one requirement goes through **8 steps** - Requirement Input -> Grill-me -> Acceptance Criteria -> Spec -> Doc Review -> Final Spec (Approve -> Feature Map) -> Architecture + Feature Map (Approve -> expand) -> Job Cards + Timeline.
All data is in `software_factory.db` (SQLite). The view is the read-only `dist/view.html` (published as an artifact). Every step is driven from the chat; the page shows the result and a stepper (Step 1 - Step 8) on top of every page. Boards and the Feature Map can still be changed from the page through the command basket.

> The live project is the one named in `pm/config.json` with the first requirement **R-1**. The sample data (project "Order Notification Service") is in `project_A.db`; point `db` in `pm/config.json` to it to try the sample.
> New session? Read `PM_AGENT.md` (rules and intent table) and `instruction.md` (a full walkthrough).

## Walking through a requirement

1. Open the view (`dist/view.html` or the artifact) -> **Requirement Clarification**. The header reads "Software Factory: Project <name>, spec".
2. In the chat say **"Start Step 1"** and paste the requirement. Then in order: Step 2 grill-me (one question at a time), Step 3 `/set-acceptance-criteria` (functional + system criteria, at most 20, confirmed one by one), Step 4 spec, Step 5 Doc Review (repeat until nothing is open), Step 6 Final Spec and **Approve**, Step 7 Feature Map + Architecture and **Approve**, Step 8 Job Cards + Timeline.
3. After Step 8 the **Code** page develops one feature at a time in a repo (`Develop F1-2`), **Code Review with Eng.** shows a code map made by `/understand-codebase` (every .py file, what it does, how files import each other; `Code map`) and writes a codebase walkthrough for engineers (`Walkthrough F1-2`), **Error Analysis** has three cards: **Debug with Log** (paste a log and a repo, Claude finds the likely cause), **Red Team** (optional; attack the repo with tests Claude writes and runs there, `Red team F1-2`) and **Comparison Test** (optional; compare two designs in the chat with `/failure-analysis-comparison-experiment`, the report appears in the card), and **Skills Diagnosis** explains a pasted skill (read-only). **Handoff** packs the codebase into one md plus `expand_deploy.py` with `/pack-deploy-to-onprem` and shows both files to copy into the company network.
4. Each step has the skills it uses (Step 1 has none); the Feature Map shows on the Feature Map page, the Architecture on the Architecture page and the Job Cards on the Board and the Timeline.

```bash
python pm/skills/pm-factory/scripts/factory.py status            # progress overview
python pm/skills/pm-factory/scripts/factory.py start --step 1    # chat path: start Step 1
python pm/skills/pm-view/scripts/build_html.py                   # rebuild dist/view.html
python pm/tests/run_all.py                                       # all tests
```

## Layout

| Path | Purpose |
|---|---|
| `PM_AGENT.md`, `instruction.md` | Entry point for an agent; how a future session works with this repo |
| `software_factory.db`, `project_A.db` | The live database and the sample database (change only through ops) |
| `pm/lib/`, `pm/skills/<skill>/` | Core logic; one folder per skill (SKILL.md, scripts, references, assets) |
| `specs/factory/<R-id>/` | The documents of the 8 steps |
| `dist/` | `view.html` and the report (derived) |

Python 3 standard library only; no network. Version control is this repo's git.
