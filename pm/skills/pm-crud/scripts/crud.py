#!/usr/bin/env python3
"""crud.py: task CRUD, apply pm-changes/1 batches, text-shortcut parsing, export handoff items. Every write goes through ops.apply_batch.

  init [--sample]
  list [--status S] [--stage S] [--json]
  show T-106
  apply-batch [--file F | stdin] [--dry-run] [--on-conflict skip|warn|abort] [--actor NAME]
  parse "T-105 delay 3 days"         text shortcut -> ops JSON (parse only, writes nothing)
  task add|set|shift|remove ...      single-op wrappers
  dep add|remove TASK AFTER
  snapshot --json                    for build_view / report (read-only)
  export-items --to code --feature F1-3 | --task T-105 --kinds spec,features,tasks,decisions --out FILE
  backup
Exit codes: 0 ok, 1 validation failure, 2 system error.
"""
import argparse
import json
import re
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parents[3] / "lib"
sys.path.insert(0, str(LIB))
import common  # noqa: E402

STATUS_WORDS = {"backlog": "backlog", "todo": "todo", "doing": "doing", "in-progress": "doing", "review": "review",
                "done": "done", "complete": "done"}
FEATURE_STATUS_WORDS = {"todo": "todo", "draft": "draft", "doing": "doing", "review": "review", "done": "done"}


# ---------- text shortcuts (6.5) ----------
def parse_text(text, today=None):
    year = (today or common.today())[:4]

    def md(s):
        m, d = s.split("/")
        return f"{year}-{int(m):02d}-{int(d):02d}"
    ops, bad = [], []
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        m = None
        if (m := re.fullmatch(r"(T-\d+)\s*(?:->|=>)\s*(\S+)", s)) and m.group(2).lower() in STATUS_WORDS:
            ops.append({"op": "task.set", "id": m.group(1), "status": STATUS_WORDS[m.group(2).lower()]})
        elif (m := re.fullmatch(r"(F\d+(?:-\d+)*)\s*(?:->|=>)\s*(\S+)", s)) and m.group(2).lower() in FEATURE_STATUS_WORDS:
            ops.append({"op": "feature.set", "id": m.group(1), "status": FEATURE_STATUS_WORDS[m.group(2).lower()]})
        elif m := re.fullmatch(r"(T-\d+)\s+done", s, re.I):
            ops.append({"op": "task.set", "id": m.group(1), "status": "done"})
        elif m := re.fullmatch(r"(T-\d+)\s+progress\s+(\d+)\s*%?", s, re.I):
            ops.append({"op": "task.set", "id": m.group(1), "pct": int(m.group(2))})
        elif m := re.fullmatch(r"(T-\d+)\s+owner\s+(.+)", s, re.I):
            ops.append({"op": "task.set", "id": m.group(1), "owner": m.group(2).strip()})
        elif m := re.fullmatch(r"(T-\d+)\s+(delay|advance)\s+(\d+)\s+days?", s, re.I):
            ops.append({"op": "task.shift", "id": m.group(1), "days": int(m.group(3)) * (1 if m.group(2).lower() == "delay" else -1)})
        elif m := re.fullmatch(r"(T-\d+)\s+schedule\s+(\d{1,2}/\d{1,2})\s*(?:-|to|~)\s*(\d{1,2}/\d{1,2})", s, re.I):
            ops.append({"op": "task.set", "id": m.group(1), "start_date": md(m.group(2)), "end_date": md(m.group(3))})
        elif m := re.fullmatch(r"(T-\d+)\s+after\s+(T-\d+)", s, re.I):
            ops.append({"op": "dep.add", "task": m.group(1), "after": m.group(2)})
        elif m := re.fullmatch(r"(T-\d+)\s+approve", s, re.I):
            ops.append({"op": "task.set", "id": m.group(1), "approval": "approved"})
        elif m := re.fullmatch(r"(F\d+(?:-\d+)*)\s+needs\s+(F\d+(?:-\d+)*)", s, re.I):
            ops.append({"op": "feature.dep.add", "feature": m.group(1), "after": m.group(2)})
        elif m := re.fullmatch(r"add task:\s*(.+)", s, re.I):
            parts = [p.strip() for p in re.split(r";", m.group(1)) if p.strip()]
            o = {"op": "task.add", "title": parts[0]}
            keys = {"stage": "stage", "owner": "owner", "skill": "skill", "spec": "spec_id", "feature": "feature"}
            for p in parts[1:]:
                k, _, v = p.partition("=")
                k = k.strip().lower()
                if k in keys:
                    o[keys[k]] = v.strip()
                elif k == "after":
                    o["after"] = [x.strip() for x in v.split(",") if x.strip()]
                elif k in ("start", "end"):
                    o["start_date" if k == "start" else "end_date"] = md(v.strip())
            if "stage" not in o:
                bad.append({"line": n, "text": s, "reason": "add task needs 'stage='"})
                continue
            ops.append(o)
        elif m := re.fullmatch(r"add feature:\s*(.+)", s, re.I):
            parts = [p.strip() for p in re.split(r";", m.group(1)) if p.strip()]
            o = {"op": "feature.add", "title": parts[0]}
            for p in parts[1:]:
                k, _, v = p.partition("=")
                k = k.strip().lower()
                if k in ("parent", "status", "summary"):
                    o[k] = v.strip()
                elif k == "needs":
                    o["depends"] = [x.strip() for x in v.split(",") if x.strip()]
            ops.append(o)
        elif m := re.fullmatch(r"new request:\s*(.+)", s, re.I):
            parts = [p.strip() for p in re.split(r";", m.group(1)) if p.strip()]
            o = {"op": "request.start", "title": parts[0]}
            for p in parts[1:]:
                k, _, v = p.partition("=")
                if k.strip().lower() == "feature":
                    o["feature"] = v.strip()
            ops.append(o)
        elif m := re.fullmatch(r"(accept|reject|fix)\s+finding\s+#?(\d+)", s, re.I):
            st = {"accept": "accepted", "reject": "rejected", "fix": "fixed"}[m.group(1).lower()]
            ops.append({"op": "finding.set", "id": int(m.group(2)), "status": st})
        elif m := re.fullmatch(r"review\s+(REQ-\d+)", s, re.I):
            ops.append({"op": "request.review", "request": m.group(1).upper()})
        elif m := re.fullmatch(r"design\s+(REQ-\d+)", s, re.I):
            ops.append({"op": "request.design", "request": m.group(1).upper()})
        elif m := re.fullmatch(r"remove\s+(T-\d+)", s, re.I):
            ops.append({"op": "task.remove", "id": m.group(1), "confirm": False, "_needs_confirm": True})
        elif m := re.fullmatch(r"adopt advice\s*#?(\d+)", s, re.I):
            ops.append({"op": "advice.adopt", "id": int(m.group(1))})
        elif m := re.fullmatch(r"expand\s+([\w\-]+)", s, re.I):
            ops.append({"op": "spec.expand", "spec": m.group(1)})
        elif s.lower() == "refresh view":
            ops.append({"op": "view.refresh"})
        elif s.lower() == "refresh report":
            ops.append({"op": "report.refresh"})
        else:
            bad.append({"line": n, "text": s, "reason": "cannot parse (no guessing)"})
    return ops, bad


def extract_json(text):
    """Tolerates an outer code fence and extra text."""
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < i:
        raise ValueError("no JSON object found")
    return json.loads(t[i:j + 1])


# ---------- read-only queries ----------
def cmd_list(a):
    cx = common.connect()
    sql, args = "SELECT * FROM tasks WHERE 1=1", []
    if a.status:
        sql += " AND status=?"
        args.append(STATUS_WORDS.get(a.status, a.status))
    if a.stage:
        sql += " AND stage=?"
        args.append(a.stage)
    rows = common.fetch(cx, sql + " ORDER BY id", args)
    cx.close()
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print(f"{r['id']}  {r['status']:<7} {r['pct']:>3}%  {r['stage']:<8} {r['owner'] or '-':<10} {r['start_date']}~{r['end_date']}  {r['title']}")
    return 0


def cmd_show(a):
    cx = common.connect()
    row = cx.execute("SELECT * FROM tasks WHERE id=?", (a.id,)).fetchone()
    if row is None:
        print(json.dumps({"ok": False, "errors": [f"task {a.id} not found"]}, ensure_ascii=False))
        return 1
    out = dict(row)
    out["deps"] = [r[0] for r in cx.execute("SELECT depends_on FROM task_deps WHERE task_id=?", (a.id,))]
    out["events"] = common.fetch(cx, "SELECT at, who, kind, note FROM events WHERE entity=? ORDER BY id DESC LIMIT 10", (a.id,))
    cx.close()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_snapshot(a):
    import viewdata
    cx = common.connect()
    print(json.dumps(viewdata.core(cx), ensure_ascii=False, indent=2))
    cx.close()
    return 0


# ---------- writes (single-op batches) ----------
def cmd_apply(a):
    text = Path(a.file).read_text(encoding="utf-8") if a.file else sys.stdin.read()
    try:
        batch = extract_json(text)
    except ValueError as e:
        return common.emit({"ok": False, "status": "invalid_json", "errors": [f"invalid JSON: {e}"]}) or 1
    if batch.get("format") != "pm-changes/1" or "batch_id" not in batch or not isinstance(batch.get("ops"), list):
        return common.emit({"ok": False, "status": "invalid_format", "errors": ["needs format=pm-changes/1, batch_id and ops[]"]})
    try:
        res = common.run_batch(batch, actor=a.actor, on_conflict=a.on_conflict or batch.get("on_conflict") or "skip", dry_run=a.dry_run)
    except Exception as e:
        return common.emit({"ok": False, "status": "error", "errors": [str(e)]})
    return common.emit(res)


def cmd_parse(a):
    ops, bad = parse_text(a.text)
    print(json.dumps({"ops": ops, "unparsed": bad}, ensure_ascii=False, indent=2))
    return 1 if bad else 0


def cmd_task(a):
    if a.action == "add":
        o = {"op": "task.add", "title": a.title, "stage": a.stage}
        for k in ("owner", "skill", "spec_id", "start_date", "end_date"):
            if getattr(a, k, None):
                o[k] = getattr(a, k)
        if a.after:
            o["after"] = a.after.split(",")
    elif a.action == "set":
        o = {"op": "task.set", "id": a.id}
        for k in ("title", "stage", "status", "owner", "approval", "start_date", "end_date", "skill", "spec_id", "note"):
            if getattr(a, k, None) is not None:
                o[k] = STATUS_WORDS.get(getattr(a, k), getattr(a, k)) if k == "status" else getattr(a, k)
        if a.pct is not None:
            o["pct"] = a.pct
    elif a.action == "shift":
        o = {"op": "task.shift", "id": a.id, "days": a.days}
    else:
        o = {"op": "task.remove", "id": a.id, "confirm": bool(a.confirm)}
    return common.cli_op(o, actor=a.actor)


def cmd_dep(a):
    return common.cli_op({"op": "dep.add" if a.action == "add" else "dep.remove", "task": a.task, "after": a.after}, actor=a.actor)


def cmd_backup(a):
    p = common.backup_db()
    print(json.dumps({"ok": True, "backup": common.rel(p) if p else None}, ensure_ascii=False))
    return 0


def cmd_init(a):
    import subprocess
    cmd = [sys.executable, str(Path(__file__).resolve().parents[2] / "pm-db" / "scripts" / "init_db.py")]
    if a.sample:
        cmd.append("--sample")
    return subprocess.call(cmd)


def cmd_export(a):
    import handoff_export
    cx = common.connect()
    try:
        items = handoff_export.build_items(cx, feature=a.feature, task=a.task, kinds=a.kinds.split(","))
    except ValueError as e:
        print(json.dumps({"ok": False, "errors": [str(e)]}, ensure_ascii=False))
        return 1
    finally:
        cx.close()
    out = {"to": a.to, "feature": a.feature, "task": a.task, "items": items}
    text = json.dumps(out, ensure_ascii=False, indent=2)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, "out": a.out, "items": [f"{i['kind']}:{i['id']}" for i in items]}, ensure_ascii=False))
    else:
        print(text)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("--sample", action="store_true"); p.set_defaults(fn=cmd_init)
    p = sub.add_parser("list"); p.add_argument("--status"); p.add_argument("--stage"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_list)
    p = sub.add_parser("show"); p.add_argument("id"); p.set_defaults(fn=cmd_show)
    p = sub.add_parser("snapshot"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_snapshot)
    p = sub.add_parser("apply-batch"); p.add_argument("--file"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--on-conflict", default=None, choices=["skip", "warn", "abort"]); p.add_argument("--actor", default="agent"); p.set_defaults(fn=cmd_apply)
    p = sub.add_parser("parse"); p.add_argument("text"); p.set_defaults(fn=cmd_parse)
    p = sub.add_parser("task"); p.add_argument("action", choices=["add", "set", "shift", "remove"]); p.add_argument("id", nargs="?")
    p.add_argument("--title"); p.add_argument("--stage"); p.add_argument("--status"); p.add_argument("--owner"); p.add_argument("--approval")
    p.add_argument("--skill"); p.add_argument("--spec-id", dest="spec_id"); p.add_argument("--start-date", dest="start_date"); p.add_argument("--end-date", dest="end_date")
    p.add_argument("--after"); p.add_argument("--note"); p.add_argument("--pct", type=int); p.add_argument("--days", type=int); p.add_argument("--confirm", action="store_true")
    p.add_argument("--actor", default="cli"); p.set_defaults(fn=cmd_task)
    p = sub.add_parser("dep"); p.add_argument("action", choices=["add", "remove"]); p.add_argument("task"); p.add_argument("after"); p.add_argument("--actor", default="cli"); p.set_defaults(fn=cmd_dep)
    p = sub.add_parser("export-items"); p.add_argument("--to", default="code"); p.add_argument("--feature"); p.add_argument("--task")
    p.add_argument("--kinds", default="spec,features,tasks,decisions"); p.add_argument("--out"); p.set_defaults(fn=cmd_export)
    p = sub.add_parser("backup"); p.set_defaults(fn=cmd_backup)
    a = ap.parse_args(argv)
    if a.cmd == "task" and a.action == "add" and not (a.title and a.stage):
        ap.error("task add needs --title and --stage")
    if a.cmd == "task" and a.action in ("set", "shift", "remove") and not a.id:
        ap.error(f"task {a.action} needs a task id")
    try:
        return a.fn(a) or 0
    except Exception as e:
        print(json.dumps({"ok": False, "status": "error", "errors": [str(e)]}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
