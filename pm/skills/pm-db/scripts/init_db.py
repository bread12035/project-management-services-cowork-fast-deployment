#!/usr/bin/env python3
"""init_db.py: create or upgrade the project-management database (one of the few scripts allowed to write without ops; see Requirements 6.2a).

  init_db.py [--factory | --sample] [--force] [--migrate]

  (no args)   create an empty database; never overwrites an existing one
  --factory   Software Factory starting data: project name and the first requirement (factory.first_requirement in pm/config.json);
              all 8 steps are "not done yet". The database stays at rev 0
  --sample    load the sample data (only for a freshly created database at rev=0)
  --force     delete and rebuild the database (a backup is taken first)
  --migrate   upgrade an older database to schema version 6 without deleting anything: adds the missing tables / indexes / triggers,
              adds features.parent_id (filled in from the F-number prefix, e.g. F1-2 is a child of F1), converts old feature_edges rows
              into feature_deps, rebuilds tasks once if it still has the Chinese stage names (rows are kept, stages are mapped), and sets schema_version to 6. Legacy tables that are no longer used are left in place.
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


def seed_factory(cx, cfg):
    """Software Factory starting data. Calls the op function directly (not through apply_batch), so rev and events are untouched."""
    import ops_factory
    first = (cfg.get("factory") or {}).get("first_requirement") or {}
    ctx = {"cfg": cfg, "after_commit": [], "outputs": [], "agent_todo": [], "warnings": []}
    cx.execute("BEGIN")
    ops_factory.req_add(cx, {"title": first.get("title", "(new requirement)"), "body": first.get("body") or None}, ctx)
    cx.execute("COMMIT")
    for fn in ctx["after_commit"]:
        fn()


# legacy Chinese stage names (as unicode escapes, so the source stays English): requirements, design, build, test, verify
STAGE_MAP = {"\u9700\u6c42": "Requirements", "\u8a2d\u8a08": "Design", "\u958b\u767c": "Build", "Refactor": "Refactor", "\u6e2c\u8a66": "Test", "\u9a57\u8b49": "Verify"}


def rebuild_legacy_tasks(cx, sql):
    """Databases made before the English-only release have Chinese stage names in the tasks CHECK constraint.
    SQLite cannot change a CHECK in place, so the table is rebuilt once with the stage names mapped. No row is dropped."""
    row = cx.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='tasks'").fetchone()
    if not row or "'Requirements'" in row[0]:
        return False
    ddl = re.sub(r"CREATE TABLE (IF NOT EXISTS )?tasks \(", "CREATE TABLE tasks_new (", re.search(r"CREATE TABLE (?:IF NOT EXISTS )?tasks \(.*?\n\);", sql, re.S).group(0), count=1)
    cx.execute("PRAGMA foreign_keys=OFF")
    cx.execute("BEGIN")
    cx.execute(ddl)
    cols = [c[1] for c in cx.execute("PRAGMA table_info(tasks_new)")]
    case = "CASE stage " + " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in STAGE_MAP.items()) + " ELSE stage END"
    cx.execute(f"INSERT INTO tasks_new({', '.join(cols)}) SELECT " + ", ".join(case if c == "stage" else c for c in cols) + " FROM tasks")
    cx.execute("DROP TABLE tasks")
    cx.execute("ALTER TABLE tasks_new RENAME TO tasks")
    cx.execute("COMMIT")
    cx.execute("PRAGMA foreign_keys=ON")
    return True


def migrate_v4(cx):
    """The additive part of the upgrade that plain CREATE ... IF NOT EXISTS cannot do."""
    crit = [c[1] for c in cx.execute("PRAGMA table_info(cf_criteria)")]
    if crit:                                                          # Step 3 fields of /set-acceptance-criteria
        for col, ddl in (("steps", "TEXT"), ("checker", "TEXT CHECK (checker IS NULL OR checker IN ('code','llm_rubric','human'))"), ("rubric", "TEXT"), ("source", "TEXT")):
            if col not in crit:
                cx.execute(f"ALTER TABLE cf_criteria ADD COLUMN {col} {ddl}")
    cols = [c[1] for c in cx.execute("PRAGMA table_info(features)")]
    if "parent_id" not in cols:
        cx.execute("ALTER TABLE features ADD COLUMN parent_id TEXT REFERENCES features(id)")
    ids = {r[0] for r in cx.execute("SELECT id FROM features")}
    for fid in sorted(ids):
        if "-" in fid and fid.rsplit("-", 1)[0] in ids:
            cx.execute("UPDATE features SET parent_id=? WHERE id=? AND parent_id IS NULL", (fid.rsplit("-", 1)[0], fid))
    has_edges = cx.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='feature_edges'").fetchone()
    if has_edges:
        for src, dst in cx.execute("SELECT src, dst FROM feature_edges").fetchall():
            if dst.rsplit("-", 1)[0] == src:        # parent -> child: already expressed by parent_id
                continue
            cx.execute("INSERT OR IGNORE INTO feature_deps(feature_id, depends_on) VALUES (?,?)", (dst, src))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--factory", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--migrate", action="store_true")
    a = ap.parse_args(argv)
    path = common.db_path()
    cfg = common.config()
    if a.sample and a.factory:
        print(json.dumps({"ok": False, "errors": ["use either --sample or --factory"]}, ensure_ascii=False))
        return 1

    if a.migrate:
        if not path.exists():
            print(json.dumps({"ok": False, "errors": ["no database to upgrade"]}, ensure_ascii=False))
            return 1
        common.backup_db()
        sql = SCHEMA.read_text(encoding="utf-8")
        sql = re.sub(r"CREATE (UNIQUE )?(TABLE|INDEX|TRIGGER) (?!IF NOT EXISTS)", r"CREATE \1\2 IF NOT EXISTS ", sql)
        cx = common.connect()
        rebuild_legacy_tasks(cx, sql)
        cx.executescript(sql)
        migrate_v4(cx)
        cx.execute("INSERT INTO meta(key,value) VALUES('schema_version','6') ON CONFLICT(key) DO UPDATE SET value='6'")
        cx.commit()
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
    for k, v in (("rev", "0"), ("project_name", cfg.get("project_name", "Project")), ("schema_version", "6")):
        cx.execute("INSERT INTO meta(key,value) VALUES (?,?)", (k, v))
    if a.sample:
        import sample
        sample.load(cx)
        cx.execute("INSERT INTO meta(key,value) VALUES ('sample','1')")
    if a.factory:
        seed_factory(cx, cfg)
    cx.close()
    counts = {}
    cx = common.connect()
    for t in ("tasks", "specs", "features", "feature_deps",
              "arch_nodes", "arch_edges", "cf_requirements", "cf_steps"):
        counts[t] = cx.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    cx.close()
    print(json.dumps({"ok": True, "status": "created", "db": path.name, "sample": a.sample, "factory": a.factory, "counts": counts}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
