#!/usr/bin/env python3
"""init_db.py: create or upgrade the project-management database (one of the few scripts allowed to write without ops; see Requirements 6.2a).

  init_db.py [--sample] [--force] [--migrate]

  (no args)   create an empty database; never overwrites an existing one
  --sample    load the sample data (only for a freshly created database at rev=0)
  --force     delete and rebuild the database (a backup is taken first)
  --migrate   only add missing tables / indexes / triggers, never touch existing data; sets schema_version to 3
              (a v2 database cannot be migrated in place: rebuild with --force)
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
            print(json.dumps({"ok": False, "errors": ["no database to upgrade"]}, ensure_ascii=False))
            return 1
        common.backup_db()
        sql = SCHEMA.read_text(encoding="utf-8")
        sql = re.sub(r"CREATE (UNIQUE )?(TABLE|INDEX|TRIGGER) (?!IF NOT EXISTS)", r"CREATE \1\2 IF NOT EXISTS ", sql)
        cx = common.connect()
        cx.executescript(sql)
        cx.execute("INSERT INTO meta(key,value) VALUES('schema_version','3') ON CONFLICT(key) DO UPDATE SET value='3'")
        cx.close()
        print(json.dumps({"ok": True, "status": "migrated", "db": path.name}, ensure_ascii=False))
        return 0

    if path.exists():
        if not a.force:
            print(json.dumps({"ok": False, "errors": [f"{path.name} already exists; use --force to rebuild (a backup is taken first)"]}, ensure_ascii=False))
            return 1
        common.backup_db()
        path.unlink()

    cx = sqlite3.connect(str(path), isolation_level=None)
    cx.row_factory = sqlite3.Row
    cx.execute("PRAGMA foreign_keys=ON")
    cx.executescript(SCHEMA.read_text(encoding="utf-8"))
    for k, v in (("rev", "0"), ("project_name", cfg.get("project_name", "Project")), ("schema_version", "3")):
        cx.execute("INSERT INTO meta(key,value) VALUES (?,?)", (k, v))
    if a.sample:
        import sample
        sample.load(cx)
        cx.execute("INSERT INTO meta(key,value) VALUES ('sample','1')")
    cx.close()
    counts = {}
    cx = common.connect()
    for t in ("tasks", "specs", "features", "feature_deps", "requests", "request_questions", "doc_reviews",
              "arch_nodes", "arch_edges"):
        counts[t] = cx.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    cx.close()
    print(json.dumps({"ok": True, "status": "created", "db": path.name, "sample": a.sample, "counts": counts}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
