# Prototype & Workflow (top of the Feature Map page)

A feature is easier to judge when you can click it or see its process. This box sits **above the Feature Map**. Front end: a clickable multi-page prototype. Back end: the business process as a flowchart. It is a design aid: it changes no code and runs no tests.

## Ask for one
- Chat: "Prototype F1-2", "Workflow F1-2" or "Prototype project" (the whole product). CLI: `factory.py proto-request --scope F1-2|project [--kind frontend|backend]`.
- The op only returns an `agent_todo`. Read the Final Spec and the acceptance criteria of the feature, then **decide the kind**: something the user touches on a screen is frontend; a service, API, job or data rule is backend; both -> save both. Cannot tell -> ask the user.

## Front end: one self-contained HTML file
- Offline and self-contained: inline CSS and a small inline script, fake data only. No external files, no `<iframe>`, no network calls (`fetch`, `XMLHttpRequest`, WebSocket), no access to the parent page. The op refuses these.
- Several pages: mark every screen `<section data-page="id">`, every link or button that opens another page `data-go="id"`, and show one page at a time. The op refuses fewer than 2 pages, a `data-go` that points nowhere, no script, or no navigation.
- Make the main path of each acceptance criterion clickable (forms that validate, lists that filter, empty and error states). At most 600 KB.
- Save: `factory.py proto-save --scope F1-2 --kind frontend --title T [--summary S] --file prototype.html`.

## Back end: a business-process flowchart (`workflow/1` JSON)
```json
{"lanes": [{"id": "user", "name": "Customer"}, {"id": "sys", "name": "Order service"}],
 "steps": [{"id": "a", "lane": "user", "type": "start", "label": "Place order"},
           {"id": "b", "lane": "sys", "type": "decision", "label": "Paid?"},
           {"id": "c", "lane": "sys", "type": "end", "label": "Ship"}],
 "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c", "label": "yes"}]}
```
- Lanes = who or which system does the step (1-8). Step types: `start`, `step`, `decision`, `store`, `external`, `end`. At most 40 steps, labels at most 60 characters.
- Draw the happy path first, then the failure and retry paths the criteria mention. Every edge that leaves a decision carries its condition as the label. A back edge (retry or loop) is drawn dashed.
- The op refuses: no start or no end, a step nobody can reach, a step with no way out, an end with an exit, a decision with fewer than 2 labelled exits, unknown lanes or step ids.
- Save: `factory.py proto-save --scope F1-2 --kind backend --title T [--summary S] --file workflow.json`.

## Where it lives
- `specs/prototypes/<scope>/<kind>/` with `prototype.html` or `workflow.json` and `meta.json` (title, summary, version, sha256, pages or step counts). It is **committed**: it is part of the spec. Saving the same scope and kind again makes version +1; saving identical content changes nothing.
- The page embeds the files. The prototype runs in a sandboxed frame (`sandbox="allow-scripts"`): it cannot reach the page or the network. It is a mock-up with fake data, not the product.
