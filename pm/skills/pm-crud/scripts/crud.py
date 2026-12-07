#!/usr/bin/env python3
"""crud.py：任務 CRUD、套用 pm-changes/1 批次、文字捷徑解析、匯出交接項目。所有寫入都經 ops.apply_batch。

  init [--sample]
  list [--status S] [--stage S] [--json]
  show T-106
  apply-batch [--file F | stdin] [--dry-run] [--on-conflict skip|warn|abort] [--actor NAME]
  parse "T-105 延後 3 天"            文字捷徑 → ops JSON（只解析，不寫入）
  task add|set|shift|remove ...      單一 op 的包裝
  dep add|remove TASK AFTER
  snapshot --json                    給 build_view／report 用（唯讀）
  export-items --to code --feature F1-3 | --task T-105 --kinds spec,dag,tasks,decisions --out FILE
  backup
退出碼：0 成功、1 驗證失敗、2 系統錯誤。
"""
import argparse
import json
import re
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parents[3] / "lib"
sys.path.insert(0, str(LIB))
import common  # noqa: E402

STATUS_WORDS = {"backlog": "backlog", "待辦": "todo", "todo": "todo", "進行中": "doing", "doing": "doing",
                "review": "review", "審核": "review", "完成": "done", "done": "done"}


# ---------- 文字捷徑（6.5）----------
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
        if (m := re.fullmatch(r"(T-\d+)\s*(?:→|->|=>)\s*(\S+)", s)) and m.group(2).lower() in STATUS_WORDS:
            ops.append({"op": "task.set", "id": m.group(1), "status": STATUS_WORDS[m.group(2).lower()]})
        elif m := re.fullmatch(r"(T-\d+)\s*完成", s):
            ops.append({"op": "task.set", "id": m.group(1), "status": "done"})
        elif m := re.fullmatch(r"(T-\d+)\s*進度\s*(\d+)\s*%?", s):
            ops.append({"op": "task.set", "id": m.group(1), "pct": int(m.group(2))})
        elif m := re.fullmatch(r"(T-\d+)\s*負責\s*(.+)", s):
            ops.append({"op": "task.set", "id": m.group(1), "owner": m.group(2).strip()})
        elif m := re.fullmatch(r"(T-\d+)\s*(延後|提前)\s*(\d+)\s*天", s):
            ops.append({"op": "task.shift", "id": m.group(1), "days": int(m.group(3)) * (1 if m.group(2) == "延後" else -1)})
        elif m := re.fullmatch(r"(T-\d+)\s*時程\s*(\d{1,2}/\d{1,2})\s*[–\-~到]\s*(\d{1,2}/\d{1,2})", s):
            ops.append({"op": "task.set", "id": m.group(1), "start_date": md(m.group(2)), "end_date": md(m.group(3))})
        elif m := re.fullmatch(r"(T-\d+)\s*前置\s*(T-\d+)", s):
            ops.append({"op": "dep.add", "task": m.group(1), "after": m.group(2)})
        elif m := re.fullmatch(r"(T-\d+)\s*核准", s):
            ops.append({"op": "task.set", "id": m.group(1), "approval": "approved"})
        elif m := re.fullmatch(r"新增任務[：:]\s*(.+)", s):
            parts = [p.strip() for p in re.split(r"[；;]", m.group(1)) if p.strip()]
            o = {"op": "task.add", "title": parts[0]}
            keys = {"階段": "stage", "負責": "owner", "skill": "skill", "spec": "spec_id"}
            for p in parts[1:]:
                k, _, v = p.partition("=")
                if k.strip() in keys:
                    o[keys[k.strip()]] = v.strip()
                elif k.strip() == "前置":
                    o["after"] = [x.strip() for x in v.split(",") if x.strip()]
                elif k.strip() in ("開始", "結束"):
                    o["start_date" if k.strip() == "開始" else "end_date"] = md(v.strip())
            if "stage" not in o:
                bad.append({"line": n, "text": s, "reason": "新增任務需要「階段=」"})
                continue
            ops.append(o)
        elif m := re.fullmatch(r"刪除\s*(T-\d+)", s):
            ops.append({"op": "task.remove", "id": m.group(1), "confirm": False, "_needs_confirm": True})
        elif m := re.fullmatch(r"採納建議\s*#?(\d+)", s):
            ops.append({"op": "advice.adopt", "id": int(m.group(1))})
        elif m := re.fullmatch(r"展開\s*([\w\-]+)", s):
            ops.append({"op": "spec.expand", "spec": m.group(1)})
        elif s == "更新畫面":
            ops.append({"op": "view.refresh"})
        elif s == "更新報告":
            ops.append({"op": "report.refresh"})
        else:
            bad.append({"line": n, "text": s, "reason": "無法解析（不猜測）"})
    return ops, bad


def extract_json(text):
    """容忍外層程式碼框與多餘文字。"""
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < i:
        raise ValueError("找不到 JSON 物件")
    return json.loads(t[i:j + 1])


# ---------- 唯讀查詢 ----------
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
        print(json.dumps({"ok": False, "errors": [f"找不到任務 {a.id}"]}, ensure_ascii=False))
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


# ---------- 寫入（單一 op 的批次）----------
def cmd_apply(a):
    text = Path(a.file).read_text(encoding="utf-8") if a.file else sys.stdin.read()
    try:
        batch = extract_json(text)
    except ValueError as e:
        return common.emit({"ok": False, "status": "invalid_json", "errors": [f"JSON 不合法：{e}"]}) or 1
    if batch.get("format") != "pm-changes/1" or "batch_id" not in batch or not isinstance(batch.get("ops"), list):
        return common.emit({"ok": False, "status": "invalid_format", "errors": ["需要 format=pm-changes/1、batch_id、ops[]"]})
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
    p.add_argument("--kinds", default="spec,dag,tasks,decisions"); p.add_argument("--out"); p.set_defaults(fn=cmd_export)
    p = sub.add_parser("backup"); p.set_defaults(fn=cmd_backup)
    a = ap.parse_args(argv)
    if a.cmd == "task" and a.action == "add" and not (a.title and a.stage):
        ap.error("task add 需要 --title 與 --stage")
    if a.cmd == "task" and a.action in ("set", "shift", "remove") and not a.id:
        ap.error(f"task {a.action} 需要任務 id")
    try:
        return a.fn(a) or 0
    except Exception as e:
        print(json.dumps({"ok": False, "status": "error", "errors": [str(e)]}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
