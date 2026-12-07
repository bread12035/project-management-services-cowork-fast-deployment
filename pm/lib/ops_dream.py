"""Dreaming（筆記 → wiki → review → domain knowledge）的 op。"""
import json
import re
import shutil

import common
from ops import OpError, chg, need, op


def _run(cx, rid):
    row = cx.execute("SELECT * FROM dream_runs WHERE id=?", (rid,)).fetchone()
    if row is None:
        raise OpError(f"找不到 run #{rid}")
    return row


@op("dream.run.start")
def run_start(cx, o, ctx):
    need(o, "job")
    if cx.execute("SELECT 1 FROM dream_jobs WHERE id=?", (o["job"],)).fetchone() is None:
        raise OpError(f"找不到 job {o['job']}")
    cur = cx.execute("INSERT INTO dream_runs(job_id) VALUES (?)", (o["job"],))
    ctx["outputs"].append({"op": "dream.run.start", "run_id": cur.lastrowid})
    return [chg(o["job"], "dream.run.start", f"開始 run #{cur.lastrowid}")]


@op("dream.run.finish")
def run_finish(cx, o, ctx):
    need(o, "run", "status")
    r = _run(cx, o["run"])
    cx.execute("UPDATE dream_runs SET status=?, finished_at=datetime('now','localtime'), stats=?, note=? WHERE id=?",
               (o["status"], json.dumps(o["stats"], ensure_ascii=False) if o.get("stats") else None, o.get("note"), o["run"]))
    return [chg(r["job_id"], "dream.run.finish", f"run #{o['run']} {o['status']}", "status", r["status"], o["status"])]


@op("dream.run", "R")
def dream_run(cx, o, ctx):
    need(o, "job")
    ctx["agent_todo"].append({"op": "dream.run", "job": o["job"],
                              "how": "依 pm-dream/references/dreaming-protocol.md 執行 " + o["job"]})
    return []


def _title(text, fallback):
    m = re.search(r"^title:\s*(.+)$", text, re.M) or re.search(r"^#\s+(.+)$", text, re.M)
    return m.group(1).strip().strip('"') if m else fallback


def _front(text, key):
    m = re.search(rf"^{key}:\s*(.+)$", text, re.M)
    return m.group(1).strip().strip('"') if m else None


@op("dream.sync")
def dream_sync(cx, o, ctx):
    out = []
    root = common.root() / "dreaming"
    for f in sorted((root / "notes").glob("*.md")):
        relp = common.rel(f)
        text = f.read_text(encoding="utf-8")
        h = common.text_hash(text)
        row = cx.execute("SELECT * FROM notes WHERE path=?", (relp,)).fetchone()
        if row is None:
            cx.execute("INSERT INTO notes(path, title, day, source_kind, source_ref, status, hash) VALUES (?,?,?,?,?, 'pending', ?)",
                       (relp, _title(text, f.stem), _front(text, "date") or f.stem[:10],
                        _front(text, "source_kind") or "manual", _front(text, "source_ref"), h))
            out.append(chg(relp, "dream.sync", f"新筆記 {f.name}"))
        elif row["hash"] != h:
            cx.execute("UPDATE notes SET hash=?, title=? WHERE id=?", (h, _title(text, f.stem), row["id"]))
            out.append(chg(relp, "dream.sync", f"筆記內容變了 {f.name}", "hash", row["hash"], h))
    for f in sorted((root / "wiki").glob("*.md")):
        relp = "wiki/" + f.name
        text = f.read_text(encoding="utf-8")
        h = common.text_hash(text)
        row = cx.execute("SELECT * FROM wiki_pages WHERE path=?", (relp,)).fetchone()
        if row is None:
            cx.execute("INSERT INTO wiki_pages(path, title, status, hash) VALUES (?,?, 'draft', ?)", (relp, _title(text, f.stem), h))
            out.append(chg(relp, "dream.sync", f"新 wiki 頁 {relp}（draft）"))
        elif row["hash"] != h:
            cx.execute("UPDATE wiki_pages SET hash=?, version=version+1, updated_at=datetime('now','localtime') WHERE path=?", (h, relp))
            out.append(chg(relp, "dream.sync", f"wiki 頁內容變了 {relp}", "hash", row["hash"], h))
    return out


@op("note.add")
def note_add(cx, o, ctx):
    need(o, "path", "title", "source_kind")
    p = common.abspath(o["path"])
    h = common.file_hash(p) if p.exists() else None
    dup = cx.execute("SELECT id FROM notes WHERE path=? OR (hash IS NOT NULL AND hash=?)", (o["path"], h)).fetchone()
    if dup:
        return []
    cur = cx.execute("INSERT INTO notes(path, title, day, source_kind, source_ref, counts, hash, run_id) VALUES (?,?,?,?,?,?,?,?)",
                     (o["path"], o["title"], ctx["today"], o["source_kind"], o.get("source_ref"),
                      json.dumps(o["counts"], ensure_ascii=False) if o.get("counts") else None, h, o.get("run")))
    return [chg(f"note:{cur.lastrowid}", "note.add", f"新筆記 {o['title']}")]


@op("review.add")
def review_add(cx, o, ctx):
    need(o, "page", "kind", "proposed", "confidence")
    cur = cx.execute("INSERT INTO wiki_reviews(page_path, kind, proposed_path, summary, diff, source_notes, confidence, conflict, run_id) "
                     "VALUES (?,?,?,?,?,?,?,?,?)",
                     (o["page"], o["kind"], o["proposed"], o.get("summary"), o.get("diff"),
                      json.dumps(o.get("notes") or []), o["confidence"], 1 if o.get("conflict") else 0, o.get("run")))
    return [chg(f"review:{cur.lastrowid}", "review.add", f"待審 {o['page']}（{o['kind']}，信心 {o['confidence']}）")]


def _review(cx, rid):
    row = cx.execute("SELECT * FROM wiki_reviews WHERE id=?", (rid,)).fetchone()
    if row is None:
        raise OpError(f"找不到 review #{rid}")
    if row["status"] != "pending":
        raise OpError(f"review #{rid} 已 {row['status']}")
    return row


@op("review.approve")
def review_approve(cx, o, ctx):
    need(o, "id")
    r = _review(cx, o["id"])
    res = o.get("resolution")
    if r["conflict"] and not res:
        raise OpError(f"review #{r['id']} 與舊內容衝突，approve 必須指定 resolution（keep_new｜keep_old｜merged_manually）")
    prop = common.abspath(r["proposed_path"])
    dest = common.root() / "dreaming" / r["page_path"]
    if res != "keep_old":
        if not prop.exists():
            raise OpError(f"找不到提案檔 {r['proposed_path']}")
        h = common.file_hash(prop)
        text = prop.read_text(encoding="utf-8")
        old = cx.execute("SELECT version FROM wiki_pages WHERE path=?", (r["page_path"],)).fetchone()
        cx.execute("INSERT INTO wiki_pages(path, title, status, version, hash) VALUES (?,?, 'approved', 1, ?) "
                   "ON CONFLICT(path) DO UPDATE SET status='approved', version=version+1, hash=excluded.hash, "
                   "title=excluded.title, updated_at=datetime('now','localtime')",
                   (r["page_path"], _title(text, r["page_path"]), h))
        ctx["after_commit"].append(lambda: (dest.parent.mkdir(parents=True, exist_ok=True), shutil.copyfile(prop, dest)))
    cx.execute("UPDATE wiki_reviews SET status='approved', resolution=?, decided_at=datetime('now','localtime'), decided_by=? WHERE id=?",
               (res, ctx["actor"], r["id"]))
    for nid in json.loads(r["source_notes"]):
        cx.execute("UPDATE notes SET status='merged' WHERE id=?", (nid,))
    return [chg(f"review:{r['id']}", "review.approve", f"核准 {r['page_path']}" + (f"（{res}）" if res else ""),
                "status", "pending", "approved")]


@op("review.reject")
def review_reject(cx, o, ctx):
    need(o, "id")
    r = _review(cx, o["id"])
    cx.execute("UPDATE wiki_reviews SET status='rejected', decided_at=datetime('now','localtime'), decided_by=? WHERE id=?",
               (ctx["actor"], r["id"]))
    return [chg(f"review:{r['id']}", "review.reject", f"退回 {r['page_path']}" + (f"：{o['reason']}" if o.get("reason") else ""),
                "status", "pending", "rejected")]


@op("domain.draft")
def domain_draft(cx, o, ctx):
    need(o, "name", "path")
    v = cx.execute("SELECT COALESCE(MAX(version),0)+1 FROM domain_knowledge WHERE name=?", (o["name"],)).fetchone()[0]
    p = common.abspath(o["path"])
    cur = cx.execute("INSERT INTO domain_knowledge(name, version, path, status, covers, hash) VALUES (?,?,?, 'draft', ?, ?)",
                     (o["name"], v, o["path"], json.dumps(o["covers"]) if o.get("covers") else None,
                      common.file_hash(p) if p.exists() else None))
    ctx["outputs"].append({"op": "domain.draft", "id": cur.lastrowid, "version": v})
    return [chg(f"domain:{o['name']}", "domain.draft", f"{o['name']} v{v} 草稿")]


@op("domain.approve")
def domain_approve(cx, o, ctx):
    need(o, "id")
    row = cx.execute("SELECT * FROM domain_knowledge WHERE id=?", (o["id"],)).fetchone()
    if row is None:
        raise OpError(f"找不到 domain #{o['id']}")
    if row["status"] == "approved":
        return []
    p = common.abspath(row["path"])
    h = common.file_hash(p) if p.exists() else row["hash"]
    cx.execute("UPDATE domain_knowledge SET status='approved', approved_at=?, hash=? WHERE id=?", (ctx["today"], h, row["id"]))
    return [chg(f"domain:{row['name']}", "domain.approve", f"{row['name']} v{row['version']} 核准", "status", "draft", "approved")]


@op("dream.job")
def dream_job(cx, o, ctx):
    need(o, "id")
    row = cx.execute("SELECT * FROM dream_jobs WHERE id=?", (o["id"],)).fetchone()
    if row is None:
        raise OpError(f"找不到 job {o['id']}")
    sets = {k: (1 if o[k] else 0) if k == "enabled" else o[k] for k in ("enabled", "cron", "owner") if k in o}
    out = [chg(o["id"], "dream.job", None, k, row[k], v) for k, v in sets.items() if row[k] != v]
    if out:
        cx.execute(f"UPDATE dream_jobs SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), o["id"]))
        ctx["agent_todo"].append({"op": "dream.job", "id": o["id"], "how": "同步 Cowork 排程任務（建立、停用或改時間），external_id 記回 dream_jobs"})
    return out
