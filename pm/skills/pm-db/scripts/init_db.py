#!/usr/bin/env python3
"""init_db.py：建立或升級專案管理資料庫（唯一允許不經 ops 寫入的腳本之一，見 Requirements 6.2a）。

  init_db.py [--sample] [--force] [--migrate]

  （無參數）  建立空資料庫；已存在則不覆蓋
  --sample    載入範例資料（只能用在剛建立、rev=0 的空庫）
  --force     刪除舊庫重建（會先備份）
  --migrate   只補缺的表／索引／trigger，不動既有資料；schema_version 設為 2
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parents[3] / "lib"
sys.path.insert(0, str(LIB))
import common  # noqa: E402

SCHEMA = Path(__file__).resolve().parents[1] / "assets" / "schema.sql"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--migrate", action="store_true")
    a = ap.parse_args(argv)
    path = common.db_path()
    cfg = common.config()

    if a.migrate:
        if not path.exists():
            print(json.dumps({"ok": False, "errors": ["沒有資料庫可升級"]}, ensure_ascii=False))
            return 1
        common.backup_db()
        sql = SCHEMA.read_text(encoding="utf-8")
        sql = re.sub(r"CREATE (UNIQUE )?(TABLE|INDEX|TRIGGER) (?!IF NOT EXISTS)", r"CREATE \1\2 IF NOT EXISTS ", sql)
        cx = common.connect()
        cx.executescript(sql)
        cx.execute("INSERT INTO meta(key,value) VALUES('schema_version','2') ON CONFLICT(key) DO UPDATE SET value='2'")
        cx.close()
        print(json.dumps({"ok": True, "status": "migrated", "db": path.name}, ensure_ascii=False))
        return 0

    if path.exists():
        if not a.force:
            print(json.dumps({"ok": False, "errors": [f"{path.name} 已存在；要重建請加 --force（會先備份）"]}, ensure_ascii=False))
            return 1
        common.backup_db()
        path.unlink()

    cx = sqlite3.connect(str(path), isolation_level=None)
    cx.row_factory = sqlite3.Row
    cx.execute("PRAGMA foreign_keys=ON")
    cx.executescript(SCHEMA.read_text(encoding="utf-8"))
    for k, v in (("rev", "0"), ("project_name", cfg.get("project_name", "專案")), ("schema_version", "2")):
        cx.execute("INSERT INTO meta(key,value) VALUES (?,?)", (k, v))
    if a.sample:
        import sample
        sample.load(cx)
        cx.execute("INSERT INTO meta(key,value) VALUES ('sample','1')")
    cx.close()
    counts = {}
    cx = common.connect()
    for t in ("tasks", "specs", "features", "feature_edges", "dag_commits", "sdd_questions", "arch_nodes", "arch_edges",
              "notes", "wiki_reviews"):
        counts[t] = cx.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    cx.close()
    print(json.dumps({"ok": True, "status": "created", "db": path.name, "sample": a.sample, "counts": counts}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
