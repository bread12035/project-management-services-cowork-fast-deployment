"""需求 DAG 與線性歷史的 op（feature.*、dag.*）。"""
import json

import dagcore
from ops import OpError, chg, need, op


def snapshot(cx):
    feats = [dict(r) for r in cx.execute("SELECT id, title, status, spec_id FROM features ORDER BY id")]
    edges = [[r[0], r[1]] for r in cx.execute("SELECT src, dst FROM feature_edges ORDER BY src, dst")]
    return {"features": feats, "edges": edges}


def head(cx):
    """最新的 commit（沒有子 commit 的那個）。"""
    return cx.execute("SELECT * FROM dag_commits c WHERE NOT EXISTS "
                      "(SELECT 1 FROM dag_commits d WHERE d.parent=c.id)").fetchone()


def dirty(cx):
    h = head(cx)
    return h is None or dagcore.snapshot_hash(snapshot(cx)) != h["snapshot_hash"]


def make_commit(cx, ctx, title, tag=None, session_id=None, note=None):
    """把工作樹存成快照。與 head 相同時不產生空 commit（回傳 None）。"""
    snap = snapshot(cx)
    h = head(cx)
    sh = dagcore.snapshot_hash(snap)
    if h is not None and sh == h["snapshot_hash"]:
        return None
    n = int(cx.execute("SELECT COALESCE(MAX(CAST(substr(id,3) AS INTEGER)),0) FROM dag_commits").fetchone()[0]) + 1
    cid = f"C-{n}"
    try:
        cx.execute("INSERT INTO dag_commits(id, parent, title, note, who, session_id, tag, snapshot, snapshot_hash) "
                   "VALUES (?,?,?,?,?,?,?,?,?)",
                   (cid, h["id"] if h else None, title, note, ctx["actor"], session_id, tag,
                    dagcore.canonical(snap), sh))
    except Exception as e:
        if tag:
            used = cx.execute("SELECT id FROM dag_commits WHERE tag=?", (tag,)).fetchone()
            if used:
                raise OpError(f"版本標記 {tag} 已被 {used[0]} 使用") from None
        raise OpError(str(e)) from None
    ctx["dag_committed"] = True
    return cid


def auto_commit(cx, ctx):
    d = ""
    h = head(cx)
    if h is not None:
        df = dagcore.diff(json.loads(h["snapshot"]), snapshot(cx))
        d = dagcore.stat_line(df)
    cid = make_commit(cx, ctx, ctx.get("note") or f"自動 commit（{d}）" if d else (ctx.get("note") or "自動 commit"))
    return [chg(cid, "dag.commit", f"自動 commit {cid}")] if cid else []


def _feature(cx, fid):
    row = cx.execute("SELECT * FROM features WHERE id=?", (fid,)).fetchone()
    if row is None:
        raise OpError(f"找不到 feature {fid}")
    return row


def _edges(cx):
    return [(r[0], r[1]) for r in cx.execute("SELECT src, dst FROM feature_edges")]


def _check_no_cycle(edges):
    cyc = dagcore.find_cycle(edges)
    if cyc:
        raise OpError("相依會形成環：" + " → ".join(cyc))


def next_child_id(cx, parent):
    import re
    pat = re.compile(re.escape(parent) + r"-(\d+)$")
    nums = [int(m.group(1)) for (i,) in cx.execute("SELECT id FROM features") if (m := pat.match(i))]
    return f"{parent}-{max(nums, default=0) + 1}"


def next_root_id(cx):
    import re
    nums = [int(m.group(1)) for (i,) in cx.execute("SELECT id FROM features") if (m := re.fullmatch(r"F(\d+)", i))]
    return f"F{max(nums, default=0) + 1}"


def add_feature(cx, ctx, fid, title, summary=None, status="todo", spec_id=None, parents=(), tasks=(), created_by=None):
    cx.execute("INSERT INTO features(id, title, summary, status, spec_id, created_by) VALUES (?,?,?,?,?,?)",
               (fid, title, summary, status, spec_id, created_by or ctx["actor"]))
    edges = _edges(cx)
    for p in parents:
        _feature(cx, p)
        edges.append((p, fid))
        cx.execute("INSERT INTO feature_edges(src, dst) VALUES (?,?)", (p, fid))
    _check_no_cycle(edges)
    for t in tasks:
        cx.execute("INSERT INTO feature_tasks(feature_id, task_id) VALUES (?,?)", (fid, t))
    ctx["dag_dirty"] = True
    return chg(fid, "feature.add", f"新增 {fid} {title}")


@op("feature.add")
def feature_add(cx, o, ctx):
    need(o, "title")
    parents = o.get("parents") or []
    fid = o.get("id") or (next_child_id(cx, parents[0]) if parents else next_root_id(cx))
    ctx["outputs"].append({"op": "feature.add", "id": fid})
    return [add_feature(cx, ctx, fid, o["title"], o.get("summary"), o.get("status", "todo"), o.get("spec_id"),
                        parents, o.get("tasks") or [])]


@op("feature.set")
def feature_set(cx, o, ctx):
    need(o, "id")
    row = _feature(cx, o["id"])
    sets = {k: o[k] for k in ("title", "summary", "status", "spec_id") if k in o}
    out = [chg(row["id"], "feature.set", None, k, row[k], v) for k, v in sets.items() if row[k] != v]
    if out:
        cx.execute(f"UPDATE features SET {', '.join(k + '=?' for k in sets)}, updated_at=datetime('now','localtime') "
                   "WHERE id=?", (*sets.values(), row["id"]))
        ctx["dag_dirty"] = True
    return out


@op("feature.remove")
def feature_remove(cx, o, ctx):
    need(o, "id")
    row = _feature(cx, o["id"])
    down = [r[0] for r in cx.execute("SELECT dst FROM feature_edges WHERE src=?", (row["id"],))]
    if down:
        raise OpError(f"{row['id']} 還有下游 {', '.join(down)}，不能刪除")
    cx.execute("DELETE FROM features WHERE id=?", (row["id"],))
    ctx["dag_dirty"] = True
    return [chg(row["id"], "feature.remove", f"刪除 {row['id']} {row['title']}")]


@op("feature.link")
def feature_link(cx, o, ctx):
    need(o, "src", "dst")
    _feature(cx, o["src"]), _feature(cx, o["dst"])
    _check_no_cycle(_edges(cx) + [(o["src"], o["dst"])])
    cur = cx.execute("INSERT OR IGNORE INTO feature_edges(src, dst) VALUES (?,?)", (o["src"], o["dst"]))
    if not cur.rowcount:
        return []
    ctx["dag_dirty"] = True
    return [chg(o["dst"], "feature.link", f"新增依賴 {o['src']} → {o['dst']}")]


@op("feature.unlink")
def feature_unlink(cx, o, ctx):
    need(o, "src", "dst")
    cur = cx.execute("DELETE FROM feature_edges WHERE src=? AND dst=?", (o["src"], o["dst"]))
    if not cur.rowcount:
        return []
    ctx["dag_dirty"] = True
    return [chg(o["dst"], "feature.unlink", f"移除依賴 {o['src']} → {o['dst']}")]


@op("feature.tasks")
def feature_tasks(cx, o, ctx):
    need(o, "id")
    _feature(cx, o["id"])
    out = []
    for t in o.get("add") or []:
        if cx.execute("INSERT OR IGNORE INTO feature_tasks(feature_id, task_id) VALUES (?,?)", (o["id"], t)).rowcount:
            out.append(chg(o["id"], "feature.tasks", f"關聯 {t}"))
    for t in o.get("remove") or []:
        if cx.execute("DELETE FROM feature_tasks WHERE feature_id=? AND task_id=?", (o["id"], t)).rowcount:
            out.append(chg(o["id"], "feature.tasks", f"解除關聯 {t}"))
    return out


@op("dag.commit")
def dag_commit(cx, o, ctx):
    need(o, "title")
    cid = make_commit(cx, ctx, o["title"], o.get("tag"), note=o.get("note"))
    if cid is None:
        ctx["warnings"].append("工作樹與 head 相同，沒有產生空 commit")
        return []
    ctx["outputs"].append({"op": "dag.commit", "id": cid})
    return [chg(cid, "dag.commit", f"commit {cid}：{o['title']}" + (f"（{o['tag']}）" if o.get("tag") else ""))]


@op("dag.tag")
def dag_tag(cx, o, ctx):
    need(o, "name")
    h = head(cx)
    cid = o.get("commit") or (h["id"] if h else None)
    row = cx.execute("SELECT * FROM dag_commits WHERE id=?", (cid,)).fetchone()
    if row is None:
        raise OpError(f"找不到 commit {cid}")
    used = cx.execute("SELECT id FROM dag_commits WHERE tag=? AND id<>?", (o["name"], cid)).fetchone()
    if used:
        raise OpError(f"版本標記 {o['name']} 已被 {used[0]} 使用")
    if row["tag"] == o["name"]:
        return []
    cx.execute("UPDATE dag_commits SET tag=? WHERE id=?", (o["name"], cid))
    return [chg(cid, "dag.tag", f"{cid} 標為 {o['name']}", "tag", row["tag"], o["name"])]


def _resolve(cx, ref):
    row = cx.execute("SELECT * FROM dag_commits WHERE tag=? OR id=?", (ref, ref)).fetchone()
    if row is None:
        raise OpError(f"找不到版本 {ref}")
    return row


@op("dag.restore")
def dag_restore(cx, o, ctx):
    """還原不改寫歷史：工作樹換成舊快照，再接一個新 commit。有未 commit 的修改時先自動 commit。"""
    need(o, "to")
    target = _resolve(cx, o["to"])
    out = []
    if dirty(cx) and head(cx) is not None:
        cid = make_commit(cx, ctx, "還原前自動儲存")
        out.append(chg(cid, "dag.commit", f"還原前自動儲存 {cid}"))
    snap = json.loads(target["snapshot"])
    keep = {f["id"] for f in snap["features"]}
    for (fid,) in cx.execute("SELECT id FROM features").fetchall():
        if fid not in keep:
            cx.execute("DELETE FROM features WHERE id=?", (fid,))
    cx.execute("DELETE FROM feature_edges")
    for f in snap["features"]:
        if cx.execute("SELECT 1 FROM features WHERE id=?", (f["id"],)).fetchone():
            cx.execute("UPDATE features SET title=?, status=?, spec_id=?, updated_at=datetime('now','localtime') "
                       "WHERE id=?", (f["title"], f["status"], f["spec_id"], f["id"]))
        else:
            cx.execute("INSERT INTO features(id, title, status, spec_id, created_by) VALUES (?,?,?,?,?)",
                       (f["id"], f["title"], f["status"], f["spec_id"], "restore"))
    for s, d in snap["edges"]:
        cx.execute("INSERT INTO feature_edges(src, dst) VALUES (?,?)", (s, d))
    label = target["tag"] or target["id"]
    cid = make_commit(cx, ctx, f"還原到 {label}")
    if cid:
        out.append(chg(cid, "dag.restore", f"還原到 {label}，新增 {cid}"))
        ctx["outputs"].append({"op": "dag.restore", "id": cid})
    return out
