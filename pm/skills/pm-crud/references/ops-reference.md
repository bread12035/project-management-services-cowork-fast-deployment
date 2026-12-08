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
`feature.add` (**title**, summary, status, spec_id, parent, depends[], tasks[], request, id), `feature.set` (**id**, title / summary / status / spec_id / parent_id / request_id, expect), `feature.remove` (**id**, **confirm: true**; refuses while sub-features or dependents exist), `feature.dep.add` / `feature.dep.remove` (**feature**, **after**; cycles rejected), `feature.tasks` (**id**, add[], remove[])

## Request & Design
`request.start` (**title**, feature, runner, skills{}), `request.set` (**id**, title / feature_id / status / runner, expect), `request.source.add` (**request**, **kind** urd|conversation, **title**, **text**), `request.source.remove` (**id**), `request.ask` (**request**, **question**, options[]), `request.answer` (**request**, **seq**, **answer**), `request.skip` (**request**, **seq**), `request.item` (**request**, **kind** goal|decision|open, **text**, from_seq), `request.skill` (**request**, **role** clarify|design|review, **skill**), `request.spec.set` (**request**, **body**), `request.design` (R, **request**, skill), `request.review` (**request**, skill; needs a spec), `request.review.add` (**request**, **verdict**, **summary**, report, findings[]), `finding.set` (**id**, **status** open|accepted|rejected|fixed, expect), `request.propose` (**request**, **temp_id**, **title**, parent, depends[], summary), `request.proposal` (**request**, **temp_id**, **decision** accept|reject), `request.finish` (**request**; accepted proposals become features)

## Architecture
`arch.node.add` / `set` / `remove`, `arch.edge.add` / `remove`, `arch.diagram.set`, `arch.assess` (**feature**, **diagram**, **verdict** ok|ok_optimize|adjust|gap, **rationale**, nodes[], infra[]), `arch.reassess` (R), `arch.design` (R, diagram, request, skill, draw_skill), `arch.redraw` (R, **diagram**, skill), `asset.register` (**file**, **kind** drawing_skill|design_skill|reference), `asset.select` (**id**; one drawing skill and one design skill selected at a time; references toggle with `selected`), `asset.set` (**id**, note), `infra.sync` (**file**), `infra.apply` / `infra.dismiss` (ids[], omitted = all)
