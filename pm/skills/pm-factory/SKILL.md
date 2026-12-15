---
name: pm-factory
description: The Software Factory flow in 8 steps (requirement input, grill-me, acceptance criteria, spec, Doc Review, Final Spec, Architecture + Feature Map, Job Cards + Timeline) and the pages after it (Code, Code Review with Eng., Error Analysis, Skills Diagnosis). Use when the user says "Start Step N", "Approve", "new requirement", "develop F1-2", "walkthrough", "red team" or pastes a skill to diagnose.
---

# pm-factory: the Software Factory flow (Requirement Clarification)

One requirement (`R-1`, ...) goes through 8 steps in order. On the page every step has one box, **all "Not done yet" at first**; the user says in the chat which step to start. **Every step is driven from the chat**: the Requirement Clarification page is read-only and has no command basket. The stepper (Step 1 - Step 8) on top of every page follows the `.db` live.

| Step | Name | What happens | Default skill | Writes |
|---|---|---|---|---|
| 1 | Requirement Input | The user's requirement text becomes a document. No skill is used | none | `cf_steps`, `01-requirement.md` |
| 2 | Grill-me | One question at a time until nothing is vague | grill-me | `cf_qa`, `02-grill.md` |
| 3 | Acceptance Criteria | `/set-acceptance-criteria` makes the feature + system list (at most 20; ids F01 / S01, with steps, checker, rubric, from), confirmed one by one; `feature_list.json` has the format of the skill | set-acceptance-criteria | `cf_criteria`, `03-acceptance.md`, `feature_list.json` |
| 4 | Spec | Combine the requirement, the grill answers and the criteria into the **spec template** (no skill) | none | `04-spec.md` |
| 5 | Doc Review | Findings, edits, repeat until nothing is open | elephant-goldfish-doc-reviewer | `cf_reviews`, `05-review.md` |
| 6 | Final Spec | The final version, same spec template (no skill); **Approve -> output to the Feature Map** | none | `06-final-spec.md`, `specs` (approved) |
| 7 | Architecture + Feature Map | Draw the architecture and the Feature Map; **Approve -> expand** | plan-system-design, diagram-design | `features`, `feature_deps`, `arch_*`, `cf_links` |
| 8 | Job Cards + Timeline | Expand into task cards and a schedule (no skill) | none | `tasks`, `task_deps`, `feature_tasks`, `cf_links` |

The documents live in `specs/factory/<R-id>/` (the file is the truth; the db keeps path, hash, version and status).

## How a step is changed
The user says it in the chat; you write it with `factory.py` (or `factory.py parse "Start Step 2"` turns a chat shortcut into ops). Chinese chat words work too (the patterns are in `factory.py`); English ones are "Start Step 2", "Q1 answer: ...", "Confirm AC-3", "Approve Final Spec".

**After every write**: `python pm/skills/pm-view/scripts/build_html.py`, republish the **same** artifact (slug in `factory.artifact.slug` of `pm/config.json`; see `pm-view`), and report what really changed, any skipped conflict and the `agent_todo`.

## What you do each time
1. The user says "Start Step N" -> `factory.py start --step N`. The `agent_todo` in the result holds the method of that step and the skills to load (`load_skills`). **Load only the skills selected for this step**, never all at once.
2. For material run `factory.py context --step N` (Step 4 combines requirement, grill answers and criteria for you).
3. Follow `references/step-protocol.md` and write back with the matching command. **One step at a time**; the order is enforced by the database (a step cannot start before the previous one is done).
4. **Approve** in Steps 6 and 7 must come from the user ("Approve Final Spec", "Approve design"); you never approve yourself.

## Commands
```
python pm/skills/pm-factory/scripts/factory.py status [--req R-1]
python pm/skills/pm-factory/scripts/factory.py context --step 4
python pm/skills/pm-factory/scripts/factory.py req-add --title "..." | start|reopen|run|done --step N | skills --step N --set a,b
python pm/skills/pm-factory/scripts/factory.py save --step 1|4|6 [--text T | --file F | --from-spec] [--applies 1,2]
python pm/skills/pm-factory/scripts/factory.py ask|answer|skip | ac-add|ac-set|ac-confirm|ac-remove | review-add|review-set
python pm/skills/pm-factory/scripts/factory.py approve --gate spec|design
python pm/skills/pm-factory/scripts/factory.py map-set|arch-set|jobs-set --file F.json [--replace]
```
When `--req` is left out, the only active requirement is used.

## Prototype & Workflow (above the Feature Map)
Read `references/prototype-workflow.md` when the user says "Prototype F1-2", "Workflow F1-2" or "Prototype project": front end -> a clickable multi-page prototype, back end -> a business-process flowchart.
```
python pm/skills/pm-factory/scripts/factory.py proto-request --scope F1-2|project [--kind frontend|backend] | proto-save --scope S --kind frontend --title T [--summary S] --file prototype.html | proto-save --scope S --kind backend --title T --file workflow.json
```

## After the 8 steps: Code, Code Review with Eng., Error Analysis, Skills Diagnosis
Four more pages sit after Timeline. Red Team is optional: run it only when the user asks. Read `references/code-pages.md` when the user says "Develop F1-2", "Complete F1-2", "Repo = ...", "Walkthrough F1-2 / project", "Red team F1-2 / project" or pastes a skill to diagnose.
```
python pm/skills/pm-factory/scripts/factory.py code-repo --repo X | code-start --feature F1-2 [--repo X] | code-verify --feature F1-2 --file result.json | code-complete --feature F1-2   (after code-verify passes: show the PR job card with pr-diff-review, wait for approval, then code-complete)
python pm/skills/pm-factory/scripts/factory.py release-request [--repo X]     (dev -> main release PR card; only on the user's request or a yes)
python pm/skills/pm-factory/scripts/factory.py pack-request [--project DIR] | pack-save --name N --package N-package.md --expand expand_deploy.py --meta summary.json
python pm/skills/pm-factory/scripts/factory.py debuglog-request --file LOG.txt [--repo X] | debuglog-save --id DL-1 --file analysis.md --cause "..." | comparison-request [--repo X] | comparison-save [--id CP-1] [--title T] --file report.md [--status final --verdict V]
python pm/skills/pm-factory/scripts/factory.py codegraph-request [--repo X] | codegraph-save --file .codegraph/code-graph.json [--repo X]
python pm/skills/pm-factory/scripts/factory.py walkthrough-request --scope F1-2|project | walkthrough-save --scope S --file F.md [--repo X --repo-commit SHA --force]
python pm/skills/pm-factory/scripts/factory.py redteam-request --scope F1-2|project [--repo X] | redteam-save --scope S --file report.md --results result.json [--fail-cases F] | redteam-rerun --run RT-1 --total N --failed M
python pm/skills/pm-factory/scripts/factory.py skilldiag-add --name N --source F --diagnosis F
```
`factory.py parse` understands "Develop F1-2", "Complete F1-2", "Repo = X", "Walkthrough F1-2", "Red team F1-2" (and Chinese equivalents). The skill diagnosis shortcut is handled by you in the chat, because the pasted text is multi-line.

## Rules
- Skills are stored in `cf_steps.skills`; the catalog is `factory.skill_catalog` in `pm/config.json` and the defaults are `factory.step_skills`. Step 1 uses no skills and refuses to take any. Steps 4, 6 and 8 use none by default (Steps 4 and 6 work from the spec template, below). Skills are changed from the chat (`factory.py skills --step N --set a,b`), not on the page.
- **What each step follows**: `factory.step_basis` in `pm/config.json` names the document each step really follows (a skill's SKILL.md, the spec template or `step-protocol.md`). A skill name in `step_skills` only loads that skill; it adds no rule that is not in its SKILL.md.
- **Spec template** (Steps 4 and 6): the section names follow the `plan.md` of ryan-coding-skills (Status, Goal, Scope and non-goals, Acceptance criteria, Constraints and assumptions, Decision log, Known shortcuts) plus **To clarify**, so the Final Spec can become `docs/plan.md` of the code repo. `factory.py context --step 4` and `--step 6` print it. It comes from `factory.spec_template` in `pm/config.json` (a project may write it in its own language); without that key the built-in English template (`SPEC_TEMPLATE_DEFAULT` in `pm/lib/ops_factory.py`) is used. The `## Design` section and the final status of `plan.md` are added later, from Step 7.
- When an upstream step changes (for example the requirement or an answer), later steps that were done become "needs redo" (`stale`); redo them in order with `start`, never skip.
- While Step 5 is running the spec can be edited directly with `save --step 4 --applies <finding id>`; Step 5 is done when no finding is "open" or "adopted but not yet in the spec".
- The other pages show the same `.db`: the Feature Map of Step 7 appears on the Feature Map page, the Architecture on the Architecture page and the Job Cards of Step 8 on the Board and the Timeline.
- The JSON shapes of `map-set`, `arch-set` and `jobs-set` are in `references/step-protocol.md`.
