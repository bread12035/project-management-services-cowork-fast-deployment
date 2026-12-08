"""Sample data (Appendix B). Used only by init_db.py --sample: the only place allowed to write data directly,
and only into a freshly created empty database (rev=0). Everything here is sample data."""
import json

import common

T = "2026-"


def d(md):
    return T + md.replace("/", "-")


TASKS = [
    # id, stage, title, owner, skill, spec, deps, start, end, status, pct
    ("T-101", "Requirements", "Request intake and Grill-me clarification", "You + Claude", None, None, [], "11/24", "11/26", "done", 100),
    ("T-102", "Requirements", "OpenSpec: notification API spec", "You + Claude", None, "notify-api", ["T-101"], "11/27", "12/02", "done", 100),
    ("T-103", "Design", "System design: Outbox and event bus", "Claude", "plan-system-design", None, ["T-102"], "12/03", "12/09", "review", 80),
    ("T-104", "Build", "SQLite schema and migrations", "You", None, "notify-api", ["T-102"], "12/04", "12/11", "doing", 50),
    ("T-105", "Build", "Notification sender module", "Claude", None, "notify-api", ["T-102"], "12/04", "12/17", "doing", 25),
    ("T-106", "Build", "Retry and idempotency handling", "Claude", None, "REQ-1", ["T-104"], "12/14", "12/18", "todo", 0),
    ("T-107", "Refactor", "Split the legacy NotifyManager", "Claude", "plan-system-design", "refactor-notify", ["T-103"], "12/17", "12/24", "todo", 0),
    ("T-108", "Test", "Unit tests and requirement coverage", "Claude", None, None, ["T-105"], "12/18", "12/24", "todo", 0),
    ("T-109", "Verify", "Semgrep scan and security review", "Claude", "code-sanity-security-check", None, ["T-105"], "12/22", "12/25", "backlog", 0),
    ("T-110", "Verify", "Verification report verification.md", "You", None, None, ["T-109"], "12/28", "12/31", "backlog", 0),
]

FEATURES = [  # id, parent, title, status, spec, summary, request
    ("F1", None, "Notification delivery", "doing", None, "When an order changes state, deliver a notification to the channel the user chose.", None),
    ("F2", None, "Order event bus", "doing", None, "The order and its notification are written in one transaction, then an event is published.", None),
    ("F3", None, "Notification templates", "todo", None, "Message templates and their variables.", None),
    ("F4", None, "Monitoring and alerts", "todo", None, "Metrics and alerting for delivery health.", None),
    ("F1-1", "F1", "Email channel", "done", "notify-api", "Sent through the company SMTP relay.", None),
    ("F1-2", "F1", "Slack channel", "doing", None, "Track Slack rate limits and resends on their own.", None),
    ("F1-3", "F1", "Retry and idempotency", "draft", "REQ-1", "Failed sends are retried up to 3 times; a retry never produces a second message.", "REQ-1"),
    ("F1-2-1", "F1-2", "Slack channel routing", "draft", None, "Split out of the intake of REQ-2.", "REQ-2"),
    ("F2-1", "F2", "Outbox write", "review", None, "Order and outbox rows are written in one database transaction.", None),
    ("F2-2", "F2", "Event replay", "todo", None, None, None),
    ("F3-1", "F3", "Multi-language", "todo", None, None, None),
]
FEATURE_DEPS = [("F1-3", "F1-1"), ("F1-3", "F1-2"), ("F1-3", "F2-1"), ("F2-2", "F2-1"), ("F4", "F1-3"), ("F4", "F2-2")]
FEATURE_TASKS = [("F1-1", "T-102"), ("F1-2", "T-105"), ("F2-1", "T-103"), ("F2-1", "T-104"), ("F1-3", "T-106")]

ADVICE = [  # task, spec, request, body
    ("T-103", None, None, "Outbox pattern: write the order and its notification in one transaction, so a successful order never loses its notification."),
    ("T-107", "refactor-notify", None, "Deep module: expose only send() and hide the channel details inside, so adding a channel never touches callers."),
    (None, None, "REQ-1", "Idempotency key: every notification carries a notification_id; retries de-duplicate on it, so no second message is sent."),
    (None, None, "REQ-1", "Keep the retry table small: index on (next_attempt_at) and delete rows after the final state, or the worker scan slows down."),
]

ARCH_NODES = [  # id, name, descr, kind, col, y(center), infra
    ("1", "Order API", "Ours · places orders", "self", 0, 110, None),
    ("2", "Outbox table", "Ours · same-transaction write", "self", 0, 240, None),
    ("3", "Outbox relay", "Ours · polls and publishes", "self", 0, 370, None),
    ("4", "Internal MQ", "Company · event bus", "infra", 1, 370, "mq"),
    ("5", "Notify worker", "Ours · consumes and sends", "self", 2, 370, None),
    ("6", "Retry table", "Ours · failed sends", "self", 2, 520, None),
    ("7", "Monitoring platform", "Company · metrics and alerts", "infra", 2, 220, "monitor"),
    ("8", "SMTP relay", "Company · sends email", "infra", 3, 290, "smtp"),
    ("9", "Slack gateway", "Company · forwards to Slack", "infra", 3, 450, "slack-gw"),
    ("10", "Email recipient", "External", "external", 4, 290, None),
    ("11", "Slack workspace", "External", "external", 4, 450, None),
]
ARCH_EDGES = [("1", "2", "same transaction", "solid"), ("2", "3", "poll", "solid"), ("3", "4", "publish", "solid"),
              ("4", "5", "consume", "solid"), ("5", "8", None, "solid"), ("5", "9", None, "solid"),
              ("8", "10", "send", "solid"), ("9", "11", "send", "solid"), ("5", "7", "metrics", "solid"),
              ("5", "6", "failure", "dashed"), ("6", "5", "retry <= 3 times", "dashed")]
INFRA = [  # id, name, provider, version, updated_on
    ("mq", "Internal MQ", "Platform team", "v3.1", "2026-11-10"),
    ("slack-gw", "Slack gateway", "Platform team", "v1.4", "2026-11-05"),
    ("smtp", "SMTP relay", "IT", "v2.0", "2026-11-18"),
    ("vault", "Secret vault", "Security", "v5", "2026-10-30"),
    ("monitor", "Monitoring platform", "SRE", "v4.1", "2026-11-22"),
]
ASSESS = [
    ("F1-3", "ok_optimize", ["5", "6"], ["mq"],
     "The internal MQ had no delayed messages, so a retry table of our own was chosen, matching the decision in REQ-1. MQ v3.2 adds delayed messages; consider switching."),
    ("F2-1", "ok", ["1", "2", "3"], [], "The order and the outbox row are written in one database transaction; the current database supports this."),
    ("F1-2", "adjust", ["9"], ["slack-gw"], "The gateway moves from v1.4 to v2.0 with a different token flow; the worker must change with it."),
    ("F4", "gap", ["7"], ["monitor"], "Metrics must use the platform's format, and alert rules must be requested from SRE; nobody owns this yet."),
]

URD1 = """Order Notification Service - URD v0.3 (excerpt)

R1. When an order changes state, the user must receive a notification on the channel they chose (Email or Slack).
R2. A failed delivery must be retried automatically, and the user must never receive the same notification twice.
R3. Operations must be told when a notification still fails after all retries.
R4. About 50,000 notifications per day, with a peak on the hour.
"""
CONV1 = """You: What should happen when Slack is down for an hour?
Claude: Failed sends need to wait somewhere and be retried. The question is how many times, and where they wait.
You: Three tries is enough. I would rather keep our own table than depend on the MQ dead-letter queue right now.
Claude: Then every retry must be safe to repeat. Do you already have an id per notification?
You: Yes, notification_id from the create call.
"""
URD2 = """Slack routing note (from the support team)

Different order types should go to different Slack channels (for example #orders-vip and #orders-standard). Routing rules should be editable without a deploy.
"""
QA = [  # seq, question, options, answer, status
    (1, "On a retry, how do we make sure the same notification is never sent twice?", None,
     "Every notification carries a notification_id; retries de-duplicate on it", "answered"),
    (2, "How many times should a failed send be retried?", None, "3 times", "answered"),
    (3, "Where do failed sends wait for the retry: the internal MQ's dead-letter queue, or a retry table of our own?",
     ["Reuse the MQ dead-letter queue", "Own retry table", "List the differences first"],
     "Own retry table for now; revisit the DLQ later", "answered"),
    (4, "Is the limit of 3 per notification or per channel? For example, if Email fails 3 times, may Slack still try 3 times?",
     ["3 per notification in total", "3 per channel"], None, "open"),
]
ITEMS = [("goal", "F1-3 Retry and idempotency: failed sends are retried automatically and never produce a second message.", None),
         ("decision", "Use our own retry table; no DLQ for now", 3), ("decision", "Retry at most 3 times", 2),
         ("decision", "De-duplicate on notification_id", 1),
         ("open", "Is the limit of 3 per notification or per channel", 4), ("open", "Fixed or growing interval between retries", None),
         ("open", "Should a person be alerted after the 3rd failure", None), ("open", "How long to keep retry-table rows", None)]
SPEC_BODY = """## Requirements
- A failed send is retried up to 3 times. [URD-1 R2, Q2]
- Retries de-duplicate on `notification_id`, so a retry never produces a second message. [URD-1 R2, Q1]
- After the 3rd failure the notification is marked `failed`. [URD-1 R3]

## Design
- Failed sends are written to our own retry table; the internal MQ dead-letter queue is not used for now. [Q3]
- The notify worker reads due rows from the retry table and calls the channel sender; `notification_id` is the idempotency key.
- The retry table keeps one row per notification and channel, with `attempts` and `next_attempt_at`.

## Acceptance criteria
- The 3rd failure marks the notification `failed`
- Retrying the same `notification_id` never produces a second message
"""
REVIEW_REPORT = """The spec is short and mostly consistent with the clarification. Two things block a reliable test: the retry limit scope (Q4) and the missing alert after the last retry. Everything else is wording."""
FINDINGS = [  # severity, section, finding, suggestion, status
    ("major", "Requirements", "The retry limit scope is still open (Q4), so the acceptance criteria cannot be tested.",
     "Decide Q4 and state the rule in one sentence under Requirements.", "open"),
    ("minor", "Design", "Retention of the retry table is not specified.",
     "Add a retention period (for example 7 days) or mark it explicitly out of scope.", "accepted"),
    ("minor", "Acceptance criteria", "No criterion covers the alert after the last retry (URD-1 R3).",
     "Add: after the 3rd failure an alert reaches the on-call channel.", "open"),
    ("nit", "Requirements", "The words 'resend' and 'retry' are mixed.", "Use 'retry' everywhere.", "fixed"),
    ("minor", "Design", "Consider a circuit breaker for long channel outages.", "Out of scope for this release; note it as future work.", "rejected"),
]
INFRA_UPDATES = [("mq", "v3.2", "2026-12-03", "Adds delayed messages"), ("slack-gw", "v2.0", "2026-12-05", "New token flow")]


STAMPS = ("created_at", "updated_at", "asked_at", "assessed_at", "fetched_at", "applied_at", "added_at", "requested_at", "at")


def load(cx):
    root = common.root()
    cx.execute("BEGIN IMMEDIATE")
    started = cx.execute("SELECT datetime('now','localtime', '-1 minute')").fetchone()[0]
    # ---- specs first (tasks refer to them); hashes are filled in at the end from the files ----
    for sid, kind, status, path in [("notify-api", "openspec", "active", "specs/openspec/notify-api/spec.md"),
                                    ("refactor-notify", "openspec", "draft", "specs/openspec/refactor-notify/spec.md")]:
        cx.execute("INSERT INTO specs(id, kind, path, status, version) VALUES (?,?,?,?,1)", (sid, kind, path, status))
    cx.execute("INSERT INTO specs(id, kind, path, status, version) VALUES ('REQ-1','request','specs/requests/REQ-1/spec.md','draft',1)")
    # ---- requests (features and advice refer to them) ----
    cx.execute("INSERT INTO requests(id, title, feature_id, status, spec_body, spec_path, runner, created_at) VALUES (?,?,?,?,?,?,?,?)",
               ("REQ-1", "Retry and idempotency", "F1-3", "review", SPEC_BODY, "specs/requests/REQ-1/spec.md", "cowork", "2026-12-05 09:30:00"))
    cx.execute("INSERT INTO requests(id, title, feature_id, status, runner, created_at) VALUES (?,?,?,?,?,?)",
               ("REQ-2", "Slack channel routing", "F1-2-1", "intake", "cowork", "2026-12-07 15:10:00"))
    for rid in ("REQ-1", "REQ-2"):
        for role, skill in (("clarify", "grill-me"), ("design", "plan-system-design"), ("review", "elephant-goldfish-doc-reviewer")):
            cx.execute("INSERT INTO request_skills(request_id, role, skill) VALUES (?,?,?)", (rid, role, skill))
    for rid, kind, title, body in [("REQ-1", "urd", "Order Notification Service URD v0.3 (excerpt)", URD1),
                                   ("REQ-1", "conversation", "Planning chat, 2026-12-05 (excerpt)", CONV1),
                                   ("REQ-2", "urd", "Slack routing note from support", URD2)]:
        n = cx.execute("SELECT COUNT(*) FROM request_sources WHERE request_id=? AND kind=?", (rid, kind)).fetchone()[0] + 1
        cx.execute("INSERT INTO request_sources(request_id, kind, title, body, path, hash, added_at) VALUES (?,?,?,?,?,?,?)",
                   (rid, kind, title, body, f"specs/requests/{rid}/backup/{'urd' if kind == 'urd' else 'conversation'}-{n}.md",
                    common.text_hash(body), "2026-12-05 09:40:00"))
    for seq, q, opts, ans, st in QA:
        cx.execute("INSERT INTO request_questions(request_id, seq, question, options, answer, status, answered_at) VALUES ('REQ-1',?,?,?,?,?,?)",
                   (seq, q, json.dumps(opts) if opts else None, ans, st, "2026-12-05 10:00:00" if ans else None))
    for kind, text, seq in ITEMS:
        cx.execute("INSERT INTO request_items(request_id, kind, text, from_seq) VALUES ('REQ-1',?,?,?)", (kind, text, seq))
    for tid, title, summ in [("F1-3-1", "Retry policy", "Interval and count rules"), ("F1-3-2", "Idempotency-key de-duplication", "De-duplicate on notification_id"),
                             ("F1-3-3", "Failure alert", "Alert a person after the last retry")]:
        cx.execute("INSERT INTO request_proposals(request_id, temp_id, title, summary, parent_id, depends_on) VALUES ('REQ-1',?,?,?,'F1-3','[]')", (tid, title, summ))
    cur = cx.execute("INSERT INTO doc_reviews(request_id, skill, status, doc_hash, verdict, summary, report, report_path, requested_at, completed_at) "
                     "VALUES ('REQ-1','elephant-goldfish-doc-reviewer','done','pending-hash','revise',?,?,?,?,?)",
                     ("Consistent with the clarification, but the retry limit scope and the alert after the last retry must be settled before the spec can be tested.",
                      REVIEW_REPORT, "specs/requests/REQ-1/reviews/review-1.md", "2026-12-06 14:00:00", "2026-12-06 14:20:00"))
    for sev, sec, fnd, sug, st in FINDINGS:
        cx.execute("INSERT INTO review_findings(review_id, severity, section, finding, suggestion, status) VALUES (?,?,?,?,?,?)",
                   (cur.lastrowid, sev, sec, fnd, sug, st))
    # ---- tasks ----
    for tid, stage, title, owner, skill, spec, deps, s, e, status, pct in TASKS:
        cx.execute("INSERT INTO tasks(id, title, stage, status, owner, skill, spec_id, start_date, end_date, pct) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (tid, title, stage, status, owner, skill, spec, d(s), d(e), pct))
    for tid, *_rest in TASKS:
        for dep in _rest[5]:
            cx.execute("INSERT INTO task_deps(task_id, depends_on) VALUES (?,?)", (tid, dep))
    cx.execute("UPDATE tasks SET approval='pending', approval_at='2026-12-05' WHERE id='T-103'")
    cx.execute("UPDATE tasks SET handoff_to='Colleague A', handoff_state='pending' WHERE id='T-105'")
    for tid, spec, req, body in ADVICE:
        cx.execute("INSERT INTO design_advice(task_id, spec_id, request_id, body, source_skill, approved) VALUES (?,?,?,?,?,0)",
                   (tid, spec, req, body, "plan-system-design"))
    # ---- Feature Map ----
    for fid, parent, title, status, spec, summ, req in FEATURES:
        cx.execute("INSERT INTO features(id, parent_id, title, summary, status, spec_id, request_id, created_by) VALUES (?,?,?,?,?,?,?,?)",
                   (fid, None, title, summ, status, spec, req, "sample"))
    for fid, parent, *_ in FEATURES:                         # parents after all rows exist
        if parent:
            cx.execute("UPDATE features SET parent_id=? WHERE id=?", (parent, fid))
    for f, dep in FEATURE_DEPS:
        cx.execute("INSERT INTO feature_deps(feature_id, depends_on) VALUES (?,?)", (f, dep))
    for f, t in FEATURE_TASKS:
        cx.execute("INSERT INTO feature_tasks(feature_id, task_id) VALUES (?,?)", (f, t))
    # ---- derived request files (spec.md, backups, review report), rendered exactly like the ops do ----
    import ops_request
    spec_text = ops_request.render_spec(cx, "REQ-1")
    cx.execute("UPDATE requests SET spec_hash=? WHERE id='REQ-1'", (common.text_hash(spec_text),))
    cx.execute("UPDATE doc_reviews SET doc_hash=? WHERE id=?", (common.text_hash(spec_text), cur.lastrowid))
    for rid in ("REQ-1", "REQ-2"):
        for rel, text in ops_request.all_files(cx, rid).items():
            p = ops_request.req_dir(rid) / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
    for sid2, path in cx.execute("SELECT id, path FROM specs").fetchall():
        p = root / path
        if p.exists():
            cx.execute("UPDATE specs SET hash=? WHERE id=?", (common.file_hash(p), sid2))
    # ---- architecture ----
    for i, name, prov, ver, upd in INFRA:
        cx.execute("INSERT INTO infra_components(id, name, provider, version, updated_on, synced_at) VALUES (?,?,?,?,?,?)",
                   (i, name, prov, ver, upd, "2026-12-05 09:00:00"))
    for comp, ver, upd, note in INFRA_UPDATES:
        cx.execute("INSERT INTO infra_updates(component_id, new_version, new_updated_on, change_note, fetched_at) VALUES (?,?,?,?,'2026-12-05 09:00:00')",
                   (comp, ver, upd, note))
    cx.execute("INSERT INTO infra_syncs(at, source, summary) VALUES ('2026-12-05 09:00:00','arch/reference/infra-catalog.json','sample data: 2 updates pending')")
    cx.execute("INSERT INTO arch_diagrams(id, feature_id, title, skill, status) VALUES ('arch-f1','F1','F1 Notification delivery · system architecture','diagram-design','active')")
    for i, name, descr, kind, col, y, infra in ARCH_NODES:
        cx.execute("INSERT INTO arch_nodes(diagram_id, id, name, descr, kind, col, y, infra_id) VALUES ('arch-f1',?,?,?,?,?,?,?)",
                   (i, name, descr, kind, col, y, infra))
    for s, e, label, style in ARCH_EDGES:
        cx.execute("INSERT INTO arch_edges(diagram_id, src, dst, label, style) VALUES ('arch-f1',?,?,?,?)", (s, e, label, style))
    for fid, verdict, nodes_, infra_, why in ASSESS:
        cx.execute("INSERT INTO arch_assessments(feature_id, diagram_id, verdict, rationale, node_ids, infra_ids, skill) VALUES (?,'arch-f1',?,?,?,?,'plan-system-design')",
                   (fid, verdict, why, json.dumps(nodes_), json.dumps(infra_)))
    for kind, name, path, note, sel in [
            ("drawing_skill", "diagram-design", "arch/skills/diagram-design/SKILL.md", "Architecture, flow and sequence diagrams as editable files", 1),
            ("drawing_skill", "flow-chart-drawing", "arch/skills/flow-chart-drawing/SKILL.md", "Grid flow charts: steps on X, environment and owner lanes on Y", 0),
            ("drawing_skill", "tmic-handover-flow-drawing", "arch/skills/tmic-handover-flow-drawing/SKILL.md", "Cross-boundary handover flows: zones, numbered paths, dashed lookups", 0),
            ("design_skill", "plan-system-design", "arch/skills/plan-system-design/SKILL.md", "Deep modules, seams, locks, caching, outbox, saga, scheduling, authN/authZ", 1),
            ("design_skill", "ryan-coding-skills", "arch/skills/ryan-coding-skills/SKILL.md", "Five-stage coding flow; its design stage can also drive the architecture", 0),
            ("reference", "Company infra catalog", "arch/reference/infra-catalog.json", "Components and limits provided internally", 1),
            ("reference", "Architecture pattern list", "arch/reference/patterns.md", "Outbox, Saga, retry, scheduling", 1)]:
        cx.execute("INSERT INTO arch_assets(kind, name, path, hash, selected, note) VALUES (?,?,?,?,?,?)",
                   (kind, name, path, common.file_hash(root / path), sel, note))
    # ---- a few history events (so "recent changes" is not empty; rev stays 0) ----
    for ent, at, who, kind, note in [("T-101", "2026-11-26 17:00:00", "You", "task.set", "status: doing -> done"),
                                     ("T-102", "2026-12-02 17:00:00", "You", "task.set", "status: doing -> done"),
                                     ("T-103", "2026-12-05 11:00:00", "Claude", "task.set", "approval: none -> pending"),
                                     ("REQ-1", "2026-12-05 09:30:00", "You + Claude", "request.start", "started REQ-1 Retry and idempotency"),
                                     ("REQ-1", "2026-12-06 14:20:00", "Claude", "request.review.add", "review #1 done: revise, 5 findings"),
                                     ("T-105", "2026-12-06 15:00:00", "You", "task.set", "handoff_to: None -> Colleague A")]:
        cx.execute("INSERT INTO events(entity, at, who, kind, note) VALUES (?,?,?,?,?)", (ent, at, who, kind, note + " (sample data)"))
    # ---- make the sample deterministic: every timestamp left to the column default gets one fixed stamp ----
    fixed = "2026-12-07 09:00:00"
    for (tbl,) in cx.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
        cols = [c[1] for c in cx.execute(f"PRAGMA table_info({tbl})") if c[1] in STAMPS]
        if cols:
            cx.execute(f"UPDATE {tbl} SET " + ", ".join(f"{c} = CASE WHEN {c} >= ? THEN ? ELSE {c} END" for c in cols), [x for _ in cols for x in (started, fixed)])
    cx.execute("COMMIT")
