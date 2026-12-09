"""Coding Factory 流程的唯讀整理：畫面資料（viewdata）、factory.py status／context 共用。不寫資料庫。"""
import json
import sqlite3

import common
import ops_factory as F

DOC_LIMIT = 30_000


def _skill_catalog(cfg):
    return (cfg.get("factory") or {}).get("skill_catalog") or []


def meta(cfg):
    fc = cfg.get("factory") or {}
    defaults = fc.get("step_skills") or {}
    return {"header_prefix": fc.get("header_prefix", "Coding Factory"), "phase": fc.get("phase", "spec"),
            "max_criteria": int(fc.get("max_criteria", 20)), "skill_catalog": _skill_catalog(cfg),
            "steps": [{"n": n, "key": k, "title": t, "default_skills": defaults.get(str(n), []), "how": F.HOW[n],
                       "edit": n in F.EDITABLE} for n, (k, t) in F.STEPS.items()]}


def _current(steps):
    for s in steps:
        if s["status"] == "doing":
            return s["n"]
    for s in steps:
        if s["status"] != "done":
            return s["n"]
    return 8


def _doc(path):
    if not path:
        return ""
    p = common.abspath(path)
    if not p.exists():
        return ""
    t = p.read_text(encoding="utf-8")
    return t if len(t) <= DOC_LIMIT else t[:DOC_LIMIT] + "\n…（太長，已截斷；全文看檔案）"


def build(cx, cfg, dag=None, tasks=None):
    """畫面用資料。資料庫還沒有 cf_* 表（舊庫）時回傳空的，畫面仍能開。"""
    out = {"meta": meta(cfg), "requirements": []}
    try:
        reqs = common.fetch(cx, "SELECT * FROM cf_requirements ORDER BY CAST(substr(id,3) AS INTEGER)")
    except sqlite3.OperationalError:
        return out
    fmap = {f["id"]: f for f in (dag or {}).get("features", [])}
    tmap = {t["id"]: t for t in tasks or []}
    for r in reqs:
        rid = r["id"]
        steps = common.fetch(cx, "SELECT * FROM cf_steps WHERE req_id=? ORDER BY step", (rid,))
        for s in steps:
            s["n"] = s.pop("step")
            s["skills"] = common.jload(s["skills"], [])
            s["key"], s["title"] = F.STEPS[s["n"]]
        qa = common.fetch(cx, "SELECT * FROM cf_qa WHERE req_id=? ORDER BY seq", (rid,))
        for q in qa:
            q["options"] = common.jload(q["options"], [])
        crit = common.fetch(cx, "SELECT * FROM cf_criteria WHERE req_id=? ORDER BY CAST(substr(id,4) AS INTEGER)", (rid,))
        revs = common.fetch(cx, "SELECT * FROM cf_reviews WHERE req_id=? ORDER BY round, id", (rid,))
        links = {}
        for k, ref, m in cx.execute("SELECT kind, ref, meta FROM cf_links WHERE req_id=? ORDER BY rowid", (rid,)):
            links.setdefault(k, []).append({"ref": ref, "meta": common.jload(m, {})})
        feats = []
        for l in links.get("feature", []):
            f = fmap.get(l["ref"])
            if f:
                feats.append({"id": f["id"], "title": f["title"], "summary": f.get("summary"), "status": f["status"], "up": f["up"], "down": f["down"],
                              "key": l["meta"].get("key"), "ac": l["meta"].get("ac", []), "tasks": f["tasks"]})
        diagrams = []
        for l in links.get("diagram", []):
            d = cx.execute("SELECT id, title, skill, version FROM arch_diagrams WHERE id=?", (l["ref"],)).fetchone()
            if d:
                diagrams.append({**dict(d), "nodes": cx.execute("SELECT COUNT(*) FROM arch_nodes WHERE diagram_id=?", (l["ref"],)).fetchone()[0],
                                 "edges": cx.execute("SELECT COUNT(*) FROM arch_edges WHERE diagram_id=?", (l["ref"],)).fetchone()[0]})
        jobs = []
        for l in links.get("task", []):
            t = tmap.get(l["ref"])
            if t:
                jobs.append({"id": t["id"], "title": t["title"], "stage": t["stage"], "status": t["status"], "owner": t["owner"], "skill": t["skill"],
                             "start_date": t["start_date"], "end_date": t["end_date"], "deps": t["deps"], "key": l["meta"].get("key"),
                             "ac": l["meta"].get("ac", []), "workdays": l["meta"].get("workdays")})
        out["requirements"].append({
            **r, "steps": steps, "current": _current(steps), "done_n": sum(1 for s in steps if s["status"] == "done"),
            "docs": {str(s["n"]): _doc(s["path"]) for s in steps if s["path"]},
            "qa": qa, "criteria": crit, "reviews": revs, "features": feats, "diagrams": diagrams, "jobs": jobs,
            "spec": next(iter(links.get("spec", [])), None), "round": max([x["round"] for x in revs], default=0)})
    return out


# ---------- context：給 Claude 做每一步的素材（Markdown）----------
def _section(title, body):
    return f"## {title}\n\n{body.strip() or '（沒有內容）'}\n"


def context_md(cx, rid, step):
    r = cx.execute("SELECT * FROM cf_requirements WHERE id=?", (rid,)).fetchone()
    if r is None:
        raise ValueError(f"找不到需求 {rid}")
    step = int(step)
    if step not in F.STEPS:
        raise ValueError("step 必須是 1–8")
    srow = {s["step"]: dict(s) for s in cx.execute("SELECT * FROM cf_steps WHERE req_id=?", (rid,))}
    skills = common.jload(srow[step]["skills"], [])

    def doc(n):
        return F.doc_text(rid, n, cx)

    qa = cx.execute("SELECT * FROM cf_qa WHERE req_id=? ORDER BY seq", (rid,)).fetchall()
    crit = cx.execute("SELECT * FROM cf_criteria WHERE req_id=? AND status<>'dropped' ORDER BY CAST(substr(id,4) AS INTEGER)", (rid,)).fetchall()
    qa_txt = "\n".join(f"- Q{q['seq']} {q['question']}\n  答：{q['answer'] if q['status'] == 'answered' else '（' + ('略過' if q['status'] == 'skipped' else '尚未回答') + '）'}" for q in qa)
    ac_txt = "\n".join(f"- {c['id']}［{F.KIND_ZH[c['kind']]}／{'已確認' if c['status'] == 'confirmed' else '待確認'}］{c['text']}" for c in crit)
    out = [f"# {rid} {r['title']} — Step {step} {F.STEPS[step][1]}", "",
           f"選用技能：{'、'.join(skills) or '（未選）'}", f"做法：{F.HOW[step]}", ""]
    if step >= 2:
        out.append(_section("需求（Step 1）", doc(1)))
    if step in (3, 4):
        out.append(_section("Grill-me 問答（Step 2）", qa_txt))
    if step == 4:
        out.append(_section("驗收標準（Step 3，feature list）", ac_txt))
        out.append("整合要求：每條驗收標準都要在 spec 中找得到對應；grill 已決定的事不要再改；未決定的列在「待釐清」。\n")
    if step == 5:
        out.append(_section(f"目前的 Spec（v{srow[4]['version']}）", doc(4)))
        out.append(_section("驗收標準", ac_txt))
        out.append(_section("先前的 review（Step 5）", doc(5)))
    if step == 6:
        out.append(_section(f"最後一版 Spec（v{srow[4]['version']}）", doc(4)))
        out.append(_section("Review 紀錄", doc(5)))
    if step == 7:
        out.append(_section("Final Spec（Step 6）", doc(6)))
        out.append(_section("驗收標準", ac_txt))
        feats = [(l[0], json.loads(l[1] or "{}")) for l in cx.execute("SELECT ref, meta FROM cf_links WHERE req_id=? AND kind='feature'", (rid,))]
        out.append(_section("目前的 Feature Map", "\n".join(f"- {fid}［{m.get('key')}］AC：{', '.join(m.get('ac', []))}" for fid, m in feats)))
    if step == 8:
        feats = cx.execute("SELECT f.id, f.title, f.summary, l.meta FROM cf_links l JOIN features f ON f.id=l.ref WHERE l.req_id=? AND l.kind='feature' ORDER BY l.rowid", (rid,)).fetchall()
        out.append(_section("Feature Map（Step 7）", "\n".join(f"- {f['id']}［{json.loads(f['meta']).get('key')}］{f['title']}：{f['summary'] or ''}（AC：{', '.join(json.loads(f['meta']).get('ac', []))}）" for f in feats)))
        for l in cx.execute("SELECT ref FROM cf_links WHERE req_id=? AND kind='diagram'", (rid,)):
            nodes = cx.execute("SELECT id, name, descr, kind FROM arch_nodes WHERE diagram_id=? ORDER BY CAST(id AS INTEGER)", (l[0],)).fetchall()
            edges = cx.execute("SELECT src, dst, label FROM arch_edges WHERE diagram_id=?", (l[0],)).fetchall()
            out.append(_section(f"Architecture {l[0]}", "\n".join(f"- {n['id']} {n['name']}（{n['kind']}）{n['descr'] or ''}" for n in nodes) + "\n" +
                                "\n".join(f"- {e['src']} → {e['dst']} {e['label'] or ''}" for e in edges)))
        out.append(_section("驗收標準", ac_txt))
        out.append("展開要求：每張 card 要有 title、stage、skill、workdays、after（前置）、features、ac；每條 AC 至少落在一張 card；"
                   "測試與驗證類的 card 放在開發之後。\n")
    return "\n".join(out)


def status(cx, cfg, rid=None):
    data = build(cx, cfg)
    rows = data["requirements"]

    def n_links(rid, kind):
        return cx.execute("SELECT COUNT(*) FROM cf_links WHERE req_id=? AND kind=?", (rid, kind)).fetchone()[0]
    if rid:
        rows = [r for r in rows if r["id"] == rid]
    res = []
    for r in rows:
        cur = next(s for s in r["steps"] if s["n"] == r["current"])
        res.append({"id": r["id"], "title": r["title"], "status": r["status"], "progress": f"{r['done_n']}/8", "current_step": r["current"],
                    "current_title": cur["title"], "current_status": cur["status"],
                    "steps": [{"n": s["n"], "title": s["title"], "status": s["status"], "skills": s["skills"], "version": s["version"]} for s in r["steps"]],
                    "qa": f"{sum(1 for q in r['qa'] if q['status'] == 'answered')}/{len(r['qa'])}",
                    "criteria": f"{sum(1 for c in r['criteria'] if c['status'] == 'confirmed')}/{sum(1 for c in r['criteria'] if c['status'] != 'dropped')}",
                    "reviews_open": sum(1 for x in r["reviews"] if x["status"] in ("open", "adopted")),
                    "features": n_links(r["id"], "feature"), "diagrams": n_links(r["id"], "diagram"), "jobs": n_links(r["id"], "task")})
    return res
