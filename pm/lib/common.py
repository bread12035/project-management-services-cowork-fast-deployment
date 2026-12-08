"""共用：路徑、設定、連線、工作天、hash、CLI 輔助。只用標準函式庫。"""
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

LIB = Path(__file__).resolve().parent
DEFAULT_ROOT = LIB.parent.parent          # <working folder>/pm/lib/common.py → working folder


def root():
    """working folder。測試或多專案時可用環境變數 PM_ROOT 覆蓋。"""
    return Path(os.environ.get("PM_ROOT") or DEFAULT_ROOT).resolve()


def config():
    p = root() / "pm" / "config.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


IMPLEMENTED_THEMES = ("ivory",)


def theme(cfg=None):
    """畫面主題。本期只實作 ivory；其他值（paper、console）退回 ivory 並警告（stderr）。"""
    t = (cfg if cfg is not None else config()).get("theme", "ivory")
    if t not in IMPLEMENTED_THEMES:
        import sys
        print(f"[警告] theme={t!r} 本期未實作，改用 ivory", file=sys.stderr)
        return "ivory"
    return t


def layout(cfg=None):
    """左右欄第一次載入的預設狀態。"""
    cfg = cfg if cfg is not None else config()
    lay = cfg.get("layout") or {}
    return {"left": lay.get("left") if lay.get("left") in ("full", "rail") else "full",
            "right": lay.get("right") if lay.get("right") in ("open", "closed") else "open"}


def db_path():
    return root() / config().get("db", "project_A.db")


def today():
    """今天；環境變數 PM_TODAY（YYYY-MM-DD）可固定日期，方便重現範例畫面與測試。"""
    return os.environ.get("PM_TODAY") or date.today().isoformat()


def connect(path=None):
    cx = sqlite3.connect(str(path or db_path()), isolation_level=None)   # 手動 BEGIN IMMEDIATE；不開 WAL
    cx.row_factory = sqlite3.Row
    cx.execute("PRAGMA foreign_keys=ON")
    cx.execute("PRAGMA busy_timeout=5000")
    return cx


def rel(path):
    """檔案路徑 → 相對於 working folder 的 POSIX 路徑。"""
    try:
        return Path(path).resolve().relative_to(root()).as_posix()
    except ValueError:
        return Path(path).as_posix()


def abspath(relpath):
    return root() / relpath


# ---- hash：一律呼叫 pm-handoff/scripts/hash.py（兩邊同一份演算法）----
_hash_mod = None


def _hash_module():
    global _hash_mod
    if _hash_mod is None:
        p = LIB.parent / "skills" / "pm-handoff" / "scripts" / "hash.py"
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


# ---- 工作天（週一到週五，扣掉 holidays）----
def is_workday(d, holidays=()):
    return d.weekday() < 5 and d.isoformat() not in holidays


def add_workdays(d, n, holidays=()):
    step = 1 if n >= 0 else -1
    while n:
        d += timedelta(days=step)
        if is_workday(d, holidays):
            n -= step
    return d


def count_workdays(a, b, holidays=()):      # 含頭尾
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


# ---- 備份（每批次前；保留 backup_keep 份）----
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


# ---- CLI 輔助：把「一個 op」包成只有一個 op 的批次（6.2a）----
def new_batch_id():
    import random
    import string
    rnd = "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(4))
    return datetime.now().strftime("B-%Y%m%d-%H%M%S-") + rnd


def run_batch(batch, actor="cli", on_conflict="skip", dry_run=False, backup=True):
    sys.path.insert(0, str(LIB))
    import ops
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
    """把結果印成 JSON 並回傳 exit code（0 成功、1 驗證失敗、2 系統錯誤）。"""
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    if result.get("ok") is False:
        return 1
    return 0


def cli_op(op_dict, actor="cli", note=None, **kw):
    """CLI 命令 = 一個 op 的批次。回傳 exit code。"""
    try:
        return emit(run_ops([op_dict], actor=actor, note=note, **kw))
    except Exception as e:                       # OpError 等：包成 JSON 錯誤
        return emit({"ok": False, "status": "error", "errors": [str(e)]})


def fetch(cx, sql, args=()):
    return [dict(r) for r in cx.execute(sql, args).fetchall()]


def jload(s, default=None):
    try:
        return json.loads(s) if s else default
    except ValueError:
        return default
