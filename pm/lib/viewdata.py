"""Builds `pm-data` (the read-only snapshot embedded in view.html). Read-only; the field list is in
pm-view/references/view-data-contract.md."""
import json
from datetime import datetime

import common
import featuremap
import ops_request
import reportcore


def core(cx):
    cfg = common.config()
    hol = set(cfg.get("holidays", []))
    tasks = common.fetch(cx, "SELECT * FROM tasks ORDER BY id")
    deps = {}
    for r in cx.execute("SELECT task_id, depends_on FROM task_deps ORDER BY depends_on"):
        deps.setdefault(r[0], []).append(r[1])
    for t in tasks:
        t["deps"] = deps.get(t["id"], [])
        t["workdays"] = reportcore.workdays(t, hol)
    ids = [int(t["id"][2:]) for t in tasks]
    return {"project": cfg.get("project_name", "Project"), "rev": int(cx.execute("SELECT value FROM meta WHERE key='rev'").fetchone()[0]),
            "today": common.today(), "db_name": common.db_path().name, "tasks": tasks,
            "next_task_id": f"T-{max(ids, default=100) + 1}", "sample": bool(cx.execute("SELECT 1 FROM meta WHERE key='sample'").fetchone())}


def _features(cx, tasks):
    feats = common.fetch(cx, "SELECT * FROM features ORDER BY id")
    feats.sort(key=lambda f: common.natural(f["id"]))
    deps = [(r[0], r[1]) for r in cx.execute("SELECT feature_id, depends_on FROM feature_deps ORDER BY feature_id, depends_on")]
    ftasks = {}
    for f, t in cx.execute("SELECT feature_id, task_id FROM feature_tasks ORDER BY task_id"):
        ftasks.setdefault(f, []).append(t)
    tby = {t["id"]: t for t in tasks}
    roll = featuremap.rollup(feats, ftasks, tby)
    kids = featuremap.children_map(feats)
    depth = featuremap.depth(feats)
    layer, layers = featuremap.build_order([f["id"] for f in feats], deps)
    needs, needed_by = {}, {}
    for f, d in deps:
        needs.setdefault(f, []).append(d)
        needed_by.setdefault(d, []).append(f)
    by = {f["id"]: f for f in feats}
    req_open = {}
    for r in cx.execute("SELECT r.feature_id, COUNT(*) FROM request_items i JOIN requests r ON r.id=i.request_id "
                        "WHERE i.kind='open' AND i.status='active' AND r.feature_id IS NOT NULL GROUP BY r.feature_id"):
        req_open[r[0]] = r[1]
    nodes = []
    for f in feats:
        i = f["id"]
        n = {**f, "depth": depth[i], "children": kids.get(i, []), "deps": sorted(needs.get(i, []), key=common.natural),
             "needed_by": sorted(needed_by.get(i, []), key=common.natural), "layer": layer[i],
             "blocked_by": [d for d in needs.get(i, []) if by[d]["status"] != "done"],
             "open_n": req_open.get(i, 0), **roll[i]}
        nodes.append(n)
    # depth-first order for the map (parents before children, siblings in natural order)
    order, stack = [], list(reversed(kids.get(None, [])))
    while stack:
        u = stack.pop()
        order.append(u)
        stack += list(reversed(kids.get(u, [])))
    return {"nodes": nodes, "roots": kids.get(None, []), "order": order, "deps": [list(e) for e in deps],
            "layers": layers, "blocked": [n["id"] for n in nodes if n["blocked_by"] and n["status"] != "done"]}


def _requests(cx, feats):
    rows = common.fetch(cx, "SELECT * FROM requests ORDER BY id")
    fby = {f["id"]: f for f in feats["nodes"]}
    out, detail = [], {}
    for r in rows:
        rid = r["id"]
        srcs = ops_request.sources_numbered(cx, rid)
        for s in srcs:
            s["preview"] = s["body"][:400]
        qs = common.fetch(cx, "SELECT * FROM request_questions WHERE request_id=? ORDER BY seq", (rid,))
        for q in qs:
            q["options"] = common.jload(q["options"], [])
        items = common.fetch(cx, "SELECT * FROM request_items WHERE request_id=? AND status='active' ORDER BY id", (rid,))
        props = common.fetch(cx, "SELECT * FROM request_proposals WHERE request_id=? ORDER BY id", (rid,))
        for p in props:
            p["depends_on"] = common.jload(p["depends_on"], [])
        skills = {k: v for k, v in cx.execute("SELECT role, skill FROM request_skills WHERE request_id=?", (rid,))}
        advice = common.fetch(cx, "SELECT * FROM design_advice WHERE request_id=? ORDER BY id", (rid,))
        revs = common.fetch(cx, "SELECT * FROM doc_reviews WHERE request_id=? ORDER BY id DESC", (rid,))
        for v in revs:
            v["findings"] = common.fetch(cx, "SELECT * FROM review_findings WHERE review_id=? ORDER BY id", (v["id"],))
            v["stale"] = bool(v["status"] == "done" and v["doc_hash"] != r["spec_hash"])
            v["report"] = (v["report"] or "")[:4000]
        spec_text = ops_request.render_spec(cx, rid)
        spec_row = cx.execute("SELECT version, status FROM specs WHERE id=?", (rid,)).fetchone()
        open_findings = sum(1 for v in revs for f in v["findings"] if f["status"] in ("open", "accepted"))
        out.append({"id": rid, "title": r["title"], "feature_id": r["feature_id"], "status": r["status"],
                    "n_sources": len(srcs), "n_questions": len(qs), "n_answered": sum(1 for q in qs if q["status"] == "answered"),
                    "n_open_items": sum(1 for i in items if i["kind"] == "open"), "has_spec": bool(spec_text),
                    "open_findings": open_findings, "updated_at": r["updated_at"]})
        detail[rid] = {**{k: r[k] for k in ("id", "title", "feature_id", "status", "spec_path", "spec_hash", "runner", "created_at", "updated_at")},
                       "feature": ({k: fby[r["feature_id"]][k] for k in ("id", "title", "status")} if r["feature_id"] in fby else None),
                       "skills": {**ops_request.DEFAULT_SKILLS, **skills}, "sources": srcs, "questions": qs, "items": items,
                       "proposals": props, "advice": advice, "reviews": revs,
                       "spec": {"text": (spec_text or "")[:30000], "body": r["spec_body"] or "", "version": spec_row[0] if spec_row else None,
                                "spec_status": spec_row[1] if spec_row else None},
                       "answered": sum(1 for q in qs if q["status"] == "answered")}
    cfg = common.config()
    return {"list": out, "detail": detail,
            "default_skills": {**ops_request.DEFAULT_SKILLS, **(cfg.get("request_skills") or {})},
            "current": next((r["id"] for r in out if r["status"] not in ("done", "abandoned")), out[0]["id"] if out else None),
            "steps": ["intake", "clarifying", "spec", "review", "done"]}


def _arch(cx):
    dias = common.fetch(cx, "SELECT * FROM arch_diagrams ORDER BY id")
    out = []
    for d in dias:
        nodes = common.fetch(cx, "SELECT * FROM arch_nodes WHERE diagram_id=? ORDER BY CAST(id AS INTEGER)", (d["id"],))
        edges = common.fetch(cx, "SELECT * FROM arch_edges WHERE diagram_id=? ORDER BY rowid", (d["id"],))
        ass = common.fetch(cx, "SELECT a.*, f.title AS ftitle FROM arch_assessments a JOIN features f ON f.id=a.feature_id WHERE diagram_id=? ORDER BY a.id", (d["id"],))
        for a in ass:
            a["node_ids"] = common.jload(a["node_ids"], [])
            a["infra_ids"] = common.jload(a["infra_ids"], [])
        out.append({**d, "nodes": nodes, "edges": edges, "assessments": ass})
    infra = common.fetch(cx, "SELECT * FROM infra_components ORDER BY rowid")
    ups = common.fetch(cx, "SELECT u.*, c.name FROM infra_updates u JOIN infra_components c ON c.id=u.component_id WHERE u.status='pending' ORDER BY u.id")
    assets = common.fetch(cx, "SELECT * FROM arch_assets ORDER BY id")
    return {"diagrams": out, "infra": infra, "infra_updates": ups, "assets": assets,
            "drawing_skills": [a for a in assets if a["kind"] == "drawing_skill"],
            "design_skills": [a for a in assets if a["kind"] == "design_skill"],
            "references": [a for a in assets if a["kind"] == "reference"],
            "last_sync": (common.fetch(cx, "SELECT * FROM infra_syncs ORDER BY id DESC LIMIT 1") or [None])[0]}


def _handoff_state():
    root = common.root() / "handoff"
    log = []
    p = root / "log.jsonl"
    if p.exists():
        log = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    try:
        remotes = json.loads((root / "remotes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        remotes = {}
    outbox = []
    ob = root / "outbox"
    if ob.exists():
        for f in sorted(ob.glob("*.txt")):
            t = f.read_text(encoding="utf-8")
            if len(t) <= 50_000:
                outbox.append({"file": f.name, "text": t})
    return {"log": log[-20:], "remotes": remotes, "outbox_unacked": outbox}


def _handoff(cx, tasks, report, feats, requests):
    st = _handoff_state()
    pick = next((t for t in tasks if t["handoff_state"] == "pending"), None) or next((t for t in tasks if t["status"] == "doing"), tasks[0] if tasks else None)
    fmap = {f["id"]: f for f in feats["nodes"]}
    scen = {}

    def lab(n, status=False):
        return f"{n['id']} {n['title']}" + (f" ({n['status']})" if status else "")

    if pick:
        t = pick
        node_ids = [f["id"] for f in feats["nodes"] if t["id"] in f["own_tasks"]]
        nodes = [fmap[i] for i in node_ids]
        down = sorted({d for n in nodes for d in n["needed_by"]}, key=common.natural)
        up = sorted({u for n in nodes for u in n["deps"]}, key=common.natural)
        decs = []
        for rid, rd in requests["detail"].items():
            if rd["feature_id"] in node_ids or any(fmap.get(f, {}).get("request_id") == rid for f in node_ids):
                decs += [i["text"] for i in rd["items"] if i["kind"] == "decision"]
        risks = [r for r in report["risks"] if t["id"] in r["tasks"]]
        nxt = [n for n in report["next"] if t["id"] in n]
        files = [r[0] for r in cx.execute("SELECT path FROM specs WHERE id=?", (t["spec_id"],))] if t["spec_id"] else []
        items = [
            {"id": "spec", "title": "Goal and spec", "desc": f"{t['spec_id'] or '(none)'} spec and acceptance criteria", "chip": "1 spec" if t["spec_id"] else "none", "kind": "spec"},
            {"id": "progress", "title": "Current progress", "desc": f"{t['stage']} · status {t['status']} · {(t['start_date'] or '-')[5:]}~{(t['end_date'] or '-')[5:]}" +
             (" · features " + ", ".join(lab(n, True) for n in nodes) if nodes else ""), "chip": f"{t['pct']}%", "kind": "tasks"},
            {"id": "decisions", "title": "Decisions made", "desc": "From Request & Design: " + ", ".join(decs) if decs else "(none yet)", "chip": f"{len(decs)}", "kind": "decisions"},
            {"id": "features", "title": "Feature Map position", "desc": "Needs " + (", ".join(up) or "-") + "; itself " + (", ".join(lab(n) for n in nodes) or "-") + "; needed by " + (", ".join(down) or "-"),
             "chip": f"{len(nodes) + len(up) + len(down)} features", "kind": "features"},
            {"id": "files", "title": "Related files", "desc": ", ".join(files) or "(none)", "chip": f"{len(files)}", "kind": "files"},
            {"id": "risks", "title": "Risks and blockers", "desc": "; ".join(r["title"] + ": " + r["detail"] for r in risks) or "(none)", "chip": f"{len(risks)}", "kind": "notes"},
            {"id": "next", "title": "Next steps", "desc": "; ".join(nxt) or "(written by the agent)", "chip": f"{len(nxt)}", "kind": "notes"},
        ]
        first = (f"Read the {t['spec_id']} spec and the {len(decs)} decisions first, " if t["spec_id"] else "") + "then continue with the next steps."
        preview = [f"{t['id']} {t['title']}", f"Now at {t['pct']}%, status {t['status']}.", "After taking over: " + first] + (
            [f"Watch out: {risks[0]['detail']}"] if risks else [])
        scen["task"] = {"label": "Task card", "title": f"Handoff task card {t['id']} {t['title']}",
                        "sub": f"Owner: {t['owner'] or '-'} · progress {t['pct']}% · due {(t['end_date'] or '-')[5:].replace('-', '/')}",
                        "items": items, "preview": preview, "task_id": t["id"], "feature": node_ids[0] if node_ids else None}
    fpick = next((f for f in feats["nodes"] if f["status"] in ("doing", "review") and f["children"] == []), None) or (feats["nodes"][0] if feats["nodes"] else None)
    if fpick:
        f = fpick
        rd = requests["detail"].get(f.get("request_id")) or next((d for d in requests["detail"].values() if d["feature_id"] == f["id"]), None)
        open_f = sum(1 for v in (rd["reviews"] if rd else []) for x in v["findings"] if x["status"] in ("open", "accepted"))
        scen["feature"] = {"label": "Feature", "title": f"Handoff feature {f['id']} {f['title']}",
                           "sub": f"Status {f['status']} · progress {f['progress']}% · {f['n_tasks']} tasks",
                           "items": [
                               {"id": "spec", "title": "Spec", "desc": f"{f['spec_id'] or '(none)'}", "chip": "1 spec" if f["spec_id"] else "none", "kind": "spec"},
                               {"id": "features", "title": "Feature Map slice", "desc": "Needs " + (", ".join(f["deps"]) or "-") + "; needed by " + (", ".join(f["needed_by"]) or "-"), "chip": f"{1 + len(f['deps']) + len(f['needed_by'])}", "kind": "features"},
                               {"id": "tasks", "title": "Tasks", "desc": ", ".join(f["task_ids"]) or "(none)", "chip": f"{f['n_tasks']}", "kind": "tasks"},
                               {"id": "decisions", "title": "Decisions and open questions", "desc": (f"{len([i for i in rd['items'] if i['kind'] == 'decision'])} decided, {f['open_n']} open" if rd else "(none)"), "chip": f"{len(rd['items']) if rd else 0}", "kind": "decisions"},
                               {"id": "review", "title": "Unfixed review findings", "desc": f"{open_f} findings still open or accepted" if rd else "(none)", "chip": f"{open_f}", "kind": "review"},
                               {"id": "arch", "title": "Architecture", "desc": "Diagram nodes and arrows", "chip": "1", "kind": "arch"}],
                           "preview": [f"{f['id']} {f['title']}", f"Status {f['status']}, {f['progress']}% over {f['n_tasks']} tasks.",
                                       "The receiver gets the spec, the Feature Map slice, the tasks, the decisions and any unfixed review findings."],
                           "task_id": None, "feature": f["id"]}
    rems = {}
    for to, rem in (st["remotes"] or {}).items():
        rems[to] = {"head": rem.get("head"), "acked": rem.get("acked"), "ahead": len(rem.get("chain", [])), "behind": 0}
    return {**st, "remote_status": rems, "scenarios": scen,
            "receivers": [{"id": "person:Colleague A", "label": "Colleague A"}, {"id": "person:Colleague B", "label": "Colleague B"},
                          {"id": "code", "label": "Claude agent (local Claude Code)"}, {"id": "channel:team", "label": "Team channel"}]}


def _specs(cx, remotes=None):
    rows = common.fetch(cx, "SELECT * FROM specs ORDER BY id")
    sent = {}                                                # did the hash change since the last handoff? (never handed over = changed)
    for rem in (remotes or {}).values():
        for key, h in (rem.get("hashes") or {}).items():
            sent[key] = h
    for s in rows:
        s["tasks"] = [r[0] for r in cx.execute("SELECT id FROM tasks WHERE spec_id=? ORDER BY id", (s["id"],))]
        s["changed"] = sent.get("spec:" + s["id"]) != s["hash"]
    draft = {}
    p = common.root() / "specs" / "openspec" / "refactor-notify" / "expand-draft.json"
    if p.exists():
        try:
            draft = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            draft = {}
    return rows, draft


def build_data(cx):
    base = core(cx)
    cfg = common.config()
    report = reportcore.compute(cx, cfg, base["today"])
    feats = _features(cx, base["tasks"])
    requests = _requests(cx, feats)
    hstate = _handoff_state()
    specs, draft = _specs(cx, hstate["remotes"])
    base.update({
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "applied_batches": [r[0] for r in cx.execute("SELECT batch_id FROM applied_batches ORDER BY applied_at DESC, rowid DESC LIMIT 200")],
        "events": common.fetch(cx, "SELECT entity, at, who, kind, note FROM events ORDER BY id DESC LIMIT 12"),
        "feature_events": common.fetch(cx, "SELECT entity, at, who, kind, note FROM events WHERE entity LIKE 'F%' ORDER BY id DESC LIMIT 60"),
        "config": {"theme": common.theme(cfg), "layout": common.layout(cfg), "completion_method": cfg.get("completion_method", "average")},
        "specs": specs, "advice": report["advice"], "expand_draft": draft, "expand_drafts": [draft] if draft else [],
        "features": feats, "requests": requests, "arch": _arch(cx), "report": report,
        "handoff": _handoff(cx, base["tasks"], report, feats, requests),
    })
    return base
