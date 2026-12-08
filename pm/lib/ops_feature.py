"""Ops for the Feature Map: feature.* (hierarchy, dependencies, task links)."""
import re

import featuremap
from ops import OpError, check_expect, chg, need, op

FEATURE_STATUS = ("todo", "draft", "doing", "review", "done")


def _feature(cx, fid):
    row = cx.execute("SELECT * FROM features WHERE id=?", (fid,)).fetchone()
    if row is None:
        raise OpError(f"feature {fid} not found")
    return row


def _all(cx):
    return [dict(r) for r in cx.execute("SELECT id, parent_id, status FROM features")]


def _deps(cx):
    return [(r[0], r[1]) for r in cx.execute("SELECT feature_id, depends_on FROM feature_deps")]


def next_child_id(cx, parent):
    pat = re.compile(re.escape(parent) + r"-(\d+)$")
    nums = [int(m.group(1)) for (i,) in cx.execute("SELECT id FROM features") if (m := pat.match(i))]
    return f"{parent}-{max(nums, default=0) + 1}"


def next_root_id(cx):
    nums = [int(m.group(1)) for (i,) in cx.execute("SELECT id FROM features") if (m := re.fullmatch(r"F(\d+)", i))]
    return f"F{max(nums, default=0) + 1}"


def _check_deps_acyclic(deps):
    cyc = featuremap.find_cycle(deps)
    if cyc:
        raise OpError("dependency would create a cycle: " + " -> ".join(cyc))


def add_feature(cx, ctx, fid, title, summary=None, status="todo", spec_id=None, parent=None, depends=(),
                tasks=(), request_id=None, created_by=None):
    if status not in FEATURE_STATUS:
        raise OpError(f"feature status must be one of {', '.join(FEATURE_STATUS)}")
    if parent:
        _feature(cx, parent)
    cx.execute("INSERT INTO features(id, parent_id, title, summary, status, spec_id, request_id, created_by) VALUES (?,?,?,?,?,?,?,?)",
               (fid, parent, title, summary, status, spec_id, request_id, created_by or ctx["actor"]))
    deps = _deps(cx)
    for d in depends:
        _feature(cx, d)
        deps.append((fid, d))
        cx.execute("INSERT INTO feature_deps(feature_id, depends_on) VALUES (?,?)", (fid, d))
    _check_deps_acyclic(deps)
    for t in tasks:
        cx.execute("INSERT INTO feature_tasks(feature_id, task_id) VALUES (?,?)", (fid, t))
    return chg(fid, "feature.add", f"added {fid} {title}" + (f" under {parent}" if parent else ""))


@op("feature.add")
def feature_add(cx, o, ctx):
    need(o, "title")
    parent = o.get("parent")
    fid = o.get("id") or (next_child_id(cx, parent) if parent else next_root_id(cx))
    ctx["outputs"].append({"op": "feature.add", "id": fid})
    return [add_feature(cx, ctx, fid, o["title"], o.get("summary"), o.get("status", "todo"), o.get("spec_id"),
                        parent, o.get("depends") or [], o.get("tasks") or [], o.get("request"))]


@op("feature.set")
def feature_set(cx, o, ctx):
    need(o, "id")
    row = _feature(cx, o["id"])
    check_expect(ctx, o, row)
    sets = {k: o[k] for k in ("title", "summary", "status", "spec_id", "parent_id", "request_id") if k in o}
    if "status" in sets and sets["status"] not in FEATURE_STATUS:
        raise OpError(f"feature status must be one of {', '.join(FEATURE_STATUS)}")
    if "parent_id" in sets and sets["parent_id"]:
        _feature(cx, sets["parent_id"])
        if featuremap.parent_cycle(_all(cx), row["id"], sets["parent_id"]):
            raise OpError(f"{sets['parent_id']} is inside {row['id']}; a feature cannot be moved under itself")
    out = [chg(row["id"], "feature.set", None, k, row[k], v) for k, v in sets.items() if row[k] != v]
    if out:
        cx.execute(f"UPDATE features SET {', '.join(k + '=?' for k in sets)}, updated_at=datetime('now','localtime') "
                   "WHERE id=?", (*sets.values(), row["id"]))
    return out


@op("feature.remove")
def feature_remove(cx, o, ctx):
    need(o, "id")
    if o.get("confirm") is not True:
        raise OpError("removing a feature needs confirm=true")
    row = _feature(cx, o["id"])
    kids = [r[0] for r in cx.execute("SELECT id FROM features WHERE parent_id=?", (row["id"],))]
    if kids:
        raise OpError(f"{row['id']} still has sub-features {', '.join(kids)}; remove or move them first")
    needs = [r[0] for r in cx.execute("SELECT feature_id FROM feature_deps WHERE depends_on=?", (row["id"],))]
    if needs:
        raise OpError(f"{', '.join(needs)} depend on {row['id']}; unlink them first")
    cx.execute("DELETE FROM features WHERE id=?", (row["id"],))
    return [chg(row["id"], "feature.remove", f"removed {row['id']} {row['title']}")]


@op("feature.dep.add")
def feature_dep_add(cx, o, ctx):
    need(o, "feature", "after")
    if o["feature"] == o["after"]:
        raise OpError("a feature cannot depend on itself")
    _feature(cx, o["feature"]), _feature(cx, o["after"])
    _check_deps_acyclic(_deps(cx) + [(o["feature"], o["after"])])
    cur = cx.execute("INSERT OR IGNORE INTO feature_deps(feature_id, depends_on) VALUES (?,?)", (o["feature"], o["after"]))
    return [chg(o["feature"], "feature.dep.add", f"depends on {o['after']}")] if cur.rowcount else []


@op("feature.dep.remove")
def feature_dep_remove(cx, o, ctx):
    need(o, "feature", "after")
    cur = cx.execute("DELETE FROM feature_deps WHERE feature_id=? AND depends_on=?", (o["feature"], o["after"]))
    return [chg(o["feature"], "feature.dep.remove", f"no longer depends on {o['after']}")] if cur.rowcount else []


@op("feature.tasks")
def feature_tasks(cx, o, ctx):
    need(o, "id")
    _feature(cx, o["id"])
    out = []
    for t in o.get("add") or []:
        if not cx.execute("SELECT 1 FROM tasks WHERE id=?", (t,)).fetchone():
            raise OpError(f"task {t} not found")
        if cx.execute("INSERT OR IGNORE INTO feature_tasks(feature_id, task_id) VALUES (?,?)", (o["id"], t)).rowcount:
            out.append(chg(o["id"], "feature.tasks", f"linked {t}"))
    for t in o.get("remove") or []:
        if cx.execute("DELETE FROM feature_tasks WHERE feature_id=? AND task_id=?", (o["id"], t)).rowcount:
            out.append(chg(o["id"], "feature.tasks", f"unlinked {t}"))
    return out
