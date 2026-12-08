"""Report metrics (scripts compute the facts; advice is produced separately by the agent). Read-only."""
import json
from datetime import date, timedelta

import common

STAGES = ["Requirements", "Design", "Build", "Refactor", "Test", "Verify"]


def _rnd(x):
    return int(x + 0.5)


def workdays(t, hol):
    if t["start_date"] and t["end_date"]:
        return common.count_workdays(date.fromisoformat(t["start_date"]), date.fromisoformat(t["end_date"]), hol)
    return 0


def compute(cx, cfg=None, today=None):
    cfg = cfg if cfg is not None else common.config()
    today = today or common.today()
    t0 = date.fromisoformat(today)
    hol = set(cfg.get("holidays", []))
    method = cfg.get("completion_method", "average")
    tasks = common.fetch(cx, "SELECT * FROM tasks ORDER BY id")
    deps = {}
    for r in cx.execute("SELECT task_id, depends_on FROM task_deps"):
        deps.setdefault(r[0], []).append(r[1])
    by = {t["id"]: t for t in tasks}
    succ = {}
    for t, ds in deps.items():
        for d in ds:
            succ.setdefault(d, []).append(t)
    for t in tasks:
        t["wd"] = workdays(t, hol)

    def comp_m(ts, m):
        if not ts:
            return 0
        if m == "weighted" and sum(t["wd"] for t in ts):
            return sum(t["pct"] * t["wd"] for t in ts) / sum(t["wd"] for t in ts)
        return sum(t["pct"] for t in ts) / len(ts)

    def comp(ts):
        return comp_m(ts, method)

    undone = [t for t in tasks if t["status"] != "done"]
    expected = max((t["end_date"] for t in undone if t["end_date"]), default=None)
    # ---- risks (task level, counted in the KPI) ----
    risks = []
    for t in undone:
        if t["end_date"] and date.fromisoformat(t["end_date"]) < t0:
            risks.append({"rule": "overdue", "tasks": [t["id"]], "title": f"{t['id']} is {(t0 - date.fromisoformat(t['end_date'])).days} days overdue",
                          "detail": f"Planned to end {t['end_date']}, now at {t['pct']}%."})
        for d in deps.get(t["id"], []):
            p = by[d]
            if p["status"] != "done" and p["end_date"] and t["start_date"] and p["end_date"] >= t["start_date"]:
                risks.append({"rule": "prereq_delay", "tasks": [t["id"], d], "title": f"Prerequisite {d} of {t['id']} will be late",
                              "detail": f"{d} is planned to end {p['end_date']}, after {t['id']} starts on {t['start_date']}."})
        if t["end_date"] and 0 <= (date.fromisoformat(t["end_date"]) - t0).days <= 3 and t["pct"] < 50:
            risks.append({"rule": "due_soon", "tasks": [t["id"]], "title": f"{t['id']} is due within 3 days but under 50% done",
                          "detail": f"Due {t['end_date']}, now at {t['pct']}%."})
        if t["approval"] == "pending":
            wait = (t0 - date.fromisoformat(t["approval_at"])).days if t["approval_at"] else 0
            nxt = succ.get(t["id"], [])
            blk = ", ".join(f"{s} ({by[s]['stage']})" for s in nxt)
            risks.append({"rule": "approval_pending", "tasks": [t["id"]] + nxt, "title": f"{t['id']} has waited {wait} days for approval",
                          "detail": (f"Without approval, {blk} cannot start." if nxt else "It moves to done only after you approve it.")})
        if not t["owner"]:
            risks.append({"rule": "no_owner", "tasks": [t["id"]], "title": f"{t['id']} has no owner", "detail": "Please assign an owner."})
    doing_by_spec = {}
    for t in tasks:
        if t["status"] == "doing" and t["spec_id"]:
            doing_by_spec.setdefault(t["spec_id"], []).append(t["id"])
    for spec, ids in doing_by_spec.items():
        if len(ids) > 1:
            risks.append({"rule": "same_spec", "tasks": ids, "title": ", ".join(ids) + " change data at the same time",
                          "detail": f"{len(ids)} tasks in progress all change things under the {spec} spec and may conflict."})
    # ---- reminders (cross-module signals, not counted in the risk number) ----
    reminders = []
    feats = {r["id"]: r for r in common.fetch(cx, "SELECT * FROM features")}
    needs = {}
    for f, d in cx.execute("SELECT feature_id, depends_on FROM feature_deps"):
        needs.setdefault(f, []).append(d)
    ftasks = {}
    for f, t in cx.execute("SELECT feature_id, task_id FROM feature_tasks"):
        ftasks.setdefault(f, []).append(t)
    for fid, f in feats.items():
        undone_up = [u for u in needs.get(fid, []) if feats[u]["status"] != "done"]
        if f["status"] in ("todo", "draft") and ftasks.get(fid) and undone_up:
            reminders.append({"kind": "blocked", "text": f"{fid} {f['title']} is blocked by unfinished features: " +
                              ", ".join(f"{u} ({feats[u]['status']})" for u in undone_up)})
    for r in cx.execute("SELECT * FROM requests WHERE status NOT IN ('done','abandoned') ORDER BY id").fetchall():
        n = cx.execute("SELECT COUNT(*) FROM request_items WHERE request_id=? AND kind='open' AND status='active'", (r["id"],)).fetchone()[0]
        if n and r["status"] in ("spec", "review"):
            reminders.append({"kind": "open_questions", "text": f"{r['id']} {r['title']} is in {r['status']} but still has {n} open questions"})
        bad = cx.execute("SELECT COUNT(*) FROM review_findings f JOIN doc_reviews d ON d.id=f.review_id "
                         "WHERE d.request_id=? AND f.status IN ('open','accepted') AND f.severity IN ('blocker','major')", (r["id"],)).fetchone()[0]
        if bad:
            reminders.append({"kind": "review_findings", "text": f"{r['id']} has {bad} blocker/major review findings not yet fixed"})
        if r["status"] == "review":
            last = cx.execute("SELECT doc_hash, status FROM doc_reviews WHERE request_id=? ORDER BY id DESC LIMIT 1", (r["id"],)).fetchone()
            if last and last["status"] == "done" and last["doc_hash"] != r["spec_hash"]:
                reminders.append({"kind": "review_stale", "text": f"The spec of {r['id']} changed since its last review"})
            if last and last["status"] == "requested":
                reminders.append({"kind": "review_waiting", "text": f"A review of {r['id']} was requested and is waiting for the agent"})
    vmap = {"adjust": "needs adjustment", "gap": "gap", "ok_optimize": None, "ok": None}
    for a in cx.execute("SELECT * FROM arch_assessments").fetchall():
        if vmap.get(a["verdict"]):
            reminders.append({"kind": "arch", "text": f"{a['feature_id']} architecture assessment: {vmap[a['verdict']]} ({a['rationale']})"})
        if a["stale"]:
            reminders.append({"kind": "arch_stale", "text": f"The architecture assessment of {a['feature_id']} is stale (infra changed); re-assess it"})
    # ---- next steps ----
    nxt = []
    for t in undone:
        if t["approval"] == "pending":
            s = succ.get(t["id"], [])
            nxt.append(f"Approve {t['id']} {t['title']}" + (f" (unblocks {', '.join(s)})" if s else ""))
    for t in undone:
        if t["status"] in ("backlog", "todo") and deps.get(t["id"]):
            waiting = [d for d in deps[t["id"]] if by[d]["status"] != "done"]
            if waiting and t["start_date"] and date.fromisoformat(t["start_date"]) - t0 <= timedelta(days=14):
                nxt.append(f"When {', '.join(waiting)} is done, let {t['owner'] or 'the owner'} start {t['id']} {t['title']}")
    for s in cx.execute("SELECT * FROM specs WHERE kind IN ('openspec','request') AND status='draft' ORDER BY id").fetchall():
        starts = [by[t]["start_date"] for t in by if by[t]["spec_id"] == s["id"] and by[t]["start_date"] and by[t]["status"] != "done"]
        if starts:
            nxt.append(f"Review the {s['id']} spec before {min(starts)[5:].replace('-', '/')}")
    advice = common.fetch(cx, "SELECT * FROM design_advice ORDER BY id")
    return {
        "as_of": today,
        "kpi": {"completion": _rnd(comp(tasks)), "method": method,
                "completion_average": _rnd(comp_m(tasks, "average")), "completion_weighted": _rnd(comp_m(tasks, "weighted")), "total": len(tasks),
                "done": sum(1 for t in tasks if t["status"] == "done"), "review": sum(1 for t in tasks if t["status"] == "review"),
                "expected_finish": expected, "on_track": not any(r["rule"] in ("overdue", "prereq_delay") for r in risks),
                "risks": len(risks)},
        "stages": [{"stage": s, "pct": _rnd(comp([t for t in tasks if t["stage"] == s])), "n": sum(1 for t in tasks if t["stage"] == s),
                    "pct_average": _rnd(comp_m([t for t in tasks if t["stage"] == s], "average")),
                    "pct_weighted": _rnd(comp_m([t for t in tasks if t["stage"] == s], "weighted"))} for s in STAGES],
        "risks": risks, "reminders": reminders, "advice": advice, "next": nxt,
    }


def to_markdown(r):
    k = r["kpi"]
    L = [f"# Project report (as of {r['as_of']})", "", "## Facts (generated by the script)", "",
         f"- Overall completion: **{k['completion']}%** (method: {'simple average' if k['method'] == 'average' else 'weighted by workdays'})",
         f"- Done tasks: {k['done']} / {k['total']} ({k['review']} in Review)",
         f"- Expected finish: {k['expected_finish'] or '-'} ({'on track' if k['on_track'] else 'at risk of delay'})",
         f"- Risks: {k['risks']}", "", "### Progress by stage", ""]
    L += [f"- {s['stage']}: {s['pct']}% ({s['n']} tasks)" for s in r["stages"]]
    L += ["", "### Risks and blockers", ""] + ([f"- **{x['title']}**: {x['detail']}" for x in r["risks"]] or ["- None"])
    L += ["", "### Other reminders (not counted as risks)", ""] + ([f"- {x['text']}" for x in r["reminders"]] or ["- None"])
    L += ["", "### Next steps", ""] + ([f"- {x}" for x in r["next"]] or ["- None"])
    L += ["", "## Advice (generated by the agent; drafts need your adoption)", ""]
    L += [f"- #{a['id']} {'(adopted)' if a['approved'] else '(draft)'} [{a['source_skill']}] {a['body']}" for a in r["advice"]] or ["- None"]
    return "\n".join(L) + "\n"
