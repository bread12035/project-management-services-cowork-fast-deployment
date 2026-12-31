"""Shared helpers: paths, config, connection, workdays, hash, CLI helpers. Standard library only."""
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

LIB = Path(__file__).resolve().parent
DEFAULT_ROOT = LIB.parent.parent          # <working folder>/pm/lib/common.py -> working folder


def root():
    """Working folder. Override with the PM_ROOT environment variable (tests, multiple projects)."""
    return Path(os.environ.get("PM_ROOT") or DEFAULT_ROOT).resolve()


def config():
    """Shared pm/config.json, overlaid by <project folder>/project.json."""
    p = root() / "pm" / "config.json"
    if not p.exists():
        p = LIB.parent / "config.json"
    cfg = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    own = root() / "project.json"
    if own.exists():
        cfg.update(json.loads(own.read_text(encoding="utf-8")))
    return cfg


IMPLEMENTED_THEMES = ("ivory",)


def theme(cfg=None):
    """View theme. Only ivory is implemented; other values (paper, console) fall back to ivory with a warning on stderr."""
    t = (cfg if cfg is not None else config()).get("theme", "ivory")
    if t not in IMPLEMENTED_THEMES:
        import sys
        print(f"[warning] theme={t!r} is not implemented yet; using ivory", file=sys.stderr)
        return "ivory"
    return t


def layout(cfg=None):
    """Default state of the left and right columns on first load."""
    cfg = cfg if cfg is not None else config()
    lay = cfg.get("layout") or {}
    return {"left": lay.get("left") if lay.get("left") in ("full", "rail") else "full",
            "right": lay.get("right") if lay.get("right") in ("open", "closed") else "open"}


def db_path():
    return root() / config().get("db", "project.db")


def today():
    """Today. The PM_TODAY environment variable (YYYY-MM-DD) pins the date for reproducible sample views and tests."""
    return os.environ.get("PM_TODAY") or date.today().isoformat()


def connect(path=None):
    cx = sqlite3.connect(str(path or db_path()), isolation_level=None)   # manual BEGIN IMMEDIATE; no WAL
    cx.row_factory = sqlite3.Row
    cx.execute("PRAGMA foreign_keys=ON")
    cx.execute("PRAGMA busy_timeout=5000")
    return cx


def rel(path):
    """File path -> POSIX path relative to the working folder."""
    try:
        return Path(path).resolve().relative_to(root()).as_posix()
    except ValueError:
        return Path(path).as_posix()


def abspath(relpath):
    """Path under the project folder; the shared skills in arch/skills/ fall back to the repo."""
    p = root() / relpath
    if not p.exists() and str(relpath).startswith("arch/skills/"):
        return LIB.parent.parent / relpath
    return p


# ---- hash: always via pm/lib/hash.py ----
_hash_mod = None


def _hash_module():
    global _hash_mod
    if _hash_mod is None:
        p = LIB / "hash.py"
        spec = importlib.util.spec_from_file_location("pm_hash", p)
        _hash_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_hash_mod)
    return _hash_mod


def text_hash(text):
    return _hash_module().short_hash(text)


def file_hash(path):
    p = Path(path)
    if not p.is_absolute():
        p = root() / p
    return text_hash(p.read_text(encoding="utf-8"))


# ---- workdays (Mon-Fri, minus holidays) ----
def is_workday(d, holidays=()):
    return d.weekday() < 5 and d.isoformat() not in holidays


def add_workdays(d, n, holidays=()):
    step = 1 if n >= 0 else -1
    while n:
        d += timedelta(days=step)
        if is_workday(d, holidays):
            n -= step
    return d


def count_workdays(a, b, holidays=()):      # inclusive
    n, d = 0, a
    while d <= b:
        n += is_workday(d, holidays)
        d += timedelta(days=1)
    return n


def parse_date(s):
    return date.fromisoformat(s) if s else None


def natural(s):
    import re
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]


# ---- backups (before each batch; keep backup_keep copies) ----
def backup_db():
    src = db_path()
    if not src.exists():
        return None
    bdir = root() / "backups"
    bdir.mkdir(exist_ok=True)
    dst = bdir / f"{src.stem}-{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.db"
    shutil.copy2(src, dst)
    keep = int(config().get("backup_keep", 10))
    olds = sorted(bdir.glob(f"{src.stem}-*.db"))
    for p in olds[:-keep]:
        p.unlink()
    return dst


# ---- CLI helpers: wrap one op into a single-op batch (6.2a) ----
def new_batch_id():
    import random
    import string
    rnd = "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(4))
    return datetime.now().strftime("B-%Y%m%d-%H%M%S-") + rnd


def run_batch(batch, actor="cli", on_conflict="skip", dry_run=False, backup=True):
    sys.path.insert(0, str(LIB))
    import ops
    want = batch.get("project")
    if want and want != root().name:
        raise ValueError(f"this basket is for project {want!r}, not {root().name!r}")
    if backup and not dry_run:
        backup_db()
    cx = connect()
    try:
        return ops.apply_batch(cx, batch, actor=actor, dry_run=dry_run, on_conflict=on_conflict,
                               today=today(), holidays=config().get("holidays", []), cfg=config())
    finally:
        cx.close()


def run_ops(op_list, actor="cli", note=None, **kw):
    batch = {"format": "pm-changes/1", "batch_id": new_batch_id(), "ops": op_list}
    if note:
        batch["note"] = note
    return run_batch(batch, actor=actor, **kw)


def emit(result):
    """Print the result as JSON and return an exit code (0 ok, 1 validation failure, 2 system error)."""
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    if result.get("ok") is False:
        return 1
    return 0


def cli_op(op_dict, actor="cli", note=None, **kw):
    """A CLI command = a batch of one op. Returns the exit code."""
    try:
        return emit(run_ops([op_dict], actor=actor, note=note, **kw))
    except Exception as e:                       # OpError etc.: wrapped as a JSON error
        return emit({"ok": False, "status": "error", "errors": [str(e)]})


def fetch(cx, sql, args=()):
    return [dict(r) for r in cx.execute(sql, args).fetchall()]


def jload(s, default=None):
    try:
        return json.loads(s) if s else default
    except ValueError:
        return default
