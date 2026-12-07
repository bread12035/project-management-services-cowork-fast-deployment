"""把 db 的資料匯出成 handoff 項目（唯讀）。handoff.py 自成一體、不碰 db，所以由 crud.py export-items 先匯出。"""
import json
import re

import common
import dagcore
import ops_dag

KINDS = ("spec", "dag", "tasks", "decisions", "acceptance", "notes", "arch", "infra_ref", "dream_job", "wiki", "domain")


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


def dag_slice(cx, focus):
    """focus + 所有下游 + 直接上游。"""
    snap = ops_dag.snapshot(cx)
    kids, par = {}, {}
    for s, d in snap["edges"]:
        kids.setdefault(s, []).append(d)
        par.setdefault(d, []).append(s)
    keep, stack = set(focus), list(focus)
    while stack:
        for c in kids.get(stack.pop(), []):
            if c not in keep:
                keep.add(c)
                stack.append(c)
    for f in list(focus):
        keep |= set(par.get(f, []))
    feats = [f for f in snap["features"] if f["id"] in keep]
    edges = [e for e in snap["edges"] if e[0] in keep and e[1] in keep]
    return {"features": feats, "edges": edges}


def build_items(cx, feature=None, task=None, kinds=("spec", "dag", "tasks", "decisions")):
    if not feature and not task:
        raise ValueError("需要 --feature 或 --task")
    for k in kinds:
        if k not in KINDS:
            raise ValueError(f"不認得的項目種類 {k}（可用：{', '.join(KINDS)}）")
    feats = _features_for(cx, feature, task)
    trow = cx.execute("SELECT * FROM tasks WHERE id=?", (task,)).fetchone() if task else None
    if task and trow is None:
        raise ValueError(f"找不到任務 {task}")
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
        elif kind == "dag":
            sl = dag_slice(cx, feats)
            h = ops_dag.head(cx)
            items.append({"kind": "dag", "id": "+".join(feats), "commit": h["id"] if h else None,
                          "features": sl["features"], "edges": sl["edges"], "hash": {"new": dagcore.snapshot_hash(sl)}})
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
            for f in feats:
                rows = cx.execute("SELECT i.*, s.id AS sid FROM sdd_items i JOIN sdd_sessions s ON s.id=i.session_id "
                                  "WHERE i.feature_id=? AND i.status='active' ORDER BY i.id", (f,)).fetchall()
                if rows:
                    items.append({"kind": "decisions", "id": f, "session": rows[0]["sid"],
                                  "decided": [r["text"] for r in rows if r["kind"] == "decision"],
                                  "open": [r["text"] for r in rows if r["kind"] == "open"]})
        elif kind == "acceptance":
            lst = []
            for t in spec_text.values():
                m = re.search(r"##\s*驗收條件[^\n]*\n(.*?)(?:\n##|\Z)", t, re.S)
                if m:
                    lst += [x.strip("- ").strip() for x in m.group(1).splitlines() if x.strip().startswith("-")]
            items.append({"kind": "acceptance", "id": task or "+".join(feats), "list": lst})
        elif kind == "notes":
            items.append({"kind": "notes", "id": task or "+".join(feats), "text": "（由 agent 撰寫：風險與下一步）"})
        elif kind == "arch":
            rows = common.fetch(cx, "SELECT id, name, descr, kind, col, y FROM arch_nodes WHERE diagram_id='arch-f1' ORDER BY CAST(id AS INTEGER)")
            ed = common.fetch(cx, "SELECT src, dst, label, style FROM arch_edges WHERE diagram_id='arch-f1'")
            payload = {"nodes": rows, "edges": ed}
            items.append({"kind": "arch", "id": "arch-f1", **payload,
                          "hash": {"new": common.text_hash(json.dumps(payload, sort_keys=True, ensure_ascii=False))}})
        elif kind == "infra_ref":
            rows = common.fetch(cx, "SELECT id, name, provider, version, updated_on FROM infra_components ORDER BY id")
            items.append({"kind": "infra_ref", "id": "infra", "components": rows,
                          "hash": {"new": common.text_hash(json.dumps(rows, sort_keys=True, ensure_ascii=False))}})
        elif kind == "dream_job":
            rows = common.fetch(cx, "SELECT id, name, cron, enabled, owner, scope, out_dir FROM dream_jobs ORDER BY id")
            items.append({"kind": "dream_job", "id": "D1+D2", "jobs": rows})
        elif kind == "wiki":
            rows = common.fetch(cx, "SELECT path, title, status, version, hash FROM wiki_pages ORDER BY path")
            items.append({"kind": "wiki", "id": "wiki", "pages": rows,
                          "hash": {"new": common.text_hash(json.dumps(rows, sort_keys=True, ensure_ascii=False))}})
        elif kind == "domain":
            r = cx.execute("SELECT * FROM domain_knowledge WHERE status='approved' ORDER BY version DESC LIMIT 1").fetchone()
            if r:
                p = common.abspath(r["path"])
                items.append({"kind": "domain", "id": r["name"], "version": {"new": r["version"]}, "path": r["path"],
                              "content": p.read_text(encoding="utf-8") if p.exists() else "",
                              "hash": {"new": common.file_hash(p) if p.exists() else r["hash"]}})
    return items
