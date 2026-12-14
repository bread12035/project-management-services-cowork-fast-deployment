# Ops reference (`ops[]` of `pm-changes/1`)

W = writes the database; R = only returns `agent_todo`. Required fields are in **bold**.

## Tasks
| op | Fields |
|---|---|
| `task.add` | **title**, **stage**, status, owner, skill, spec_id, start_date, end_date, parent_id, pct, note, after[], id |
| `task.set` | **id**, title, stage, status, pct, owner, approval, start_date, end_date, ..., expect{} |
| `task.shift` | **id**, **days** (positive = later, negative = earlier, working days), cascade (default true) |
| `task.remove` | **id**, **confirm: true** |
| `dep.add` / `dep.remove` | **task**, **after** |
| `advice.add` | **body**, **source_skill**, task, spec, request |
| `advice.adopt` | **id** |
| `handoff.confirm` | **id** (handoff_state pending -> accepted, the owner becomes the receiver) |

## Specs and the view (R)
`spec.sync` (W, optional `paths[]`), `spec.expand` (R, **spec**), `view.refresh` (R), `report.refresh` (R), `handoff.commit` (R, **to**, scenario, task_id, feature, items[], message, stack)

## Feature Map
`feature.add` (**title**, summary, status, spec_id, parent, depends[], tasks[], id), `feature.set` (**id**, title / summary / status / spec_id / parent_id, expect), `feature.remove` (**id**, **confirm: true**; refuses while sub-features or dependents exist), `feature.dep.add` / `feature.dep.remove` (**feature**, **after**; cycles rejected), `feature.tasks` (**id**, add[], remove[])

## Architecture
`arch.node.add` / `set` / `remove`, `arch.edge.add` / `remove`, `arch.diagram.set`, `arch.assess` (**feature**, **diagram**, **verdict** ok|ok_optimize|adjust|gap, rationale, nodes[]).

## Software Factory (details in `pm-factory`)
`factory.release.request` (R, release PR card dev -> main), `factory.proto.request` (R) / `factory.proto.save` (Prototype & Workflow), `factory.req.add` / `set`, `factory.step.start` / `reopen` / `done` / `run` / `skills` / `save`, `factory.qa.ask` / `answer` / `skip`, `factory.ac.add` / `set` / `confirm` / `remove`, `factory.review.add` / `set`, `factory.approve` (gate spec|design), `factory.map.set`, `factory.arch.set`, `factory.jobs.set`.

## Code, Code Review with Eng., Error Analysis, Skills Diagnosis (details in `pm-factory/references/code-pages.md`)
`factory.code.repo.set` (**repo**, expect{repo}), `factory.code.start` (**feature**, repo, expect{status}; resumes a running run; asks for a repo through `agent_todo` when none is set), `factory.code.verify` (**run** or **feature**, **tests**{passed,failed}, **verification_path**, coverage, semgrep{error,warning}|null, security), `factory.code.complete` (**run** or **feature**; job cards and the feature become done), `factory.walkthrough.request` (R, **scope** `F1-2`|`project`, repo), `factory.walkthrough.save` (**scope**, **text**, repo, repo_commit, force), `factory.pack.request` (R, project), `factory.pack.save` (**name**, **package** text, **expand** text, sha256, files, project, excluded, redacted, db, steps, warnings), `factory.debuglog.request` (W+R, **log**, repo, title; stores the log, returns an agent_todo), `factory.debuglog.save` (**id**, **text**, **cause**, repo, repo_commit), `factory.comparison.request` (R, repo, topic), `factory.comparison.save` (**text**, **title** for a new report or **id** to update, status draft|final, verdict (needed for final), repo, repo_commit), `factory.codegraph.request` (R, repo), `factory.codegraph.save` (**text** = code-graph/1 JSON, repo), `factory.redteam.request` (R, **scope**, repo), `factory.redteam.save` (**scope**, **text**, **tests**{total,failed}, **test_command**, failure_types[], fail_cases, repo, repo_commit), `factory.redteam.rerun` (**run**, **tests**{total,failed}), `factory.skilldiag.add` (**name**, **source**, **diagnosis**).
