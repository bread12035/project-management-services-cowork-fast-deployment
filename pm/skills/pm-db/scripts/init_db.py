#!/usr/bin/env python3
"""init_db.py：建立或升級專案管理資料庫（唯一允許不經 ops 寫入的腳本之一，見 Requirements 6.2a）。

  init_db.py [--factory | --sample] [--force] [--migrate]

  （無參數）  建立空資料庫；已存在則不覆蓋
  --factory   Coding Factory 起始資料：專案名稱、Dreaming 兩條排程，以及第一個需求（pm/config.json 的 factory.first_requirement），
              8 個步驟都是「尚未完成」。資料庫維持 rev 0
  --sample    載入舊的範例資料「訂單通知服務」（只能用在剛建立、rev=0 的空庫）
  --force     刪除舊庫重建（會先備份）
  --migrate   只補缺的表／索引／trigger，不動既有資料；schema_version 設為 3（舊庫會多出 cf_* 六張表）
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
    """Coding Factory 起始資料。直接呼叫 op 函式（不經 apply_batch），所以不動 rev、不寫 events。"""
    import ops_factory
    for jid, name, cron, scope, out in (
            ("D1", "Dreaming 1：抽取筆記", "每天 02:00", {"read": ["這個專案的對話", "working folder 的對話"], "extract": "決策、領域概念、踩過的坑；不收私人或與專案無關的內容"}, "dreaming/notes/"),
            ("D2", "Dreaming 2：整理 LLM wiki", "每週日 03:00", {"read": ["dreaming/notes/ 裡尚未併入的筆記"], "conflict": "新舊內容不一致時，不覆蓋，標成衝突交給你決定"}, "dreaming/wiki/")):
        cx.execute("INSERT INTO dream_jobs(id, name, cron, enabled, owner, scope, out_dir) VALUES (?,?,?,1,'你',?,?)",
                   (jid, name, cron, json.dumps(scope, ensure_ascii=False), out))
    first = (cfg.get("factory") or {}).get("first_requirement") or {}
    ctx = {"cfg": cfg, "after_commit": [], "outputs": [], "agent_todo": [], "warnings": []}
    cx.execute("BEGIN")
    ops_factory.req_add(cx, {"title": first.get("title", "（新需求）"), "body": first.get("body") or None}, ctx)
    cx.execute("COMMIT")
    for fn in ctx["after_commit"]:
        fn()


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
        print(json.dumps({"ok": False, "errors": ["--sample 與 --factory 擇一"]}, ensure_ascii=False))
        return 1

    if a.migrate:
        if not path.exists():
            print(json.dumps({"ok": False, "errors": ["沒有資料庫可升級"]}, ensure_ascii=False))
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
            print(json.dumps({"ok": False, "errors": [f"{path.name} 已存在；要重建請加 --force（會先備份）"]}, ensure_ascii=False))
            return 1
        common.backup_db()
        path.unlink()

    cx = sqlite3.connect(str(path), isolation_level=None)
    cx.row_factory = sqlite3.Row
    cx.execute("PRAGMA foreign_keys=ON")
    cx.executescript(SCHEMA.read_text(encoding="utf-8"))
    for k, v in (("rev", "0"), ("project_name", cfg.get("project_name", "專案")), ("schema_version", "3")):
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
    for t in ("tasks", "specs", "features", "feature_edges", "dag_commits", "sdd_questions", "arch_nodes", "arch_edges",
              "notes", "wiki_reviews", "cf_requirements", "cf_steps"):
        counts[t] = cx.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    cx.close()
    print(json.dumps({"ok": True, "status": "created", "db": path.name, "sample": a.sample, "factory": a.factory, "counts": counts}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
