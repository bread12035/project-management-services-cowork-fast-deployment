# How each step works, and the JSON shapes

## Step 1: Requirement Input
Save the user's requirement text as a document (`save --step 1`). **Do not rewrite it and do not add anything**; leave what is unclear for Step 2. No skill is used.

## Step 2: Grill-me (load grill-me)
- Ask one question at a time; give your recommended answer and the reason with every question (`ask --recommend`), optionally with options (`--options a,b`).
- Run `answer` as soon as the user answers. If the user says "skip Q3", run `skip`.
- When no question is open and nothing is vague, run `done` (unanswered questions block it unless `--force`).

## Step 3: Acceptance Criteria (load /set-acceptance-criteria)
- The skill decides the format; this step only records it. From the requirement and the grill answers list **feature** and **system** criteria with `ac-add --kind feature|system --text ... --steps "run X|read Y|check Z" --checker code|llm_rubric|human --from Goal,Context,Constraints`; add `--rubric '{"pass":"...","fail":"...","unknown":"..."}'` when the checker is `llm_rubric`. Ids are `F01`, `F02` ... and `S01`, `S02` ...; at most 20 (`factory.max_criteria` in `pm/config.json`).
- Follow the skill's rules: one behavior per criterion, a number or a clear condition as the threshold, results not paths; at least one "must not happen" criterion for every prohibition in the constraints.
- Confirm them one by one with the user: `ac-set --id F01 --status confirmed`; drop with `--status dropped`; agree with all of them via `ac-confirm`.
- `done` is refused while a live criterion has no `steps`, `checker`, `rubric` (for `llm_rubric`) or `from` (add `--force` only when the user agrees).
- `done` is also where `specs/factory/<R-id>/feature_list.json` is final: a JSON array in the format of `/set-acceptance-criteria` (`id`, `category` feature|system, `description`, `steps`, `checker`, `rubric`, `from`, `passes: false`), confirmed criteria only. `code-start` tells the agent to copy it to `docs/feature_list.json` of the code repo.

## Step 4: Spec (combine)
- No skill. Run `context --step 4` first: it lists the requirement text, the grill Q&A, the criteria and the **spec template**.
- Write the spec with the sections of the template, in its order. Goal and scope come from the requirement; the decision log is the grill Q&A copied as it is (do not change what it decided); every AC gets its own section under the acceptance criteria heading (an AC with no section was missed); what is undecided goes into "To clarify".
- The section names follow the `plan.md` of ryan-coding-skills, so the Final Spec can later be used as `docs/plan.md` of the code repo.
- `save --step 4 --file spec.md`; every save bumps the version (`cf_steps.version`).

## Step 5: Doc Review (load elephant-goldfish-doc-reviewer)
- Review `04-spec.md`; add each finding with `review-add --body ... --severity must|should|nit --skill ...` (use `--round new` for the next round). If a review found nothing, run `review-add --clean`.
- The user decides: `review-set --id N --status adopted|dismissed` ("Adopt suggestion 2" / "Dismiss suggestion 3" in the chat).
- You improve the spec for the adopted ones: `save --step 4 --text ... --applies N,M` (those findings become "in the spec"), then run the next round until nothing is open. Then `done`.

## Step 6: Final Spec
- No skill. `save --step 6 --from-spec` (the current spec becomes the final version) or paste the full text. Keep the section names of the spec template (`context --step 6` prints it).
- **Approve** (the user says it; `approve --gate spec`): registers the approved spec (`factory-<R-id>` in `specs`), finishes Step 6 and starts Step 7 by itself.

## Step 7: Architecture + Feature Map
Run `context --step 7` first. Both must exist before `approve --gate design`.

`map-set --file map.json` (the Feature Map, written to `features` and `feature_deps`):
```json
{"features": [
  {"key": "a", "title": "Job Card list", "summary": "...", "ac": ["AC-1"]},
  {"key": "b", "title": "Performance", "parent": "a", "needs": ["a"], "ac": ["AC-2"]}
]}
```
`key` only counts inside this JSON; `parent` (the hierarchy) and `needs` (build order, a list) can be a key or an existing F number; `ac` lists acceptance criteria ids (checked; a criterion no feature covers raises a warning). Use `--replace` to redo it.

`arch-set --file arch.json` (the architecture, written to the arch tables):
```json
{"diagram": {"title": "...", "skill": "diagram-design", "path": "arch/diagrams/x.html"},
 "nodes": [{"id": 1, "name": "Cowork", "kind": "self", "col": 0, "descr": "..."}],
 "edges": [{"src": 1, "dst": 2, "label": "ops", "style": "solid"}],
 "assess": [{"feature": "a", "verdict": "ok", "rationale": "...", "nodes": ["1"]}]}
```
`name` is the short outline shown in the box (a few words); put the details in `descr`, which the page shows only after a click. `kind`: self / infra / external; `col` and `y` set the position (`y` is automatic when left out); `verdict`: ok / ok_optimize / adjust / gap.

**Approve** (`approve --gate design`): finishes Step 7 and starts Step 8 by itself.

## Step 8: Job Cards + Timeline (no skill)
`jobs-set --file jobs.json [--start 2026-12-10] [--replace]`:
```json
{"cards": [
  {"key": "j1", "title": "Create the schema", "stage": "Build", "skill": "ryan-coding-skills", "workdays": 2, "features": ["a"], "ac": ["AC-1"]},
  {"key": "j2", "title": "Performance tuning", "stage": "Build", "workdays": 3, "after": ["j1"], "features": ["b"], "ac": ["AC-2"]}
]}
```
- `stage`: Requirements / Design / Build / Refactor / Test / Verify; the cards in `after` must come first.
- Without dates the Timeline is scheduled from `workdays` and `after` (working days only, minus `holidays`); `start_date` / `end_date` can also be given.
- Every AC must land on at least one card; test and verify cards come after the build cards. When done, run `done`; the requirement becomes `done`.
