"""Export db data as handoff items (read-only). handoff.py is self-contained and never touches the db,
so crud.py export-items exports the items first."""
import json
import re

import common
import featuremap

KINDS = ("spec", "features", "tasks", "decisions", "acceptance", "notes", "arch", "infra_ref", "review")


def _features_for(cx, feature, task):
    ids = []
    if feature:
        ids.append(feature)
    if task:
        ids += [r[0] for r in cx.execute("SELECT feature_id FROM feature_tasks WHERE task_id=? ORDER BY feature_id", (task,))]
    out = []
    for i in ids:
        if i not in out:
            out.append(i)
    return out


def feature_slice(cx, focus):
    """Focus + descendants + everything that depends on them + direct prerequisites + parents."""
    feats = common.fetch(cx, "SELECT id, parent_id, title, status, spec_id FROM features ORDER BY id")
    deps = [(r[0], r[1]) for r in cx.execute("SELECT feature_id, depends_on FROM feature_deps ORDER BY feature_id, depends_on")]
    keep = featuremap.slice_for(feats, deps, list(focus))
    return {"features": [f for f in feats if f["id"] in keep], "deps": [list(e) for e in deps if e[0] in keep and e[1] in keep]}


def _request_ids(cx, feats):
    ids = []
    for f in feats:
        r = cx.execute("SELECT request_id FROM features WHERE id=?", (f,)).fetchone()
        if r and r[0]:
            ids.append(r[0])
        ids += [x[0] for x in cx.execute("SELECT id FROM requests WHERE feature_id=? ORDER BY id", (f,))]
    return list(dict.fromkeys(ids))


def build_items(cx, feature=None, task=None, kinds=("spec", "features", "tasks", "decisions")):
    if not feature and not task:
        raise ValueError("--feature or --task is required")
    for k in kinds:
        if k not in KINDS:
            raise ValueError(f"unknown item kind {k} (available: {', '.join(KINDS)})")
    feats = _features_for(cx, feature, task)
    trow = cx.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone() if task else None
    if task and trow is None:
        raise ValueError(f"task {task} not found")
    items = []
    spec_ids = []
    for f in feats:
        r = cx.execute("SELECT spec_id FROM features WHERE id=?", (f,)).fetchone()
        if r and r[0]:
            spec_ids.append(r[0])
    if trow and trow["spec_id"]:
        spec_ids.append(trow["spec_id"])
    spec_ids = list(dict.fromkeys(spec_ids))
    spec_text = {}
    for sid in spec_ids:
        row = cx.execute("SELECT * FROM specs WHERE id=?", (sid,)).fetchone()
        p = common.abspath(row["path"])
        if p.exists():
            spec_text[sid] = p.read_text(encoding="utf-8")
    for kind in kinds:
        if kind == "spec":
            for sid in spec_ids:
                row = cx.execute("SELECT * FROM specs WHERE id=?", (sid,)).fetchone()
                if sid in spec_text:
                    items.append({"kind": "spec", "id": sid, "path": row["path"], "version": {"new": row["version"]},
                                  "hash": {"new": common.text_hash(spec_text[sid])}, "content": spec_text[sid]})
        elif kind == "features":
            sl = feature_slice(cx, feats)
            items.append({"kind": "features", "id": "+".join(feats), "features": sl["features"], "deps": sl["deps"],
                          "hash": {"new": common.text_hash(json.dumps(sl, sort_keys=True, ensure_ascii=False))}})
        elif kind == "tasks":
            ids = set([task] if task else [])
            for f in feats:
                ids |= {r[0] for r in cx.execute("SELECT task_id FROM feature_tasks WHERE feature_id=?", (f,))}
            for t in list(ids):
                ids |= {r[0] for r in cx.execute("SELECT depends_on FROM task_deps WHERE task_id=?", (t,))}
            rows = []
            for t in sorted(ids, key=common.natural):
                r = cx.execute("SELECT * FROM tasks WHERE id=?", (t,)).fetchone()
                rows.append({"id": r["id"], "title": r["title"], "status": r["status"], "pct": r["pct"], "start": r["start_date"],
                             "end": r["end_date"], "deps": [x[0] for x in cx.execute("SELECT depends_on FROM task_deps WHERE task_id=?", (t,))]})
            items.append({"kind": "tasks", "id": task or "+".join(feats), "rows": rows})
        elif kind == "decisions":
            for rid in _request_ids(cx, feats):
                rows = cx.execute("SELECT * FROM request_items WHERE request_id=? AND status='active' ORDER BY id", (rid,)).fetchall()
                if rows:
                    items.append({"kind": "decisions", "id": rid, "request": rid,
                                  "decided": [r["text"] for r in rows if r["kind"] == "decision"],
                                  "open": [r["text"] for r in rows if r["kind"] == "open"]})
        elif kind == "acceptance":
            lst = []
            for t in spec_text.values():
                m = re.search(r"##\s*Acceptance criteria[^\n]*\n(.*?)(?:\n##|\Z)", t, re.S | re.I)
                if m:
                    lst += [x.strip("- ").strip() for x in m.group(1).splitlines() if x.strip().startswith("-")]
            items.append({"kind": "acceptance", "id": task or "+".join(feats), "list": lst})
        elif kind == "review":
            for rid in _request_ids(cx, feats):
                fnd = common.fetch(cx, "SELECT f.id, f.severity, f.section, f.finding, f.suggestion, f.status FROM review_findings f "
                                       "JOIN doc_reviews d ON d.id=f.review_id WHERE d.request_id=? AND f.status IN ('open','accepted') ORDER BY f.id", (rid,))
                if fnd:
                    items.append({"kind": "review", "id": rid, "request": rid, "findings": fnd,
                                  "hash": {"new": common.text_hash(json.dumps(fnd, sort_keys=True, ensure_ascii=False))}})
        elif kind == "notes":
            items.append({"kind": "notes", "id": task or "+".join(feats), "text": "(written by the agent: risks and next steps)"})
        elif kind == "arch":
            did = (cx.execute("SELECT id FROM arch_diagrams WHERE feature_id IN (%s) ORDER BY id LIMIT 1" % ",".join("?" * len(feats)), feats).fetchone()
                   if feats else None) or cx.execute("SELECT id FROM arch_diagrams ORDER BY id LIMIT 1").fetchone()
            if did:
                did = did[0]
                rows = common.fetch(cx, "SELECT id, name, descr, kind, col, y FROM arch_nodes WHERE diagram_id=? ORDER BY CAST(id AS INTEGER)", (did,))
                ed = common.fetch(cx, "SELECT src, dst, label, style FROM arch_edges WHERE diagram_id=?", (did,))
                payload = {"nodes": rows, "edges": ed}
                items.append({"kind": "arch", "id": did, **payload,
                              "hash": {"new": common.text_hash(json.dumps(payload, sort_keys=True, ensure_ascii=False))}})
        elif kind == "infra_ref":
            rows = common.fetch(cx, "SELECT id, name, provider, version, updated_on FROM infra_components ORDER BY id")
            items.append({"kind": "infra_ref", "id": "infra", "components": rows,
                          "hash": {"new": common.text_hash(json.dumps(rows, sort_keys=True, ensure_ascii=False))}})
    return items
