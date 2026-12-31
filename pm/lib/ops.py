"""Operation registry and batch application (the single write entry point).

- op kinds: W (writes directly), R (only records a request and returns agent_todo),
  W+R (writes, then returns a todo; registered as W).
- apply_batch: idempotent (batch_id), atomic per batch, conflict handling (skip/warn/abort),
  rev +1 only on a real change, writes events, runs after_commit hooks for derived files.
"""
import sqlite3
from datetime import date

from common import add_workdays, count_workdays, is_workday  # noqa: F401  (shared with ops_*.py)

OPS = {}                                   # op name -> (handler, kind "W" or "R")


class OpError(Exception):
    pass


class Conflict(Exception):                 # expect differs from the current value
    def __init__(self, items):
        self.items = items


def op(name, kind="W"):
    def deco(fn):
        OPS[name] = (fn, kind)
        return fn
    return deco


def check_expect(ctx, o, row):
    """Compare the old values the UI saw (expect) with the current ones.
    on_conflict decides: skip / abort raise Conflict, warn only warns."""
    bad = [{"field": k, "expected": v, "actual": row[k]}
           for k, v in (o.get("expect") or {}).items() if row[k] != v]
    if not bad:
        return
    if ctx["on_conflict"] == "warn":
        ctx["warnings"] += [f"{o.get('id')}.{b['field']} changed from {b['expected']!r} to {b['actual']!r}" for b in bad]
    else:
        raise Conflict(bad)


def chg(entity, kind, note, field="-", old=None, new=None):
    """One real change (written as one events row)."""
    return {"entity": entity, "kind": kind, "field": field, "from": old, "to": new, "note": note}


def need(o, *keys):
    for k in keys:
        if o.get(k) in (None, ""):
            raise OpError(f"{o.get('op')} is missing field {k}")


def load_all():
    import ops_task, ops_feature, ops_arch, ops_factory, ops_proto  # noqa: F401,E401  (registers the ops)


def _retry_id(bid):
    base, sep, n = bid.rpartition("-r")
    return f"{base}-r{int(n) + 1}" if sep and n.isdigit() else f"{bid}-r1"


def apply_batch(cx, batch, *, actor="agent", dry_run=False, on_conflict="skip", today=None, holidays=(), cfg=None):
    load_all()
    bid = batch["batch_id"]
    if cx.execute("SELECT 1 FROM applied_batches WHERE batch_id=?", (bid,)).fetchone():
        return {"ok": True, "status": "already_applied"}
    done = [b for b in batch.get("contains") or [] if cx.execute("SELECT 1 FROM applied_batches WHERE batch_id=?", (b,)).fetchone()]
    if done:                                                # a newer version of a basket that was applied: it repeats those changes
        return {"ok": False, "status": "contains_applied", "applied": done,
                "errors": [f"this basket still holds the changes of {', '.join(done)}, which was already applied; nothing was changed. "
                           "Publish the rebuilt page and open it once: it keeps only the newer changes. Then read the basket again."]}
    ctx = {"actor": actor, "warnings": [], "agent_todo": [], "cascaded": [], "outputs": [],
           "on_conflict": on_conflict, "today": today or date.today().isoformat(),
           "holidays": set(holidays), "cfg": cfg or {}, "after_commit": [], "batch_id": bid,
           "note": batch.get("note")}
    changes, skipped, conflicts = [], [], []
    cx.execute("BEGIN IMMEDIATE")
    try:
        for i, o in enumerate(batch.get("ops", []), 1):
            entry = OPS.get(o.get("op"))
            if entry is None:
                raise OpError(f"operation {i}: unknown op {o.get('op')!r}")
            fn, kind = entry
            cx.execute("SAVEPOINT one_op")
            try:
                got = fn(cx, o, ctx) or []
                cx.execute("RELEASE one_op")
                changes += got
                if kind == "R":
                    cx.execute("INSERT INTO events(entity, who, kind, batch_id) VALUES (?,?,?,?)",
                               (o.get("id") or o.get("spec") or o.get("to") or o.get("req"), actor,
                                o["op"] + ".requested", bid))
            except Conflict as c:
                cx.execute("ROLLBACK TO one_op")
                cx.execute("RELEASE one_op")
                item = {"index": i, "op": o["op"], "id": o.get("id"), "conflicts": c.items}
                (conflicts if on_conflict == "abort" else skipped).append((item, o))
            except OpError as e:
                raise OpError(f"operation {i}: {e}") from None
            except sqlite3.Error as e:
                raise OpError(f"operation {i}: rejected by a database rule ({e})") from None
        rev0 = int(cx.execute("SELECT value FROM meta WHERE key='rev'").fetchone()[0])
        if conflicts:                                       # abort: nothing applied, nothing registered
            cx.execute("ROLLBACK")
            return {"ok": False, "status": "aborted", "rev_before": rev0, "rev_after": rev0,
                    "conflicts": [c[0] for c in conflicts]}
        rev1 = rev0 + (1 if changes else 0)                 # no real change (only R ops, or nothing changed) -> rev stays
        if changes:
            cx.execute("UPDATE meta SET value=? WHERE key='rev'", (str(rev1),))
        cx.execute("INSERT INTO applied_batches(batch_id, base_rev, rev_after, summary) VALUES (?,?,?,?)",
                   (bid, batch.get("base_rev"), rev1, f"skipped {len(skipped)}" if skipped else None))
        for c in changes:
            note = c.get("note") or f"{c['field']}: {c['from']} -> {c['to']}"
            cx.execute("INSERT INTO events(entity, who, kind, note, batch_id) VALUES (?,?,?,?,?)",
                       (c["entity"], actor, c["kind"], note, bid))
        retry = None
        if skipped:                                         # JSON that can be pasted again: expect now holds the current values
            ops = []
            for item, o in skipped:
                now = {c["field"]: c["actual"] for c in item["conflicts"]}
                ops.append({**o, "expect": {**(o.get("expect") or {}), **now}})
            retry = {"format": "pm-changes/1", "batch_id": _retry_id(bid), "base_rev": rev1, "ops": ops}
        warns = list(ctx["warnings"])
        base = batch.get("base_rev")
        if base is not None and int(base) != rev0:           # soft check: entities changed in between
            touched = sorted({r[0] for r in cx.execute(
                "SELECT e.entity FROM events e JOIN applied_batches a ON a.batch_id=e.batch_id "
                "WHERE a.rev_after > ? AND e.batch_id<>? AND e.entity IS NOT NULL", (int(base), bid))})
            warns.append(f"base_rev {base} differs from the current rev {rev0}: the view may be stale"
                         + (f"; changed in between: {', '.join(touched)}" if touched else ""))
        cx.execute("ROLLBACK" if dry_run else "COMMIT")
        if not dry_run:
            for fn in ctx["after_commit"]:                  # derived files: only after a successful commit
                try:
                    fn()
                except Exception as e:                      # a derived-file failure does not affect committed data
                    warns.append(f"derived file failed: {e}")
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
