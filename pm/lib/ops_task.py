"""Ops for tasks, dependencies, design advice, spec sync and handoff confirmation."""
import json
import re
from datetime import date

import common
from ops import OpError, add_workdays, check_expect, chg, count_workdays, need, op

TASK_FIELDS = ("title", "stage", "status", "pct", "owner", "approval", "start_date", "end_date",
               "skill", "spec_id", "parent_id", "handoff_to", "handoff_state", "note")


def _get_task(cx, tid):
    row = cx.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
    if row is None:
        raise OpError(f"task {tid} not found")
    return row


def _update(cx, o, row, sets):
    changes = [chg(row["id"], o["op"], None, k, row[k], v) for k, v in sets.items() if row[k] != v]
    if changes:
        cx.execute(f"UPDATE tasks SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), row["id"]))
    return changes


def _reaches(cx, start, target):
    """Does start depend (transitively) on target?"""
    seen, stack = set(), [start]
    while stack:
        u = stack.pop()
        for r in cx.execute("SELECT depends_on FROM task_deps WHERE task_id=?", (u,)):
            if r[0] == target:
                return True
            if r[0] not in seen:
                seen.add(r[0])
                stack.append(r[0])
    return False


def _add_dep(cx, task, after):
    if task == after:
        raise OpError("a task cannot depend on itself")
    _get_task(cx, task)
    _get_task(cx, after)
    if _reaches(cx, after, task):
        raise OpError(f"dependency would create a cycle: {after} already depends (directly or indirectly) on {task}")
    cur = cx.execute("INSERT OR IGNORE INTO task_deps(task_id, depends_on) VALUES (?,?)", (task, after))
    return cur.rowcount > 0


def _next_task_id(cx):
    m = max([int(r[0][2:]) for r in cx.execute("SELECT id FROM tasks")] or [100])
    return f"T-{m + 1}"


@op("task.add")
def task_add(cx, o, ctx):
    need(o, "title", "stage")
    tid = o.get("id") or _next_task_id(cx)
    cols = {"id": tid, "title": o["title"], "stage": o["stage"], "status": o.get("status", "backlog"),
            "owner": o.get("owner"), "skill": o.get("skill"), "spec_id": o.get("spec_id"),
            "start_date": o.get("start_date"), "end_date": o.get("end_date"),
            "parent_id": o.get("parent_id"), "pct": o.get("pct", 0), "note": o.get("note")}
    cx.execute(f"INSERT INTO tasks({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", tuple(cols.values()))
    out = [chg(tid, "task.add", f"added {o['title']} ({o['stage']})")]
    for a in o.get("after") or []:
        _add_dep(cx, tid, a)
        out.append(chg(tid, "dep.add", f"prerequisite {a}"))
    if o.get("feature"):                                     # link to a feature in the same op
        if not cx.execute("SELECT 1 FROM features WHERE id=?", (o["feature"],)).fetchone():
            raise OpError(f"feature {o['feature']} not found")
        cx.execute("INSERT OR IGNORE INTO feature_tasks(feature_id, task_id) VALUES (?,?)", (o["feature"], tid))
        out.append(chg(o["feature"], "feature.tasks", f"linked {tid}"))
    ctx["outputs"].append({"op": "task.add", "id": tid})
    return out


@op("task.set")
def task_set(cx, o, ctx):
    sets = {k: o[k] for k in TASK_FIELDS if k in o}
    if not sets:
        raise OpError("task.set has no field to change")
    row = _get_task(cx, o["id"])
    check_expect(ctx, o, row)
    if sets.get("status") == "done":
        sets["pct"] = 100
    if "approval" in sets:                                   # remember the time when entering pending; clear when back to none
        sets["approval_at"] = ctx["today"] if sets["approval"] == "pending" else (
            row["approval_at"] if sets["approval"] == "approved" else None)
    if sets.get("pct") == 100 and sets.get("status", row["status"]) != "done":
        ctx["warnings"].append(f"{row['id']} is at 100% but its status is not done")
    if sets.get("status") == "doing":
        undone = [r[0] for r in cx.execute(
            "SELECT p.id FROM task_deps d JOIN tasks p ON p.id=d.depends_on WHERE d.task_id=? AND p.status<>'done'",
            (row["id"],))]
        if undone:
            ctx["warnings"].append(f"prerequisites of {row['id']} are not done yet: {', '.join(undone)}")
    return _update(cx, o, row, sets)


@op("task.shift")
def task_shift(cx, o, ctx):
    need(o, "id", "days")
    row = _get_task(cx, o["id"])
    check_expect(ctx, o, row)
    if not (row["start_date"] and row["end_date"]):
        raise OpError(f"{o['id']} has no start/end date, so it cannot be shifted")
    hol, n = ctx["holidays"], int(o["days"])
    new_s = add_workdays(date.fromisoformat(row["start_date"]), n, hol)
    new_e = add_workdays(date.fromisoformat(row["end_date"]), n, hol)
    changes = _update(cx, o, row, {"start_date": new_s.isoformat(), "end_date": new_e.isoformat()})
    if n > 0 and o.get("cascade", True):
        changes += _settle(cx, o, row["id"], ctx)
    return changes


def _settle(cx, o, tid, ctx):
    """Rule: a follower must start after every prerequisite ends; violators move as a block to the next
    workday after the latest prerequisite end, keeping their duration."""
    hol, changes = ctx["holidays"], []
    for s in cx.execute("SELECT t.* FROM task_deps d JOIN tasks t ON t.id=d.task_id "
                        "WHERE d.depends_on=? ORDER BY t.id", (tid,)).fetchall():
        if not (s["start_date"] and s["end_date"]):
            continue
        m = cx.execute("SELECT max(p.end_date) FROM task_deps d JOIN tasks p ON p.id=d.depends_on "
                       "WHERE d.task_id=?", (s["id"],)).fetchone()[0]
        if m and s["start_date"] <= m:
            a, b = date.fromisoformat(s["start_date"]), date.fromisoformat(s["end_date"])
            new_s = add_workdays(date.fromisoformat(m), 1, hol)
            new_e = add_workdays(new_s, count_workdays(a, b, hol) - 1, hol)
            changes += _update(cx, {"op": "task.shift"}, s,
                               {"start_date": new_s.isoformat(), "end_date": new_e.isoformat()})
            ctx["cascaded"].append(s["id"])
            changes += _settle(cx, o, s["id"], ctx)
    return changes


@op("task.remove")
def task_remove(cx, o, ctx):
    need(o, "id")
    if o.get("confirm") is not True:
        raise OpError("removing a task needs confirm=true")
    row = _get_task(cx, o["id"])
    kids = [r[0] for r in cx.execute("SELECT id FROM tasks WHERE parent_id=?", (row["id"],))]
    if kids:
        raise OpError(f"{row['id']} still has sub-tasks {', '.join(kids)}; remove or re-parent them first")
    cx.execute("DELETE FROM tasks WHERE id=?", (row["id"],))
    return [chg(row["id"], "task.remove", f"removed {row['title']}")]


@op("dep.add")
def dep_add(cx, o, ctx):
    need(o, "task", "after")
    return [chg(o["task"], "dep.add", f"prerequisite + {o['after']}")] if _add_dep(cx, o["task"], o["after"]) else []


@op("dep.remove")
def dep_remove(cx, o, ctx):
    need(o, "task", "after")
    cur = cx.execute("DELETE FROM task_deps WHERE task_id=? AND depends_on=?", (o["task"], o["after"]))
    return [chg(o["task"], "dep.remove", f"prerequisite - {o['after']}")] if cur.rowcount else []


@op("advice.add")
def advice_add(cx, o, ctx):
    need(o, "body", "source_skill")
    cur = cx.execute("INSERT INTO design_advice(task_id, spec_id, request_id, body, source_skill, approved) VALUES (?,?,?,?,?,0)",
                     (o.get("task"), o.get("spec"), o.get("request"), o["body"], o["source_skill"]))
    ctx["outputs"].append({"op": "advice.add", "id": cur.lastrowid})
    return [chg(f"advice:{cur.lastrowid}", "advice.add", f"added advice ({o['source_skill']}, draft)")]


@op("advice.adopt")
def advice_adopt(cx, o, ctx):
    need(o, "id")
    row = cx.execute("SELECT * FROM design_advice WHERE id=?", (o["id"],)).fetchone()
    if row is None:
        raise OpError(f"advice #{o['id']} not found")
    if row["approved"]:
        return []
    cx.execute("UPDATE design_advice SET approved=1 WHERE id=?", (o["id"],))
    return [chg(f"advice:{o['id']}", "advice.adopt", "adopted advice", "approved", 0, 1)]


# ---------- spec sync (the file is the source of truth; the db keeps path, version, hash) ----------
def scan_specs():
    root = common.root()
    found = {}
    plan = root / "specs" / "plan.md"
    if plan.exists():
        found["plan"] = ("plan", plan)
    base = root / "specs" / "openspec"
    if base.exists():
        for d in sorted(base.iterdir()):
            f = d / "spec.md"
            if d.is_dir() and f.exists():
                found[d.name] = ("openspec", f)
    base = root / "specs" / "requests"
    if base.exists():
        for d in sorted(base.iterdir()):
            f = d / "spec.md"
            if d.is_dir() and f.exists() and re.fullmatch(r"REQ-\d+", d.name):
                found[d.name] = ("request", f)
    return found


@op("spec.sync")
def spec_sync(cx, o, ctx):
    wanted = set(o.get("paths") or [])
    out = []
    for sid, (kind, f) in scan_specs().items():
        relp = common.rel(f)
        if wanted and relp not in wanted:
            continue
        h = common.file_hash(f)
        row = cx.execute("SELECT * FROM specs WHERE id=?", (sid,)).fetchone()
        if row is None:
            cx.execute("INSERT INTO specs(id, kind, path, status, version, hash) VALUES (?,?,?,?,1,?)",
                       (sid, kind, relp, "draft", h))
            out.append(chg(sid, "spec.sync", f"registered {relp} (v1, {h})"))
        elif row["hash"] != h or row["path"] != relp:
            cx.execute("UPDATE specs SET hash=?, path=?, version=version+1, updated_at=datetime('now','localtime') "
                       "WHERE id=?", (h, relp, sid))
            out.append(chg(sid, "spec.sync", f"content changed: v{row['version']} -> v{row['version'] + 1} ({row['hash']} -> {h})",
                           "hash", row["hash"], h))
    return out


@op("spec.expand", "R")
def spec_expand(cx, o, ctx):
    need(o, "spec")
    ctx["agent_todo"].append({"op": "spec.expand", "spec": o["spec"],
                              "how": "read the spec, propose sub-task drafts for the user to approve; "
                                     "once approved, write them with task.add (parent_id, spec_id, feature)"})
    return []


@op("view.refresh", "R")
def view_refresh(cx, o, ctx):
    ctx["agent_todo"].append({"op": "view.refresh", "how": "python pm/skills/pm-view/scripts/build_view.py, then republish the artifact"})
    return []


@op("report.refresh", "R")
def report_refresh(cx, o, ctx):
    ctx["agent_todo"].append({"op": "report.refresh", "how": "python pm/skills/pm-report/scripts/report.py"})
    return []


@op("handoff.commit", "R")
def handoff_commit(cx, o, ctx):
    need(o, "to")
    ctx["agent_todo"].append({"op": "handoff.commit", "to": o["to"], "items": o.get("items", []),
                              "message": o.get("message"), "stack": bool(o.get("stack")),
                              "how": "crud.py export-items -> handoff.py commit -> output a single code-block packet; "
                                     "afterwards write handoff_to / handoff_state=pending back with task.set"})
    return []


@op("handoff.confirm")
def handoff_confirm(cx, o, ctx):
    need(o, "id")
    row = _get_task(cx, o["id"])
    if row["handoff_state"] != "pending" or not row["handoff_to"]:
        raise OpError(f"{row['id']} has no pending handoff")
    sets = {"handoff_state": "accepted", "owner": row["handoff_to"]}
    return _update(cx, o, row, sets)
