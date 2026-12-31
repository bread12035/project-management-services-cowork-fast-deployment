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
`spec.sync` (W, optional `paths[]`), `spec.expand` (R, **spec**), `view.refresh` (R), `report.refresh` (R)

## Feature Map
`feature.add` (**title**, summary, status, spec_id, parent, depends[], tasks[], id), `feature.set` (**id**, title / summary / status / spec_id / parent_id, expect), `feature.remove` (**id**, **confirm: true**; refuses while sub-features or dependents exist), `feature.dep.add` / `feature.dep.remove` (**feature**, **after**; cycles rejected), `feature.tasks` (**id**, add[], remove[])

## Architecture
`arch.node.add` / `set` / `remove`, `arch.edge.add` / `remove`, `arch.diagram.set`, `arch.assess` (**feature**, **diagram**, **verdict** ok|ok_optimize|adjust|gap, rationale, nodes[]).

## Requirement flow (details in `pm-factory`)
`factory.proto.request` (R) / `factory.proto.save` (Prototype & Workflow), `factory.req.add` / `set`, `factory.step.start` / `reopen` / `done` / `run` / `skills` / `save`, `factory.qa.ask` / `answer` / `skip`, `factory.ac.add` / `set` / `confirm` / `remove`, `factory.review.add` / `set`, `factory.approve` (gate spec|design), `factory.map.set`, `factory.arch.set`, `factory.jobs.set`.

