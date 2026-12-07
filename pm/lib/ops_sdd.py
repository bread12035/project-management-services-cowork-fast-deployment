"""SDD Session（grill-me 整合）的 op，以及 plan.md 的渲染。"""
import json
from datetime import datetime

import common
import dagcore
import ops_dag
from ops import OpError, chg, need, op

STAGES = ("requirement", "spec", "design", "tasks", "impl", "verify")
DEFAULT_STAGE_SKILLS = {
    "requirement": ["grill-me", "ryan-coding-skills"],
    "spec": ["ryan-coding-skills", "elephant-goldfish-doc-reviewer"],
    "design": ["plan-system-design"],
    "tasks": ["ryan-coding-skills"],
    "impl": ["ryan-coding-skills"],
    "verify": ["code-sanity-security-check"],
}
SKILL_PHASE = {"grill-me": "需求階段", "ryan-coding-skills": "需求到開發", "plan-system-design": "設計階段",
               "elephant-goldfish-doc-reviewer": "規格完成後", "code-sanity-security-check": "驗證階段"}


def stage_skills(ctx):
    return (ctx.get("cfg") or {}).get("stage_skills") or DEFAULT_STAGE_SKILLS


def _session(cx, sid):
    row = cx.execute("SELECT * FROM sdd_sessions WHERE id=?", (sid,)).fetchone()
    if row is None:
        raise OpError(f"找不到 SDD session {sid}")
    return row


def _active(cx, sid):
    row = _session(cx, sid)
    if row["status"] not in ("active", "paused"):
        raise OpError(f"session {sid} 已 {row['status']}")
    return row


@op("sdd.start")
def sdd_start(cx, o, ctx):
    need(o, "feature")
    f = cx.execute("SELECT id FROM features WHERE id=?", (o["feature"],)).fetchone()
    if f is None:
        raise OpError(f"找不到 feature {o['feature']}")
    day = ctx["today"]
    n = cx.execute("SELECT COUNT(*) FROM sdd_sessions WHERE id LIKE ?", (f"sdd-{day}-%",)).fetchone()[0]
    sid = f"sdd-{day}-{chr(ord('a') + n)}"
    cx.execute("INSERT INTO sdd_sessions(id, feature_id, task_id, workdir, runner, q_total) VALUES (?,?,?,?,?,?)",
               (sid, o["feature"], o.get("task"), o.get("workdir"), o.get("runner", "cowork"), o.get("q_total")))
    inject = set(o.get("skills") or stage_skills(ctx)["requirement"])
    for sk in sorted(set(SKILL_PHASE) | inject):
        cx.execute("INSERT INTO sdd_skills(session_id, skill, injected, phase) VALUES (?,?,?,?)",
                   (sid, sk, 1 if sk in inject else 0, SKILL_PHASE.get(sk)))
    ctx["outputs"].append({"op": "sdd.start", "session": sid})
    ctx["agent_todo"].append({"op": "sdd.start", "session": sid,
                              "how": "載入 grill-me；一次只問一題；問之前先 sdd.ask，回答後 sdd.answer，再 sdd.item"})
    return [chg(sid, "sdd.start", f"開始 {sid}（{o['feature']}）")]


@op("sdd.ask")
def sdd_ask(cx, o, ctx):
    need(o, "session", "question")
    _active(cx, o["session"])
    seq = cx.execute("SELECT COALESCE(MAX(seq),0)+1 FROM sdd_questions WHERE session_id=?", (o["session"],)).fetchone()[0]
    cx.execute("INSERT INTO sdd_questions(session_id, seq, skill, question, options) VALUES (?,?,?,?,?)",
               (o["session"], seq, o.get("skill", "grill-me"), o["question"],
                json.dumps(o["options"], ensure_ascii=False) if o.get("options") else None))
    ctx["outputs"].append({"op": "sdd.ask", "session": o["session"], "seq": seq})
    return [chg(o["session"], "sdd.ask", f"Q{seq}：{o['question']}")]


def _q(cx, o):
    need(o, "session", "seq")
    _active(cx, o["session"])
    row = cx.execute("SELECT * FROM sdd_questions WHERE session_id=? AND seq=?", (o["session"], o["seq"])).fetchone()
    if row is None:
        raise OpError(f"找不到 {o['session']} 的 Q{o['seq']}")
    return row


@op("sdd.answer")
def sdd_answer(cx, o, ctx):
    need(o, "answer")
    row = _q(cx, o)
    if row["status"] == "answered" and row["answer"] == o["answer"]:
        return []
    cx.execute("UPDATE sdd_questions SET answer=?, status='answered', answered_at=datetime('now','localtime') "
               "WHERE session_id=? AND seq=?", (o["answer"], o["session"], o["seq"]))
    _plan_dirty(ctx)
    every = int(ctx["cfg"].get("sdd_refresh_every", 3))
    n = cx.execute("SELECT COUNT(*) FROM sdd_questions WHERE session_id=? AND status='answered'", (o["session"],)).fetchone()[0]
    if every and n % every == 0:
        ctx["agent_todo"].append({"op": "view.refresh", "how": f"已回答 {n} 題，重建畫面"})
    return [chg(o["session"], "sdd.answer", f"Q{o['seq']} 回答：{o['answer']}", "answer", row["answer"], o["answer"])]


@op("sdd.skip")
def sdd_skip(cx, o, ctx):
    row = _q(cx, o)
    if row["status"] == "skipped":
        return []
    cx.execute("UPDATE sdd_questions SET status='skipped' WHERE session_id=? AND seq=?", (o["session"], o["seq"]))
    return [chg(o["session"], "sdd.skip", f"跳過 Q{o['seq']}")]


@op("sdd.skill")
def sdd_skill(cx, o, ctx):
    need(o, "session", "skill")
    _session(cx, o["session"])
    inj = 1 if o.get("injected", True) else 0
    row = cx.execute("SELECT * FROM sdd_skills WHERE session_id=? AND skill=?", (o["session"], o["skill"])).fetchone()
    if row is None:
        cx.execute("INSERT INTO sdd_skills(session_id, skill, injected, phase) VALUES (?,?,?,?)",
                   (o["session"], o["skill"], inj, SKILL_PHASE.get(o["skill"])))
    elif row["injected"] == inj:
        return []
    else:
        cx.execute("UPDATE sdd_skills SET injected=? WHERE session_id=? AND skill=?", (inj, o["session"], o["skill"]))
    return [chg(o["session"], "sdd.skill", f"{o['skill']} {'已注入' if inj else '已移除'}")]


@op("sdd.stage")
def sdd_stage(cx, o, ctx):
    need(o, "session", "stage")
    if o["stage"] not in STAGES:
        raise OpError(f"階段必須是 {'／'.join(STAGES)}")
    row = _active(cx, o["session"])
    want = set(stage_skills(ctx)[o["stage"]])
    out = []
    if row["stage"] != o["stage"]:
        cx.execute("UPDATE sdd_sessions SET stage=? WHERE id=?", (o["stage"], o["session"]))
        out.append(chg(o["session"], "sdd.stage", f"{row['stage']} → {o['stage']}", "stage", row["stage"], o["stage"]))
    for sk in sorted(set(SKILL_PHASE) | want):
        r = cx.execute("SELECT injected FROM sdd_skills WHERE session_id=? AND skill=?", (o["session"], sk)).fetchone()
        inj = 1 if sk in want else 0
        if r is None:
            cx.execute("INSERT INTO sdd_skills(session_id, skill, injected, phase) VALUES (?,?,?,?)",
                       (o["session"], sk, inj, SKILL_PHASE.get(sk)))
            out.append(chg(o["session"], "sdd.stage", f"{sk} {'注入' if inj else '未注入'}"))
        elif r[0] != inj:
            cx.execute("UPDATE sdd_skills SET injected=? WHERE session_id=? AND skill=?", (inj, o["session"], sk))
            out.append(chg(o["session"], "sdd.stage", f"{sk} {'注入' if inj else '移除'}"))
    ctx["agent_todo"].append({"op": "sdd.stage", "session": o["session"], "stage": o["stage"],
                              "load_skills": sorted(want)})
    return out


@op("sdd.item")
def sdd_item(cx, o, ctx):
    need(o, "session", "kind", "text")
    s = _active(cx, o["session"])
    fid = o.get("feature") or s["feature_id"]
    dup = cx.execute("SELECT id FROM sdd_items WHERE session_id=? AND kind=? AND text=? AND status='active'",
                     (o["session"], o["kind"], o["text"])).fetchone()
    if dup:
        return []
    cur = cx.execute("INSERT INTO sdd_items(session_id, feature_id, kind, text, from_seq) VALUES (?,?,?,?,?)",
                     (o["session"], fid, o["kind"], o["text"], o.get("from_seq")))
    if o["kind"] == "decision" and o.get("from_seq"):          # 這題的「未決」若與決定同題，標為已解決
        cx.execute("UPDATE sdd_items SET status='resolved' WHERE session_id=? AND kind='open' AND from_seq=? "
                   "AND status='active'", (o["session"], o["from_seq"]))
    _plan_dirty(ctx)
    return [chg(o["session"], "sdd.item", f"{ {'goal': '目標', 'decision': '已決定', 'open': '未決'}[o['kind']] }：{o['text']}")]


@op("sdd.propose")
def sdd_propose(cx, o, ctx):
    need(o, "session", "temp_id", "title", "parents")
    _active(cx, o["session"])
    cx.execute("INSERT INTO sdd_proposals(session_id, temp_id, title, summary, parent_ids) VALUES (?,?,?,?,?)",
               (o["session"], o["temp_id"], o["title"], o.get("summary"), json.dumps(o["parents"])))
    return [chg(o["session"], "sdd.propose", f"提案 {o['temp_id']} {o['title']}")]


@op("sdd.proposal")
def sdd_proposal(cx, o, ctx):
    need(o, "session", "temp_id", "decision")
    if o["decision"] not in ("accept", "reject"):
        raise OpError("decision 必須是 accept 或 reject")
    st = "accepted" if o["decision"] == "accept" else "rejected"
    row = cx.execute("SELECT * FROM sdd_proposals WHERE session_id=? AND temp_id=?", (o["session"], o["temp_id"])).fetchone()
    if row is None:
        raise OpError(f"找不到提案 {o['temp_id']}")
    if row["status"] == st:
        return []
    cx.execute("UPDATE sdd_proposals SET status=? WHERE id=?", (st, row["id"]))
    return [chg(o["session"], "sdd.proposal", f"{o['temp_id']} {st}", "status", row["status"], st)]


def preview(cx, session_id):
    """預覽：目前工作樹 vs 套用所有已接受提案之後。只在記憶體算，不寫入。"""
    cur = ops_dag.snapshot(cx)
    feats = list(cur["features"])
    edges = [list(e) for e in cur["edges"]]
    for p in cx.execute("SELECT * FROM sdd_proposals WHERE session_id=? AND status='accepted'", (session_id,)):
        feats.append({"id": p["temp_id"], "title": p["title"], "status": "draft", "spec_id": None})
        for par in json.loads(p["parent_ids"]):
            edges.append([par, p["temp_id"]])
    new = {"features": feats, "edges": edges}
    return {"diff": dagcore.diff(cur, new), "cycle": dagcore.find_cycle([tuple(e) for e in edges])}


@op("sdd.finish")
def sdd_finish(cx, o, ctx):
    need(o, "session")
    s = _active(cx, o["session"])
    props = cx.execute("SELECT * FROM sdd_proposals WHERE session_id=? AND status='accepted' ORDER BY id", (o["session"],)).fetchall()
    out = []
    for p in props:                                     # 環或重複 id 會丟 OpError → 整批回滾、session 維持 active
        parents = json.loads(p["parent_ids"])
        if cx.execute("SELECT 1 FROM features WHERE id=?", (p["temp_id"],)).fetchone():
            raise OpError(f"feature {p['temp_id']} 已存在")
        out.append(ops_dag.add_feature(cx, ctx, p["temp_id"], p["title"], p["summary"], "draft", None, parents, (),
                                       created_by=o["session"]))
    if props:
        cid = ops_dag.make_commit(cx, ctx, f"SDD {o['session']}：新增 {len(props)} 個子需求", session_id=o["session"])
        if cid:
            out.append(chg(cid, "dag.commit", f"SDD 結束，自動 commit {cid}"))
    ctx["dag_committed"] = True
    cx.execute("UPDATE sdd_sessions SET status='finished', ended_at=datetime('now','localtime') WHERE id=?", (o["session"],))
    out.append(chg(o["session"], "sdd.finish", f"結束 {o['session']}，寫入 {len(props)} 個子需求"))
    _plan_dirty(ctx)
    ctx["agent_todo"].append({"op": "sdd.finish", "session": o["session"], "feature": s["feature_id"],
                              "how": "依已決定內容產生 specs/openspec/<spec-id>/spec.md 草稿 → spec.py sync → 詢問是否展開成任務"})
    return out


# ---------- plan.md 渲染（衍生檔；內容固定、可重跑）----------
def render_plan(features):
    """features: [{id,title,goal,decided:[(text,seq)],open:[(text,seq)]}] → plan.md 全文"""
    out = ["# plan.md（由 SDD session 自動整理）", ""]
    for f in sorted(features, key=lambda f: common.natural(f["id"])):
        out += [f"## {f['id']} {f['title']}", "", f"**目標**：{f.get('goal') or '（尚未定義）'}", ""]
        out += [f"### 已決定 ({len(f['decided'])})"] + [f"- {t}（Q{q}）" if q else f"- {t}" for t, q in f["decided"]] + [""]
        out += [f"### 還沒問清楚 ({len(f['open'])})"] + [f"- {t}（Q{q}）" if q else f"- {t}" for t, q in f["open"]] + [""]
    return "\n".join(out).rstrip("\n") + "\n"


def plan_features(cx):
    rows = cx.execute("SELECT i.*, f.title AS ftitle FROM sdd_items i JOIN features f ON f.id=i.feature_id "
                      "WHERE i.status='active' ORDER BY i.id").fetchall()
    by = {}
    for r in rows:
        f = by.setdefault(r["feature_id"], {"id": r["feature_id"], "title": r["ftitle"], "goal": None, "decided": [], "open": []})
        if r["kind"] == "goal":
            f["goal"] = r["text"]
        elif r["kind"] == "decision":
            f["decided"].append((r["text"], r["from_seq"]))
        else:
            f["open"].append((r["text"], r["from_seq"]))
    return list(by.values())


def write_plan(cx_factory=None):
    """重新產生 specs/plan.md；偵測到手動修改（hash ≠ 上次產生的）時改寫 plan.md.new。回傳實際寫入的路徑。"""
    cx = common.connect()
    try:
        text = render_plan(plan_features(cx))
        row = cx.execute("SELECT value FROM meta WHERE key='plan_hash'").fetchone()
    finally:
        cx.close()
    path = common.root() / "specs" / "plan.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    last = row[0] if row else None
    if path.exists() and last and common.file_hash(path) != last:
        new = path.with_name("plan.md.new")
        new.write_text(text, encoding="utf-8")
        return new
    path.write_text(text, encoding="utf-8")
    cx = common.connect()
    try:                                              # 登記這次產生的 hash（衍生檔記錄，不算資料變更）
        cx.execute("INSERT INTO meta(key,value) VALUES('plan_hash',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                   (common.text_hash(text),))
    finally:
        cx.close()
    return path


def _plan_dirty(ctx):
    if not ctx.get("_plan_hook"):
        ctx["_plan_hook"] = True
        ctx["after_commit"].append(write_plan)
