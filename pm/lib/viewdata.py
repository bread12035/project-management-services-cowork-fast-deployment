"""組出 `pm-data`（內嵌到 view.html 的唯讀快照）。唯讀；欄位清單見 pm-view/references/view-data-contract.md。"""
import json
from datetime import date, datetime, timedelta

import common
import dagcore
import factorycore
import ops_dag
import ops_sdd
import reportcore


def core(cx):
    cfg = common.config()
    hol = set(cfg.get("holidays", []))
    tasks = common.fetch(cx, "SELECT * FROM tasks ORDER BY id")
    deps = {}
    for r in cx.execute("SELECT task_id, depends_on FROM task_deps ORDER BY depends_on"):
        deps.setdefault(r[0], []).append(r[1])
    for t in tasks:
        t["deps"] = deps.get(t["id"], [])
        t["workdays"] = reportcore.workdays(t, hol)
    ids = [int(t["id"][2:]) for t in tasks]
    return {"project": cfg.get("project_name", "專案"), "rev": int(cx.execute("SELECT value FROM meta WHERE key='rev'").fetchone()[0]),
            "today": common.today(), "db_name": common.db_path().name, "tasks": tasks,
            "next_task_id": f"T-{max(ids, default=100) + 1}", "sample": bool(cx.execute("SELECT 1 FROM meta WHERE key='sample'").fetchone())}


def _dag(cx, tasks):
    snap = ops_dag.snapshot(cx)
    feats = {r["id"]: r for r in common.fetch(cx, "SELECT * FROM features")}
    ids = sorted(feats, key=common.natural)
    edges = [tuple(e) for e in snap["edges"]]
    lay = dagcore.layout(ids, edges)
    ftasks = {}
    for f, t in cx.execute("SELECT feature_id, task_id FROM feature_tasks ORDER BY task_id"):
        ftasks.setdefault(f, []).append(t)
    tby = {t["id"]: t for t in tasks}
    weight = {f: sum(tby[t]["workdays"] for t in ftasks.get(f, []) if tby[t]["status"] != "done") for f in ids}
    w, path = dagcore.critical_path(ids, edges, weight)
    while path and weight.get(path[0], 0) == 0 and len(path) > 1:
        path = path[1:]                                   # 畫面顯示略去開頭權重為 0 的節點
    ups, downs = {}, {}
    for s, d in edges:
        ups.setdefault(d, []).append(s)
        downs.setdefault(s, []).append(d)
    nodes = []
    for i in ids:
        f = feats[i]
        n_open = cx.execute("SELECT COUNT(*) FROM sdd_items WHERE feature_id=? AND kind='open' AND status='active'", (i,)).fetchone()[0]
        n_dec = cx.execute("SELECT COUNT(*) FROM sdd_items WHERE feature_id=? AND kind='decision' AND status='active'", (i,)).fetchone()[0]
        nodes.append({**f, "tasks": ftasks.get(i, []), "up": sorted(ups.get(i, []), key=common.natural),
                      "down": sorted(downs.get(i, []), key=common.natural), "layout": lay[i],
                      "blocked_by": [u for u in ups.get(i, []) if feats[u]["status"] != "done"],
                      "open_n": n_open, "decided_n": n_dec})
    commits = common.fetch(cx, "SELECT id, parent, title, note, who, session_id, tag, snapshot, snapshot_hash, at FROM dag_commits")
    order = {c["id"]: c for c in commits}
    prev_snap = {"features": [], "edges": []}
    chain = sorted(commits, key=lambda c: common.natural(c["id"]))
    for c in chain:
        s = json.loads(c["snapshot"])
        d = dagcore.diff(prev_snap, s)
        c["added_nodes"], c["added_edges"] = d["nodes_added"], d["edges_added"]
        c["stat"] = dagcore.stat_line(d)
        c["snap"] = s
        prev_snap = s
    versions, last = [], {"features": [], "edges": []}
    head = ops_dag.head(cx)
    for c in chain:
        if c["tag"]:
            d = dagcore.diff(last, c["snap"])
            versions.append({"tag": c["tag"], "commit": c["id"], "at": c["at"][:10], "stat": dagcore.stat_line(d),
                             "nodes": len(d["nodes_added"]), "edges": len(d["edges_added"]),
                             "current": bool(head and c["id"] == head["id"])})
            last = c["snap"]
    snaps = {}                                              # 版本快照（唯讀檢視用）：只放 id／標題／狀態與座標
    for c in chain:
        if c["tag"]:
            sn = c["snap"]
            sids = sorted([f["id"] for f in sn["features"]], key=common.natural)
            sed = [tuple(e) for e in sn["edges"]]
            slay = dagcore.layout(sids, sed)
            snaps[c["tag"]] = {"commit": c["id"], "edges": [list(e) for e in sed],
                               "features": [{"id": f["id"], "title": f["title"], "status": f["status"], "layout": slay[f["id"]]}
                                            for f in sorted(sn["features"], key=lambda f: common.natural(f["id"]))]}
    for c in chain:
        c.pop("snapshot", None)
        c.pop("snap", None)
    return {"snapshots": snaps, "features": nodes, "edges": [list(e) for e in edges], "commits": list(reversed(chain)), "versions": list(reversed(versions)),
            "critical_path": {"weight": w, "path": path}, "head": head["id"] if head else None,
            "dirty": ops_dag.dirty(cx), "blocked": [n["id"] for n in nodes if n["blocked_by"]]}


def _sdd(cx, dag):
    sessions = common.fetch(cx, "SELECT * FROM sdd_sessions ORDER BY started_at DESC, id DESC")
    if not sessions:
        return {"sessions": [], "current": None}
    cur = next((s for s in sessions if s["status"] in ("active", "paused")), sessions[0])
    sid = cur["id"]
    qs = common.fetch(cx, "SELECT * FROM sdd_questions WHERE session_id=? ORDER BY seq", (sid,))
    for q in qs:
        q["options"] = common.jload(q["options"], [])
    items = common.fetch(cx, "SELECT * FROM sdd_items WHERE session_id=? AND status='active' ORDER BY id", (sid,))
    props = common.fetch(cx, "SELECT * FROM sdd_proposals WHERE session_id=? ORDER BY id", (sid,))
    for p in props:
        p["parent_ids"] = common.jload(p["parent_ids"], [])
    fnode = next((f for f in dag["features"] if f["id"] == cur["feature_id"]), None)
    task = cx.execute("SELECT id, title FROM tasks WHERE id=?", (cur["task_id"],)).fetchone() if cur["task_id"] else None
    specs = [r[0] for r in cx.execute("SELECT DISTINCT spec_id FROM tasks WHERE spec_id IS NOT NULL AND id IN "
                                      "(SELECT task_id FROM feature_tasks WHERE feature_id=?)", (cur["feature_id"],))]
    if fnode and fnode.get("spec_id") and fnode["spec_id"] not in specs:
        specs.append(fnode["spec_id"])
    pv = ops_sdd.preview(cx, sid)
    plan_text = ops_sdd.render_plan(ops_sdd.plan_features(cx))
    dom = cx.execute("SELECT name, version FROM domain_knowledge WHERE status='approved' ORDER BY version DESC LIMIT 1").fetchone()
    return {"sessions": [{k: s[k] for k in ("id", "feature_id", "task_id", "status", "stage", "q_total")} for s in sessions],
            "current": {**cur, "skills": common.fetch(cx, "SELECT * FROM sdd_skills WHERE session_id=? ORDER BY rowid", (sid,)),
                        "questions": qs, "items": items, "proposals": props, "feature": fnode, "task": dict(task) if task else None,
                        "answered": sum(1 for q in qs if q["status"] == "answered"), "specs": specs,
                        "upstream": fnode["up"] if fnode else [], "infra_ref": True,
                        "domain": f"{dom[0]} v{dom[1]}" if dom else None,
                        "preview": pv, "plan_preview": plan_text[:20000]},
            "stages": list(ops_sdd.STAGES)}


def _arch(cx):
    dias = common.fetch(cx, "SELECT * FROM arch_diagrams ORDER BY id")
    out = []
    for d in dias:
        nodes = common.fetch(cx, "SELECT * FROM arch_nodes WHERE diagram_id=? ORDER BY CAST(id AS INTEGER)", (d["id"],))
        edges = common.fetch(cx, "SELECT * FROM arch_edges WHERE diagram_id=? ORDER BY rowid", (d["id"],))
        ass = common.fetch(cx, "SELECT a.*, f.title AS ftitle FROM arch_assessments a JOIN features f ON f.id=a.feature_id WHERE diagram_id=? ORDER BY a.id", (d["id"],))
        for a in ass:
            a["node_ids"] = common.jload(a["node_ids"], [])
            a["infra_ids"] = common.jload(a["infra_ids"], [])
        out.append({**d, "nodes": nodes, "edges": edges, "assessments": ass})
    infra = common.fetch(cx, "SELECT * FROM infra_components ORDER BY rowid")
    ups = common.fetch(cx, "SELECT u.*, c.name FROM infra_updates u JOIN infra_components c ON c.id=u.component_id WHERE u.status='pending' ORDER BY u.id")
    return {"diagrams": out, "infra": infra, "infra_updates": ups,
            "assets": common.fetch(cx, "SELECT * FROM arch_assets ORDER BY id"),
            "last_sync": (common.fetch(cx, "SELECT * FROM infra_syncs ORDER BY id DESC LIMIT 1") or [None])[0]}


def _next_run(job, today):
    t = date.fromisoformat(today)
    if job["id"] == "D1":
        return (t + timedelta(days=1)).strftime("%m/%d") + " 02:00（台北時間）"
    days = (6 - t.weekday()) % 7 or 7                       # 下一個週日
    return (t + timedelta(days=days)).strftime("%m/%d") + " 03:00（台北時間）"


def _dream(cx, today):
    jobs = common.fetch(cx, "SELECT * FROM dream_jobs ORDER BY id")
    for j in jobs:
        j["scope"] = common.jload(j["scope"], {})
        runs = common.fetch(cx, "SELECT * FROM dream_runs WHERE job_id=? ORDER BY id DESC LIMIT 7", (j["id"],))
        for r in runs:
            r["stats"] = common.jload(r["stats"], {})
        j["runs"] = runs
        j["last"] = runs[0] if runs else None
        j["next"] = _next_run(j, today)
    notes = common.fetch(cx, "SELECT * FROM notes ORDER BY day DESC, id DESC")
    for n in notes:
        n["counts"] = common.jload(n["counts"], {})
    revs = common.fetch(cx, "SELECT * FROM wiki_reviews ORDER BY id")
    for r in revs:
        r["source_notes"] = common.jload(r["source_notes"], [])
    dom = (common.fetch(cx, "SELECT * FROM domain_knowledge WHERE status='approved' ORDER BY version DESC LIMIT 1") or [None])[0]
    bullets = []
    if dom:
        p = common.abspath(dom["path"])
        if p.exists():
            bullets = [l[2:].strip() for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("- ")]
        dom["covers"] = common.jload(dom["covers"], {})
    return {"jobs": jobs, "notes": notes, "reviews": revs, "domain": dom, "domain_bullets": bullets,
            "wiki_pages": common.fetch(cx, "SELECT path, title, status, version FROM wiki_pages ORDER BY path"),
            "pending_reviews": sum(1 for r in revs if r["status"] == "pending")}


def _handoff_state():
    root = common.root() / "handoff"
    log = []
    p = root / "log.jsonl"
    if p.exists():
        log = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    try:
        remotes = json.loads((root / "remotes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        remotes = {}
    outbox = []
    ob = root / "outbox"
    if ob.exists():
        for f in sorted(ob.glob("*.txt")):
            t = f.read_text(encoding="utf-8")
            if len(t) <= 50_000:
                outbox.append({"file": f.name, "text": t})
    return {"log": log[-20:], "remotes": remotes, "outbox_unacked": outbox}


def _handoff(cx, tasks, report, dag, dream):
    st = _handoff_state()
    tby = {t["id"]: t for t in tasks}
    pick = next((t for t in tasks if t["handoff_state"] == "pending"), None) or next((t for t in tasks if t["status"] == "doing"), tasks[0] if tasks else None)
    scen = {}
    if pick:
        t = pick
        node_ids = [f["id"] for f in dag["features"] if t["id"] in f["tasks"]]
        nodes = [f for f in dag["features"] if f["id"] in node_ids]
        down = sorted({d for n in nodes for d in n["down"]}, key=common.natural)
        up = sorted({u for n in nodes for u in n["up"]}, key=common.natural)
        fmap = {f["id"]: f for f in dag["features"]}
        decs = []
        for f in node_ids + down:
            decs += [r[0] for r in cx.execute("SELECT text FROM sdd_items WHERE feature_id=? AND kind='decision' AND status='active' ORDER BY id", (f,))]
        def lab(n, st=False):
            return f"{n['id']} {n['title']}" + (f"（{n['status']}）" if st else "")
        risks = [r for r in report["risks"] if t["id"] in r["tasks"]]
        nxt = [n for n in report["next"] if t["id"] in n]
        files = [r[0] for r in cx.execute("SELECT path FROM specs WHERE id=?", (t["spec_id"],))] if t["spec_id"] else []
        files += ["specs/plan.md"]
        items = [
            {"id": "spec", "title": "目標與規格", "desc": f"{t['spec_id'] or '（無）'} 規格與驗收條件", "chip": "規格 1" if t["spec_id"] else "無", "kind": "spec"},
            {"id": "progress", "title": "目前進度", "desc": f"{t['stage']} · 狀態 {t['status']} · {t['start_date'][5:]}~{t['end_date'][5:]}" +
             (" · 相關需求 " + "、".join(lab(n, True) for n in nodes) if nodes else ""), "chip": f"{t['pct']}%", "kind": "tasks"},
            {"id": "decisions", "title": "已做的決策", "desc": "來自 SDD Session：" + "、".join(decs) if decs else "（尚無）", "chip": f"{len(decs)} 筆", "kind": "decisions"},
            {"id": "dag", "title": "DAG 位置", "desc": "上游 " + ("、".join(up) or "—") + "；本身 " + ("、".join(lab(n) for n in nodes) or "—") + "；下游 " + ("、".join(down) or "—"),
             "chip": f"{len(nodes) + len(up) + len(down)} 節點", "kind": "dag"},
            {"id": "files", "title": "相關檔案", "desc": "、".join(files), "chip": f"{len(files)} 處", "kind": "files"},
            {"id": "risks", "title": "風險與卡點", "desc": "；".join(r["title"] + "：" + r["detail"] for r in risks) or "（無）", "chip": f"{len(risks)} 項", "kind": "notes"},
            {"id": "next", "title": "下一步", "desc": "；".join(nxt) or "（由 agent 撰寫）", "chip": f"{len(nxt)} 件", "kind": "notes"},
        ]
        first_spec = (f"先看 {t['spec_id']} 規格與 {len(decs)} 筆決策，" if t["spec_id"] else "") + "再接著處理下一步。"
        preview = [f"{t['id']} {t['title']}", f"目前 {t['pct']}%，狀態 {t['status']}。", "接手後" + first_spec] + (
            [f"注意：{risks[0]['detail']}"] if risks else [])
        scen["task"] = {"label": "任務卡片", "title": f"交接任務卡片 {t['id']} {t['title']}",
                        "sub": f"負責人：{t['owner'] or '—'} · 進度 {t['pct']}% · 到期 {t['end_date'][5:].replace('-', '/')}",
                        "items": items, "preview": preview, "task_id": t["id"], "feature": node_ids[0] if node_ids else None}
    j = next((j for j in dream["jobs"] if j["id"] == "D1"), None)
    if j:
        last = j["last"]
        scen["schedule"] = {"label": "排程", "title": f"交接排程「{j['name']}」",
                            "sub": f"{j['cron']} · 下次執行 {j['next'][:11]} · 目前由 {j['owner'] or '—'} 負責",
                            "items": [
                                {"id": "setting", "title": "排程設定", "desc": f"{j['cron']}（台北時間），{'已啟用' if j['enabled'] else '已停用'}", "chip": "1 條", "kind": "dream_job"},
                                {"id": "scope", "title": "讀取範圍", "desc": "與".join(j["scope"].get("read", [])), "chip": f"{len(j['scope'].get('read', []))} 處", "kind": "dream_job"},
                                {"id": "out", "title": "輸出位置", "desc": j["out_dir"] or "—", "chip": "1 處", "kind": "dream_job"},
                                {"id": "runs", "title": f"最近 {len(j['runs'])} 次結果", "desc": "、".join(f"{r['started_at'][5:10]} {r['status']}" for r in j["runs"]) or "尚無紀錄", "chip": f"{len(j['runs'])} 次", "kind": "dream_job"},
                                {"id": "perm", "title": "需要的權限", "desc": "讀取 working folder；接手人要自己授權", "chip": "1 項", "kind": "notes"},
                                {"id": "fail", "title": "失敗處理", "desc": "失敗時通知排程負責人，不會自動重跑", "chip": "1 項", "kind": "notes"}],
                            "preview": [f"排程「{j['name']}」{j['cron']}執行。", "交接後排程負責人改為新的負責人，失敗通知也改送給他。",
                                        "第一次執行前，請確認他已有 working folder 的讀取權限。"], "task_id": None, "feature": None}
    dom = dream["domain"]
    pages = len(dream["wiki_pages"])
    pend = dream["pending_reviews"]
    scen["dreaming"] = {"label": "Dreaming", "title": f"交接 Dreaming 知識庫「{dom['name'] if dom else '—'}」",
                        "sub": f"wiki {pages} 頁 · 筆記 {len(dream['notes'])} 則 · 待審 {pend} 項 · {len(dream['jobs'])} 條排程",
                        "items": [
                            {"id": "wiki", "title": "wiki 頁面", "desc": f"{pages} 頁，包含 " + "、".join(p["path"].split('/')[-1][:-3] for p in dream["wiki_pages"][:3]), "chip": f"{pages} 頁", "kind": "wiki"},
                            {"id": "review", "title": "待審 review", "desc": "接手人要決定核准或退回", "chip": f"{pend} 項", "kind": "notes"},
                            {"id": "jobs", "title": "排程", "desc": "Dreaming 1 與 Dreaming 2 的負責人一起轉移", "chip": f"{len(dream['jobs'])} 條", "kind": "dream_job"},
                            {"id": "domain", "title": "domain knowledge", "desc": f"v{dom['version']}，輸出在 {dom['path']}" if dom else "—", "chip": f"v{dom['version']}" if dom else "—", "kind": "domain"},
                            {"id": "terms", "title": "名詞與背景", "desc": "領域名詞表，以及重要決策的來源筆記", "chip": "2 份", "kind": "notes"},
                            {"id": "authority", "title": "審核權責", "desc": "之後新頁面由誰核准", "chip": "1 項", "kind": "notes"}],
                        "preview": [f"Dreaming 知識庫「{dom['name'] if dom else '—'}」交接。", f"{pages} 頁 wiki 已核准，{pend} 項待審。",
                                    "接手後兩條排程和審核權責一併轉移，舊筆記保留不刪。"], "task_id": None, "feature": None}
    rems = {}
    for to, rem in (st["remotes"] or {}).items():
        rems[to] = {"head": rem.get("head"), "acked": rem.get("acked"), "ahead": len(rem.get("chain", [])), "behind": 0}
    return {**st, "remote_status": rems, "scenarios": scen,
            "receivers": [{"id": "person:同事 A", "label": "同事 A"}, {"id": "person:同事 B", "label": "同事 B"},
                          {"id": "code", "label": "Claude agent（本機 Claude Code）"}, {"id": "channel:team", "label": "團隊頻道"}]}


def _specs(cx, remotes=None):
    rows = common.fetch(cx, "SELECT * FROM specs ORDER BY id")
    sent = {}                                                # 與上次交接相比 hash 有沒有變（從未交接 = 視為有變更）
    for rem in (remotes or {}).values():
        for key, h in (rem.get("hashes") or {}).items():
            sent[key] = h
    for s in rows:
        s["tasks"] = [r[0] for r in cx.execute("SELECT id FROM tasks WHERE spec_id=? ORDER BY id", (s["id"],))]
        s["changed"] = sent.get("spec:" + s["id"]) != s["hash"]
    draft = {}
    p = common.root() / "specs" / "openspec" / "refactor-notify" / "expand-draft.json"
    if p.exists():
        try:
            draft = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            draft = {}
    return rows, draft


def build_data(cx):
    base = core(cx)
    cfg = common.config()
    report = reportcore.compute(cx, cfg, base["today"])
    dag = _dag(cx, base["tasks"])
    dream = _dream(cx, base["today"])
    hstate = _handoff_state()
    specs, draft = _specs(cx, hstate["remotes"])
    done_sessions = common.fetch(cx, "SELECT id, feature_id, status FROM sdd_sessions WHERE status='finished' ORDER BY ended_at DESC")
    base.update({
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "applied_batches": [r[0] for r in cx.execute("SELECT batch_id FROM applied_batches ORDER BY applied_at DESC, rowid DESC LIMIT 200")],
        "events": common.fetch(cx, "SELECT entity, at, who, kind, note FROM events ORDER BY id DESC LIMIT 12"),
        "config": {"theme": common.theme(cfg), "layout": common.layout(cfg), "completion_method": cfg.get("completion_method", "average")},
        "specs": specs, "advice": report["advice"], "expand_draft": draft, "expand_drafts": [draft] if draft else [],
        "grill_summary": [{"q": q["question"], "a": q["answer"]} for q in common.fetch(
            cx, "SELECT question, answer FROM sdd_questions WHERE status='answered' ORDER BY session_id, seq")],
        "finished_sessions": done_sessions,
        "dag": dag, "sdd": _sdd(cx, dag), "arch": _arch(cx), "dream": dream, "report": report,
        "handoff": _handoff(cx, base["tasks"], report, dag, dream),
        "factory": factorycore.build(cx, cfg, dag, base["tasks"]),
    })
    return base
