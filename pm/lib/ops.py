"""操作登記表與批次套用（唯一寫入入口）。

- op 類型：W（直接寫入）、R（只記錄請求，回傳 agent_todo）、W+R（寫入後回傳待辦，登記為 W）。
- apply_batch：冪等（batch_id）、整批原子、衝突處理（skip/warn/abort）、rev +1、寫 events。
"""
import sqlite3
from datetime import date

from common import add_workdays, count_workdays, is_workday  # noqa: F401  (給 ops_*.py 共用)

OPS = {}                                   # op 名稱 → (處理函式, 類型 "W" 或 "R")


class OpError(Exception):
    pass


class Conflict(Exception):                 # expect 與目前值不同
    def __init__(self, items):
        self.items = items


def op(name, kind="W"):
    def deco(fn):
        OPS[name] = (fn, kind)
        return fn
    return deco


def check_expect(ctx, o, row):
    """前端看到的舊值（expect）與目前值比對；依 on_conflict 處理：skip／abort 丟出 Conflict，warn 只警告。"""
    bad = [{"field": k, "expected": v, "actual": row[k]}
           for k, v in (o.get("expect") or {}).items() if row[k] != v]
    if not bad:
        return
    if ctx["on_conflict"] == "warn":
        ctx["warnings"] += [f"{o.get('id')}.{b['field']} 已從 {b['expected']!r} 變成 {b['actual']!r}" for b in bad]
    else:
        raise Conflict(bad)


def chg(entity, kind, note, field="-", old=None, new=None):
    """一筆實際變更（會寫成一筆 events）。"""
    return {"entity": entity, "kind": kind, "field": field, "from": old, "to": new, "note": note}


def need(o, *keys):
    for k in keys:
        if o.get(k) in (None, ""):
            raise OpError(f"{o.get('op')} 缺少欄位 {k}")


def load_all():
    import ops_task, ops_dag, ops_sdd, ops_arch, ops_dream, ops_factory  # noqa: F401,E401  註冊 op


def _retry_id(bid):
    base, sep, n = bid.rpartition("-r")
    return f"{base}-r{int(n) + 1}" if sep and n.isdigit() else f"{bid}-r1"


def apply_batch(cx, batch, *, actor="agent", dry_run=False, on_conflict="skip", today=None, holidays=(), cfg=None):
    load_all()
    bid = batch["batch_id"]
    if cx.execute("SELECT 1 FROM applied_batches WHERE batch_id=?", (bid,)).fetchone():
        return {"ok": True, "status": "already_applied"}
    ctx = {"actor": actor, "warnings": [], "agent_todo": [], "cascaded": [], "outputs": [],
           "on_conflict": on_conflict, "today": today or date.today().isoformat(),
           "holidays": set(holidays), "cfg": cfg or {}, "after_commit": [], "batch_id": bid,
           "note": batch.get("note"), "dag_dirty": False, "dag_committed": False}
    changes, skipped, conflicts = [], [], []
    cx.execute("BEGIN IMMEDIATE")
    try:
        for i, o in enumerate(batch.get("ops", []), 1):
            entry = OPS.get(o.get("op"))
            if entry is None:
                raise OpError(f"第 {i} 個操作：不認得的 op {o.get('op')!r}")
            fn, kind = entry
            cx.execute("SAVEPOINT one_op")
            try:
                got = fn(cx, o, ctx) or []
                cx.execute("RELEASE one_op")
                changes += got
                if kind == "R":
                    cx.execute("INSERT INTO events(entity, who, kind, batch_id) VALUES (?,?,?,?)",
                               (o.get("id") or o.get("spec") or o.get("job") or o.get("to") or o.get("req"), actor,
                                o["op"] + ".requested", bid))
            except Conflict as c:
                cx.execute("ROLLBACK TO one_op")
                cx.execute("RELEASE one_op")
                item = {"index": i, "op": o["op"], "id": o.get("id"), "conflicts": c.items}
                (conflicts if on_conflict == "abort" else skipped).append((item, o))
            except OpError as e:
                raise OpError(f"第 {i} 個操作：{e}") from None
            except sqlite3.Error as e:
                raise OpError(f"第 {i} 個操作：資料庫規則不允許（{e}）") from None
        if ctx["dag_dirty"] and not ctx["dag_committed"] and ctx["cfg"].get("dag_autocommit", True):
            import ops_dag
            changes += ops_dag.auto_commit(cx, ctx)
        rev0 = int(cx.execute("SELECT value FROM meta WHERE key='rev'").fetchone()[0])
        if conflicts:                                       # abort：整批不套用、不登記
            cx.execute("ROLLBACK")
            return {"ok": False, "status": "aborted", "rev_before": rev0, "rev_after": rev0,
                    "conflicts": [c[0] for c in conflicts]}
        rev1 = rev0 + (1 if changes else 0)                 # 沒有實際變更（只有 R 類或沒變化）→ rev 不變
        if changes:
            cx.execute("UPDATE meta SET value=? WHERE key='rev'", (str(rev1),))
        cx.execute("INSERT INTO applied_batches(batch_id, base_rev, rev_after, summary) VALUES (?,?,?,?)",
                   (bid, batch.get("base_rev"), rev1, f"略過 {len(skipped)} 個" if skipped else None))
        for c in changes:
            note = c.get("note") or f"{c['field']}: {c['from']} → {c['to']}"
            cx.execute("INSERT INTO events(entity, who, kind, note, batch_id) VALUES (?,?,?,?,?)",
                       (c["entity"], actor, c["kind"], note, bid))
        retry = None
        if skipped:                                         # 可直接再貼的 JSON：expect 已換成目前值
            ops = []
            for item, o in skipped:
                now = {c["field"]: c["actual"] for c in item["conflicts"]}
                ops.append({**o, "expect": {**(o.get("expect") or {}), **now}})
            retry = {"format": "pm-changes/1", "batch_id": _retry_id(bid), "base_rev": rev1, "ops": ops}
        warns = list(ctx["warnings"])
        base = batch.get("base_rev")
        if base is not None and int(base) != rev0:           # 軟檢查：期間被改過的實體
            touched = sorted({r[0] for r in cx.execute(
                "SELECT e.entity FROM events e JOIN applied_batches a ON a.batch_id=e.batch_id "
                "WHERE a.rev_after > ? AND e.batch_id<>? AND e.entity IS NOT NULL", (int(base), bid))})
            warns.append(f"base_rev {base} 與目前 rev {rev0} 不同：畫面可能是舊的"
                         + (f"；期間被改過：{', '.join(touched)}" if touched else ""))
        cx.execute("ROLLBACK" if dry_run else "COMMIT")
        if not dry_run:
            for fn in ctx["after_commit"]:                  # 衍生檔：commit 成功之後才做
                try:
                    fn()
                except Exception as e:                      # 衍生檔失敗不影響已寫入的資料
                    warns.append(f"衍生檔產生失敗：{e}")
        return {"ok": True, "status": "dry_run" if dry_run else "applied", "rev_before": rev0,
                "rev_after": rev0 if dry_run else rev1,
                "changes": [{k: c[k] for k in ("entity", "kind", "field", "from", "to")} for c in changes],
                "cascaded": ctx["cascaded"], "skipped": [s[0] for s in skipped], "retry": retry,
                "warnings": warns, "agent_todo": ctx["agent_todo"], "outputs": ctx["outputs"]}
    except Exception:
        try:
            cx.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
