"""Builds `pm-data` (the read-only snapshot embedded in view.html). Read-only; the field list is in
pm-view/references/view-data-contract.md."""
import json
from datetime import datetime

import common
import factorycore
import featuremap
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
    return {"project_id": common.root().name, "project": cfg.get("project_name", "Project"), "rev": int(cx.execute("SELECT value FROM meta WHERE key='rev'").fetchone()[0]),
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
    nodes = []
    for f in feats:
        i = f["id"]
        n = {**f, "depth": depth[i], "children": kids.get(i, []), "deps": sorted(needs.get(i, []), key=common.natural),
             "needed_by": sorted(needed_by.get(i, []), key=common.natural), "layer": layer[i],
             "blocked_by": [d for d in needs.get(i, []) if by[d]["status"] != "done"],
             **roll[i]}
        nodes.append(n)
    # depth-first order for the map (parents before children, siblings in natural order)
    order, stack = [], list(reversed(kids.get(None, [])))
    while stack:
        u = stack.pop()
        order.append(u)
        stack += list(reversed(kids.get(u, [])))
    return {"nodes": nodes, "roots": kids.get(None, []), "order": order, "deps": [list(e) for e in deps],
            "layers": layers, "blocked": [n["id"] for n in nodes if n["blocked_by"] and n["status"] != "done"]}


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


def _specs(cx):
    rows = common.fetch(cx, "SELECT * FROM specs ORDER BY id")
    for s in rows:
        s["tasks"] = [r[0] for r in cx.execute("SELECT id FROM tasks WHERE spec_id=? ORDER BY id", (s["id"],))]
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
    specs, draft = _specs(cx)
    base.update({
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "applied_batches": [r[0] for r in cx.execute("SELECT batch_id FROM applied_batches ORDER BY applied_at DESC, rowid DESC LIMIT 200")],
        "events": common.fetch(cx, "SELECT entity, at, who, kind, note FROM events ORDER BY id DESC LIMIT 12"),
        "feature_events": common.fetch(cx, "SELECT entity, at, who, kind, note FROM events WHERE entity LIKE 'F%' ORDER BY id DESC LIMIT 60"),
        "config": {"theme": common.theme(cfg), "layout": common.layout(cfg), "completion_method": cfg.get("completion_method", "average")},
        "specs": specs, "advice": report["advice"], "expand_draft": draft, "expand_drafts": [draft] if draft else [],
        "features": feats, "arch": _arch(cx), "report": report,
        "factory": factorycore.build(cx, cfg, feats, base["tasks"]),
    })
    return base
