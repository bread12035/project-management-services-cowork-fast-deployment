# Text shortcuts (`crud.py parse`)

One command per line; anything that cannot be parsed is listed in `unparsed` and never silently ignored.

| You say | Parsed as |
|---|---|
| `T-106 -> doing` (backlog / todo / doing / in-progress / review / done / complete) | `task.set status` |
| `T-106 done` | `task.set status=done` (pct becomes 100) |
| `T-106 progress 60` | `task.set pct=60` |
| `T-106 owner Claude` | `task.set owner` |
| `T-105 delay 3 days` / `advance 2 days` | `task.shift` (working days, cascading) |
| `T-106 schedule 12/10-12/18` | `task.set start_date / end_date` (year = today's) |
| `T-108 after T-105` | `dep.add` |
| `T-103 approve` | `task.set approval=approved` |
| `F1-3 -> doing` (todo / draft / doing / review / done) | `feature.set status` |
| `F1-3 needs F1-1` | `feature.dep.add` |
| `add task: Title; stage=Build; owner=Claude; after=T-105,T-106; start=12/10; end=12/18` | `task.add` (`stage` is required) |
| `add feature: Title; parent=F1; needs=F1-1; summary=...` | `feature.add` |
| `new request: Title; feature=F1-3` | `request.start` |
| `accept finding 3` / `reject finding 3` / `fix finding 3` | `finding.set` |
| `review REQ-1` / `design REQ-1` | `request.review` / `request.design` (R) |
| `adopt advice 2` | `advice.adopt` |
| `expand notify-api` | `spec.expand` (R) |
| `remove T-109` | `task.remove`, but needs the user's confirmation |
