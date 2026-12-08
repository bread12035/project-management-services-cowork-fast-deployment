"""報告指標（腳本算事實；建議由 agent 另外產生）。唯讀。"""
import json
from datetime import date, timedelta

import common

STAGES = ["需求", "設計", "開發", "Refactor", "測試", "驗證"]


def _rnd(x):
    return int(x + 0.5)


def workdays(t, hol):
    if t["start_date"] and t["end_date"]:
        return common.count_workdays(date.fromisoformat(t["start_date"]), date.fromisoformat(t["end_date"]), hol)
    return 0


def compute(cx, cfg=None, today=None):
    cfg = cfg if cfg is not None else common.config()
    today = today or common.today()
    t0 = date.fromisoformat(today)
    hol = set(cfg.get("holidays", []))
    method = cfg.get("completion_method", "average")
    tasks = common.fetch(cx, "SELECT * FROM tasks ORDER BY id")
    deps = {}
    for r in cx.execute("SELECT task_id, depends_on FROM task_deps"):
        deps.setdefault(r[0], []).append(r[1])
    by = {t["id"]: t for t in tasks}
    succ = {}
    for t, ds in deps.items():
        for d in ds:
            succ.setdefault(d, []).append(t)
    for t in tasks:
        t["wd"] = workdays(t, hol)

    def comp_m(ts, m):
        if not ts:
            return 0
        if m == "weighted" and sum(t["wd"] for t in ts):
            return sum(t["pct"] * t["wd"] for t in ts) / sum(t["wd"] for t in ts)
        return sum(t["pct"] for t in ts) / len(ts)

    def comp(ts):
        return comp_m(ts, method)

    undone = [t for t in tasks if t["status"] != "done"]
    expected = max((t["end_date"] for t in undone if t["end_date"]), default=None)
    # ---- 風險（任務層級，計入 KPI）----
    risks = []
    for t in undone:
        if t["end_date"] and date.fromisoformat(t["end_date"]) < t0:
            risks.append({"rule": "overdue", "tasks": [t["id"]], "title": f"{t['id']} 已逾期 {(t0 - date.fromisoformat(t['end_date'])).days} 天",
                          "detail": f"預計 {t['end_date']} 結束，目前 {t['pct']}%。"})
        for d in deps.get(t["id"], []):
            p = by[d]
            if p["status"] != "done" and p["end_date"] and t["start_date"] and p["end_date"] >= t["start_date"]:
                risks.append({"rule": "prereq_delay", "tasks": [t["id"], d], "title": f"{t['id']} 的前置 {d} 來不及",
                              "detail": f"{d} 預計 {p['end_date']} 才結束，晚於 {t['id']} 的開始日 {t['start_date']}。"})
        if t["end_date"] and 0 <= (date.fromisoformat(t["end_date"]) - t0).days <= 3 and t["pct"] < 50:
            risks.append({"rule": "due_soon", "tasks": [t["id"]], "title": f"{t['id']} 3 天內到期但進度不到一半",
                          "detail": f"{t['end_date']} 到期，目前 {t['pct']}%。"})
        if t["approval"] == "pending":
            wait = (t0 - date.fromisoformat(t["approval_at"])).days if t["approval_at"] else 0
            nxt = succ.get(t["id"], [])
            blk = "、".join(f"{s}（{by[s]['stage']}）" for s in nxt)
            risks.append({"rule": "approval_pending", "tasks": [t["id"]] + nxt, "title": f"{t['id']} 等核准已 {wait} 天",
                          "detail": (f"沒有核准，{blk} 無法開始。" if nxt else "等你核准後才會移到完成。")})
        if not t["owner"]:
            risks.append({"rule": "no_owner", "tasks": [t["id"]], "title": f"{t['id']} 沒有負責人", "detail": "請指定負責人。"})
    doing_by_spec = {}
    for t in tasks:
        if t["status"] == "doing" and t["spec_id"]:
            doing_by_spec.setdefault(t["spec_id"], []).append(t["id"])
    for spec, ids in doing_by_spec.items():
        if len(ids) > 1:
            risks.append({"rule": "same_spec", "tasks": ids, "title": "、".join(ids) + " 同時改資料",
                          "detail": f"{len(ids)} 個進行中的任務都依 {spec} 規格修改，可能互相衝突。"})
    # ---- 提醒（跨模組訊號，不計入風險數）----
    reminders = []
    feats = {r["id"]: r for r in common.fetch(cx, "SELECT * FROM features")}
    ups = {}
    for s, d in cx.execute("SELECT src, dst FROM feature_edges"):
        ups.setdefault(d, []).append(s)
    ftasks = {}
    for f, t in cx.execute("SELECT feature_id, task_id FROM feature_tasks"):
        ftasks.setdefault(f, []).append(t)
    for fid, f in feats.items():
        undone_up = [u for u in ups.get(fid, []) if feats[u]["status"] != "done"]
        if f["status"] in ("todo", "draft") and ftasks.get(fid) and undone_up:
            reminders.append({"kind": "blocked", "text": f"{fid} {f['title']} 被未完成的上游擋住：" +
                              "、".join(f"{u}（{feats[u]['status']}）" for u in undone_up)})
        if f["status"] == "doing":
            n = cx.execute("SELECT COUNT(*) FROM sdd_items WHERE feature_id=? AND kind='open' AND status='active'", (fid,)).fetchone()[0]
            if n:
                reminders.append({"kind": "open_questions", "text": f"{fid} 進行中，但還有 {n} 個未決問題"})
    vmap = {"adjust": "需要調整", "gap": "缺口", "ok_optimize": None, "ok": None}
    for a in cx.execute("SELECT * FROM arch_assessments").fetchall():
        if vmap.get(a["verdict"]):
            reminders.append({"kind": "arch", "text": f"{a['feature_id']} 架構評估：{vmap[a['verdict']]}（{a['rationale']}）"})
        if a["stale"]:
            reminders.append({"kind": "arch_stale", "text": f"{a['feature_id']} 的架構評估已過期（infra 有變動），需重新評估"})
    for r in cx.execute("SELECT * FROM wiki_reviews WHERE status='pending'").fetchall():
        if r["created_at"] and (t0 - date.fromisoformat(r["created_at"][:10])).days > 7:
            reminders.append({"kind": "review_old", "text": f"review #{r['id']} {r['page_path']} 已等超過 7 天"})
    # ---- 下一步 ----
    nxt = []
    for t in undone:
        if t["approval"] == "pending":
            s = succ.get(t["id"], [])
            nxt.append(f"核准 {t['id']} 的{t['title'].split('：')[0]}" + (f"（解除 {'、'.join(s)} 的阻塞）" if s else ""))
    for t in undone:
        if t["status"] in ("backlog", "todo") and deps.get(t["id"]):
            waiting = [d for d in deps[t["id"]] if by[d]["status"] != "done"]
            if waiting and t["start_date"] and date.fromisoformat(t["start_date"]) - t0 <= timedelta(days=14):
                nxt.append(f"{'、'.join(waiting)} 完成後，讓 {t['owner'] or '負責人'} 開始 {t['id']} {t['title']}")
    for s in cx.execute("SELECT * FROM specs WHERE kind='openspec' AND status='draft' ORDER BY id").fetchall():
        starts = [by[t]["start_date"] for t in by if by[t]["spec_id"] == s["id"] and by[t]["start_date"] and by[t]["status"] != "done"]
        if starts:
            nxt.append(f"{min(starts)[5:].replace('-', '/')} 前審完 {s['id']} 規格")
    advice = common.fetch(cx, "SELECT * FROM design_advice ORDER BY id")
    return {
        "as_of": today,
        "kpi": {"completion": _rnd(comp(tasks)), "method": method,
                "completion_average": _rnd(comp_m(tasks, "average")), "completion_weighted": _rnd(comp_m(tasks, "weighted")), "total": len(tasks),
                "done": sum(1 for t in tasks if t["status"] == "done"), "review": sum(1 for t in tasks if t["status"] == "review"),
                "expected_finish": expected, "on_track": not any(r["rule"] in ("overdue", "prereq_delay") for r in risks),
                "risks": len(risks)},
        "stages": [{"stage": s, "pct": _rnd(comp([t for t in tasks if t["stage"] == s])), "n": sum(1 for t in tasks if t["stage"] == s),
                    "pct_average": _rnd(comp_m([t for t in tasks if t["stage"] == s], "average")),
                    "pct_weighted": _rnd(comp_m([t for t in tasks if t["stage"] == s], "weighted"))} for s in STAGES],
        "risks": risks, "reminders": reminders, "advice": advice, "next": nxt,
    }


def to_markdown(r):
    k = r["kpi"]
    L = [f"# 專案報告（截至 {r['as_of']}）", "", "## 事實（腳本產生）", "",
         f"- 整體完成率：**{k['completion']}%**（算法：{'簡單平均' if k['method'] == 'average' else '依工作天加權'}）",
         f"- 已完成任務：{k['done']} / {k['total']}（{k['review']} 個在 Review）",
         f"- 預計完工：{k['expected_finish'] or '—'}（{'目前照計畫' if k['on_track'] else '有延誤風險'}）",
         f"- 風險：{k['risks']} 項", "", "### 各階段進度", ""]
    L += [f"- {s['stage']}：{s['pct']}%（{s['n']} 個任務）" for s in r["stages"]]
    L += ["", "### 風險與卡點", ""] + ([f"- **{x['title']}**：{x['detail']}" for x in r["risks"]] or ["- 無"])
    L += ["", "### 其他提醒（不計入風險數）", ""] + ([f"- {x['text']}" for x in r["reminders"]] or ["- 無"])
    L += ["", "### 下一步", ""] + ([f"- {x}" for x in r["next"]] or ["- 無"])
    L += ["", "## 建議（agent 產生，草稿須經你採納）", ""]
    L += [f"- #{a['id']} {'（已採納）' if a['approved'] else '（草稿）'}[{a['source_skill']}] {a['body']}" for a in r["advice"]] or ["- 無"]
    return "\n".join(L) + "\n"
