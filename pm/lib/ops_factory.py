"""Coding Factory 流程的 op（schema v3 的 cf_* 表）。

一個需求（R-n）走 8 個步驟：
  1 需求輸入 → 2 Grill-me → 3 Acceptance Criteria → 4 Spec → 5 Review
  → 6 Final Spec（Approve → Feature Map）→ 7 Architecture＋Feature Map（Approve → 展開）→ 8 Job Card＋Timeline
每個步驟都能用兩種方式改：畫面（指令籃 → 貼到聊天）或直接在聊天裡說（factory.py）。兩條路都走這裡的 op，所以一定寫進 .db。
文字產出放檔案（specs/factory/<R-id>/），資料庫只記路徑、hash、版本、狀態。
"""
import json
from datetime import timedelta

import common
import ops_arch
import ops_dag
import ops_task
from ops import OpError, add_workdays, check_expect, chg, is_workday, need, op

STEPS = {
    1: ("requirement", "需求輸入"),
    2: ("grill", "Grill-me"),
    3: ("criteria", "Acceptance Criteria"),
    4: ("spec", "Spec"),
    5: ("review", "Review"),
    6: ("final", "Final Spec"),
    7: ("design", "Architecture ＋ Feature Map"),
    8: ("jobs", "Job Card ＋ Timeline"),
}
DOC_FILES = {1: "01-requirement.md", 2: "02-grill.md", 3: "03-acceptance.md", 4: "04-spec.md", 5: "05-review.md", 6: "06-final-spec.md"}
EDITABLE = (1, 4, 6)                         # 使用者／Claude 直接存整份文字的步驟；2、3、5 的文件由問答、驗收標準、建議自動產生
HOW = {
    1: "整理使用者給的需求文字，用 factory.step.save 存回；內容以使用者說的為準，不要自行發明。",
    2: "載入已選技能（grill-me）；一次只問一題：factory.qa.ask（附你的建議答案）→ 使用者回答 → factory.qa.answer；問到沒有模糊地帶再 factory.step.done。",
    3: "載入 /set-acceptance-criteria；依需求與 grill 結果列出功能面與系統面驗收標準，逐條 factory.ac.add（最多 20 條），再逐條與使用者確認（factory.ac.set status=confirmed）；全部確認後 factory.step.done。",
    4: "整合需求、grill 結果、驗收標準寫成 spec：先跑 factory.py context --req <R> --step 4 取得素材，再 factory.step.save --step 4；每一條 AC 都要在 spec 裡找得到對應。",
    5: "用已選技能（elephant-goldfish-doc-reviewer）審目前的 spec；每個建議 factory.review.add；使用者採納（factory.review.set status=adopted）後修改 spec（factory.step.save --step 4 --applies <建議 id>），再跑下一輪；沒有待處理建議後 factory.step.done。",
    6: "把定稿存成 Final Spec（factory.step.save --step 6 --from spec，或貼全文），請使用者按 Approve（factory.approve gate=spec）。",
    7: "讀 Final Spec 與驗收標準：用 factory.map.set 建 Feature Map、用 factory.arch.set 畫 Architecture（plan-system-design／diagram-design）；兩者都有之後請使用者按 Approve（factory.approve gate=design）。",
    8: "依 Feature Map 與 Architecture 用 factory.jobs.set 展開 Job Card 與 Timeline；完成後 factory.step.done。",
}
STAGE_ALIAS = {"requirement": "需求", "design": "設計", "dev": "開發", "develop": "開發", "implementation": "開發", "impl": "開發",
               "refactor": "Refactor", "test": "測試", "testing": "測試", "verify": "驗證", "verification": "驗證"}
KIND_ALIAS = {"functional": "functional", "function": "functional", "功能面": "functional", "功能": "functional",
              "system": "system", "系統面": "system", "系統": "system"}
STATUS_ZH = {"todo": "尚未完成", "doing": "進行中", "done": "已完成", "stale": "需重做"}


def fcfg(ctx):
    return (ctx.get("cfg") or {}).get("factory") or {}


# ---------- 讀取輔助 ----------
def _req(cx, rid):
    row = cx.execute("SELECT * FROM cf_requirements WHERE id=?", (rid,)).fetchone()
    if row is None:
        raise OpError(f"找不到需求 {rid}")
    return row


def _step(cx, rid, n):
    n = _n(n)
    row = cx.execute("SELECT * FROM cf_steps WHERE req_id=? AND step=?", (rid, n)).fetchone()
    if row is None:
        _req(cx, rid)
        raise OpError(f"找不到 {rid} 的 Step {n}")
    return row


def _n(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        raise OpError(f"step 必須是 1–8 的整數：{n!r}") from None
    if n not in STEPS:
        raise OpError(f"step 必須是 1–8：{n}")
    return n


def _label(n):
    return f"Step {n} {STEPS[n][1]}"


def _skills(row):
    return common.jload(row["skills"], [])


def _text(ctx, row):
    """步驟文件目前的內容（同一批次稍早排進佇列、還沒寫檔的優先）。"""
    if not row["path"]:
        return ""
    q = ctx.get("_cf_files") or {}
    if row["path"] in q:
        return q[row["path"]]
    p = common.abspath(row["path"])
    return p.read_text(encoding="utf-8") if p.exists() else ""


def doc_text(rid, n, cx=None):
    """給畫面與 CLI 用（唯讀）：步驟文件全文。"""
    own = cx is None
    cx = cx or common.connect()
    try:
        row = cx.execute("SELECT path FROM cf_steps WHERE req_id=? AND step=?", (rid, n)).fetchone()
    finally:
        if own:
            cx.close()
    if not row or not row[0]:
        return ""
    p = common.abspath(row[0])
    return p.read_text(encoding="utf-8") if p.exists() else ""


# ---------- 寫入輔助 ----------
def _flush(ctx):
    for rel, text in (ctx.get("_cf_files") or {}).items():
        p = common.abspath(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")


def _queue(ctx, rel, text):
    ctx.setdefault("_cf_files", {})[rel] = text
    if not ctx.get("_cf_hook"):
        ctx["_cf_hook"] = True
        ctx["after_commit"].append(lambda: _flush(ctx))


def _doc(cx, ctx, rid, n, text, fname=None):
    """寫（排隊寫）步驟文件並更新 cf_steps 的 path／hash／version。內容沒變就不升版。回傳 True 表示有變。"""
    rel = f"specs/factory/{rid}/{fname or DOC_FILES[n]}"
    h = common.text_hash(text)
    row = _step(cx, rid, n)
    _queue(ctx, rel, text)
    if row["hash"] == h and row["path"] == rel:
        return False
    cx.execute("UPDATE cf_steps SET path=?, hash=?, version=version+1, updated_at=datetime('now','localtime') "
               "WHERE req_id=? AND step=?", (rel, h, rid, n))
    return True


def _touch(cx, rid):
    cx.execute("UPDATE cf_requirements SET updated_at=datetime('now','localtime') WHERE id=?", (rid,))


def _invalidate(cx, rid, n):
    """第 n 步的內容改了：後面已完成的步驟標成「需重做」。"""
    out = []
    for (s,) in cx.execute("SELECT step FROM cf_steps WHERE req_id=? AND step>? AND status='done' ORDER BY step", (rid, n)).fetchall():
        cx.execute("UPDATE cf_steps SET status='stale', updated_at=datetime('now','localtime') WHERE req_id=? AND step=?", (rid, s))
        out.append(chg(f"{rid}:S{s}", "factory.step.stale", f"{_label(s)} 需重做（上游 {_label(n)} 有變）", "status", "done", "stale"))
    if out:
        cx.execute("UPDATE cf_requirements SET status='active' WHERE id=? AND status='done'", (rid,))
    return out


def _gate(cx, rid, n):
    """內容類的修改只能在「進行中」的步驟做。回傳狀態轉換的 chg（stale → doing）。"""
    row = _step(cx, rid, n)
    st = row["status"]
    if st == "doing":
        return []
    if n == 4 and _step(cx, rid, 5)["status"] == "doing":   # Review 反覆修改時，可以直接改 spec
        return []
    if st == "stale":
        raise OpError(f"{_label(n)} 需重做（上游有變）；照順序重做：先說「開始 Step {n}」（factory.step.start）")
    if st == "todo":
        raise OpError(f"{_label(n)} 尚未開始；先說「開始 Step {n}」（factory.step.start）")
    raise OpError(f"{_label(n)} 已完成；要修改請先「重新開啟 Step {n}」（factory.step.reopen）")


def _set_status(cx, rid, n, status):
    extra = ""
    if status == "doing":
        extra = ", started_at=COALESCE(started_at, datetime('now','localtime')), done_at=NULL"
    elif status == "done":
        extra = ", done_at=datetime('now','localtime')"
    cx.execute(f"UPDATE cf_steps SET status=?{extra}, updated_at=datetime('now','localtime') WHERE req_id=? AND step=?", (status, rid, n))


def _todo(ctx, rid, n, extra=None):
    cx_skills = extra.pop("_skills", []) if extra else []
    item = {"op": "factory.step", "req": rid, "step": n, "title": STEPS[n][1], "load_skills": cx_skills, "how": HOW[n]}
    item.update(extra or {})
    ctx["agent_todo"].append(item)


def _links(cx, rid, kind):
    return [{"ref": r[0], "meta": common.jload(r[1], {})} for r in
            cx.execute("SELECT ref, meta FROM cf_links WHERE req_id=? AND kind=? ORDER BY rowid", (rid, kind))]


# ---------- 需求 ----------
@op("factory.req.add")
def req_add(cx, o, ctx):
    need(o, "title")
    if o.get("id"):
        rid = o["id"]
    else:
        nums = [int(r[0][2:]) for r in cx.execute("SELECT id FROM cf_requirements")]
        rid = f"R-{max(nums, default=0) + 1}"
    cx.execute("INSERT INTO cf_requirements(id, title) VALUES (?,?)", (rid, o["title"]))
    defaults = fcfg(ctx).get("step_skills") or {}
    for n in STEPS:
        sk = (o.get("skills") or {}).get(str(n)) if isinstance(o.get("skills"), dict) else None
        sk = sk if sk is not None else defaults.get(str(n), [])
        cx.execute("INSERT INTO cf_steps(req_id, step, skills) VALUES (?,?,?)", (rid, n, json.dumps(sk, ensure_ascii=False)))
    out = [chg(rid, "factory.req.add", f"新增需求 {rid} {o['title']}（8 個步驟都是「尚未完成」）")]
    if o.get("body"):
        _set_status(cx, rid, 1, "doing")
        _doc(cx, ctx, rid, 1, o["body"].rstrip() + "\n")
        out.append(chg(f"{rid}:S1", "factory.step.save", "存入需求文字"))
    ctx["outputs"].append({"op": "factory.req.add", "id": rid})
    return out


@op("factory.req.set")
def req_set(cx, o, ctx):
    need(o, "id")
    row = _req(cx, o["id"])
    check_expect(ctx, o, row)
    sets = {k: o[k] for k in ("title", "status") if k in o}
    out = [chg(row["id"], "factory.req.set", None, k, row[k], v) for k, v in sets.items() if row[k] != v]
    if out:
        cx.execute(f"UPDATE cf_requirements SET {', '.join(k + '=?' for k in sets)}, updated_at=datetime('now','localtime') WHERE id=?",
                   (*sets.values(), row["id"]))
    return out


# ---------- 步驟控制 ----------
@op("factory.step.start")
def step_start(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    row = _step(cx, rid, n)
    if row["status"] == "doing":
        return []
    if row["status"] == "done":
        raise OpError(f"{_label(n)} 已完成；要修改請用 factory.step.reopen")
    if n > 1:
        prev = _step(cx, rid, n - 1)
        if prev["status"] != "done":
            raise OpError(f"{_label(n - 1)} 還沒完成（目前「{STATUS_ZH[prev['status']]}」），不能開始 {_label(n)}")
    old = row["status"]
    _set_status(cx, rid, n, "doing")
    _touch(cx, rid)
    _todo(ctx, rid, n, {"_skills": _skills(row)})
    return [chg(f"{rid}:S{n}", "factory.step.start", f"開始 {_label(n)}（技能：{'、'.join(_skills(row)) or '未選'}）", "status", old, "doing")]


@op("factory.step.skills")
def step_skills(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    sk = o.get("skills")
    if not isinstance(sk, list) or not all(isinstance(s, str) and s.strip() for s in sk):
        raise OpError("skills 必須是技能名稱的陣列（可以是空的）")
    sk = list(dict.fromkeys(s.strip() for s in sk))
    row = _step(cx, rid, n)
    cur = _skills(row)
    check_expect(ctx, o, {"skills": cur})
    if cur == sk:
        return []
    known = {s["name"] for s in fcfg(ctx).get("skill_catalog", [])}
    for s in sk:
        if known and s not in known:
            ctx["warnings"].append(f"技能 {s} 不在技能目錄（pm/config.json 的 factory.skill_catalog）；仍然記下")
    cx.execute("UPDATE cf_steps SET skills=?, updated_at=datetime('now','localtime') WHERE req_id=? AND step=?",
               (json.dumps(sk, ensure_ascii=False), rid, n))
    _touch(cx, rid)
    return [chg(f"{rid}:S{n}", "factory.step.skills", f"{_label(n)} 技能：{'、'.join(sk) or '（無）'}", "skills", cur, sk)]


@op("factory.step.save")
def step_save(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    if n not in EDITABLE:
        raise OpError(f"{_label(n)} 的文件由資料自動產生；只有 Step {'、'.join(map(str, EDITABLE))} 能直接存全文")
    out = _gate(cx, rid, n)
    row = _step(cx, rid, n)
    check_expect(ctx, o, row)
    if o.get("from") == "spec":
        text = _text(ctx, _step(cx, rid, 4))
    elif o.get("from"):
        raise OpError("from 目前只支援 spec")
    else:
        text = o.get("text") or ""
    if not text.strip():
        raise OpError("沒有內容可以存（text 是空的；from=spec 時 Step 4 也要先有 spec）")
    text = text.rstrip() + "\n"
    if _doc(cx, ctx, rid, n, text):
        v = _step(cx, rid, n)["version"]
        out.append(chg(f"{rid}:S{n}", "factory.step.save", f"{_label(n)} 存成 v{v}（{common.text_hash(text)}）", "hash", row["hash"], common.text_hash(text)))
        out += _invalidate(cx, rid, n)
    for rv in o.get("applies") or []:
        r = cx.execute("SELECT * FROM cf_reviews WHERE id=? AND req_id=?", (rv, rid)).fetchone()
        if r is None:
            raise OpError(f"找不到 {rid} 的 review 建議 #{rv}")
        if r["status"] in ("open", "adopted"):
            cx.execute("UPDATE cf_reviews SET status='applied' WHERE id=?", (rv,))
            out.append(chg(f"{rid}:review:{rv}", "factory.review.set", f"建議 #{rv} 已寫進 spec", "status", r["status"], "applied"))
    if o.get("applies"):
        _render_review(cx, ctx, rid)
    if out:
        _touch(cx, rid)
    return out


@op("factory.step.done")
def step_done(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    if n in (6, 7):
        raise OpError(f"{_label(n)} 要由使用者按 Approve（factory.approve gate={'spec' if n == 6 else 'design'}）才算完成")
    row = _step(cx, rid, n)
    if row["status"] == "done":
        return []
    if row["status"] != "doing":
        raise OpError(f"{_label(n)} 還沒開始（目前「{STATUS_ZH[row['status']]}」）")
    force = bool(o.get("force"))
    _check_done(cx, rid, n, row, ctx, force)
    _set_status(cx, rid, n, "done")
    out = [chg(f"{rid}:S{n}", "factory.step.done", f"{_label(n)} 完成", "status", "doing", "done")]
    if n == 8:
        cx.execute("UPDATE cf_requirements SET status='done', updated_at=datetime('now','localtime') WHERE id=?", (rid,))
        out.append(chg(rid, "factory.req.set", f"需求 {rid} 完成", "status", "active", "done"))
    _touch(cx, rid)
    return out


def _check_done(cx, rid, n, row, ctx, force):
    def count(sql, *a):
        return cx.execute(sql, (rid, *a)).fetchone()[0]
    if n == 1 and not row["hash"]:
        raise OpError("還沒有需求文字（factory.step.save --step 1）")
    if n == 2:
        if not count("SELECT COUNT(*) FROM cf_qa WHERE req_id=? AND status='answered'"):
            raise OpError("還沒有任何已回答的 grill 問題")
        opens = count("SELECT COUNT(*) FROM cf_qa WHERE req_id=? AND status='open'")
        if opens and not force:
            raise OpError(f"還有 {opens} 題沒回答（回答、略過，或加 force 強制完成）")
    if n == 3:
        live = count("SELECT COUNT(*) FROM cf_criteria WHERE req_id=? AND status<>'dropped'")
        if not live:
            raise OpError("還沒有驗收標準（factory.ac.add）")
        pend = count("SELECT COUNT(*) FROM cf_criteria WHERE req_id=? AND status='proposed'")
        if pend and not force:
            raise OpError(f"還有 {pend} 條驗收標準待確認（確認、丟棄，或加 force 強制完成）")
    if n == 4 and not row["hash"]:
        raise OpError("還沒有 spec（factory.step.save --step 4）")
    if n == 5:
        if not count("SELECT COUNT(*) FROM cf_reviews WHERE req_id=?") and not force:
            raise OpError("還沒有跑過 review；跑一輪（沒有發現也要 factory.review.add --clean），或加 force")
        left = count("SELECT COUNT(*) FROM cf_reviews WHERE req_id=? AND status IN ('open','adopted')")
        if left and not force:
            raise OpError(f"還有 {left} 條 review 建議沒處理（採納後要寫進 spec，或略過）")
    if n == 8 and not _links(cx, rid, "task"):
        raise OpError("還沒有 Job Card（factory.jobs.set）")


@op("factory.step.reopen")
def step_reopen(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    row = _step(cx, rid, n)
    if row["status"] not in ("done", "stale"):
        return []
    _set_status(cx, rid, n, "doing")
    out = [chg(f"{rid}:S{n}", "factory.step.reopen", f"重新開啟 {_label(n)}", "status", row["status"], "doing")]
    out += _invalidate(cx, rid, n)
    if n <= 6:
        sid = f"factory-{rid}"
        if cx.execute("UPDATE specs SET status='draft', updated_at=datetime('now','localtime') WHERE id=? AND status='active'", (sid,)).rowcount:
            out.append(chg(sid, "spec.status", "規格退回草稿（需重新 Approve）", "status", "active", "draft"))
    _touch(cx, rid)
    _todo(ctx, rid, n, {"_skills": _skills(row)})
    return out


@op("factory.step.run", "R")
def step_run(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    row = _step(cx, rid, n)
    if row["status"] not in ("doing", "stale"):
        raise OpError(f"{_label(n)} 目前「{STATUS_ZH[row['status']]}」；先開始這個步驟再請 Claude 做")
    _todo(ctx, rid, n, {"_skills": _skills(row), "note": o.get("note")})
    return []


# ---------- 步驟 2：grill-me ----------
def _render_grill(cx, ctx, rid):
    r = _req(cx, rid)
    lines = [f"# Grill-me：{r['title']}（{rid}）", ""]
    for q in cx.execute("SELECT * FROM cf_qa WHERE req_id=? ORDER BY seq", (rid,)):
        lines += [f"## Q{q['seq']}　{q['question']}", ""]
        opts = common.jload(q["options"], [])
        if opts:
            lines += ["選項：" + "／".join(opts), ""]
        if q["recommend"]:
            lines += [f"- 建議：{q['recommend']}"]
        lines += [f"- 答：{q['answer']}" if q["status"] == "answered" else ("- 答：（略過）" if q["status"] == "skipped" else "- 答：（尚未回答）"), ""]
    _doc(cx, ctx, rid, 2, "\n".join(lines).rstrip() + "\n")


@op("factory.qa.ask")
def qa_ask(cx, o, ctx):
    need(o, "req", "question")
    rid = o["req"]
    out = _gate(cx, rid, 2)
    seq = cx.execute("SELECT COALESCE(MAX(seq),0)+1 FROM cf_qa WHERE req_id=?", (rid,)).fetchone()[0]
    cx.execute("INSERT INTO cf_qa(req_id, seq, question, options, recommend) VALUES (?,?,?,?,?)",
               (rid, seq, o["question"], json.dumps(o["options"], ensure_ascii=False) if o.get("options") else None, o.get("recommend")))
    _render_grill(cx, ctx, rid)
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.qa.ask", "req": rid, "seq": seq})
    return out + [chg(f"{rid}:Q{seq}", "factory.qa.ask", f"Q{seq}：{o['question']}")]


def _qa(cx, o):
    need(o, "req", "seq")
    row = cx.execute("SELECT * FROM cf_qa WHERE req_id=? AND seq=?", (o["req"], o["seq"])).fetchone()
    if row is None:
        raise OpError(f"找不到 {o['req']} 的 Q{o['seq']}")
    return row


@op("factory.qa.answer")
def qa_answer(cx, o, ctx):
    need(o, "answer")
    row = _qa(cx, o)
    out = _gate(cx, o["req"], 2)
    check_expect(ctx, o, row)
    if row["status"] == "answered" and row["answer"] == o["answer"]:
        return out
    cx.execute("UPDATE cf_qa SET answer=?, status='answered', answered_at=datetime('now','localtime') WHERE req_id=? AND seq=?",
               (o["answer"], o["req"], o["seq"]))
    _render_grill(cx, ctx, o["req"])
    out += _invalidate(cx, o["req"], 2)
    _touch(cx, o["req"])
    return out + [chg(f"{o['req']}:Q{o['seq']}", "factory.qa.answer", f"Q{o['seq']} 回答：{o['answer']}", "answer", row["answer"], o["answer"])]


@op("factory.qa.skip")
def qa_skip(cx, o, ctx):
    row = _qa(cx, o)
    out = _gate(cx, o["req"], 2)
    if row["status"] == "skipped":
        return out
    cx.execute("UPDATE cf_qa SET status='skipped' WHERE req_id=? AND seq=?", (o["req"], o["seq"]))
    _render_grill(cx, ctx, o["req"])
    return out + [chg(f"{o['req']}:Q{o['seq']}", "factory.qa.skip", f"略過 Q{o['seq']}")]


# ---------- 步驟 3：acceptance criteria（/set-acceptance-criteria 的 feature list）----------
KIND_ZH = {"functional": "功能面", "system": "系統面"}


def _render_criteria(cx, ctx, rid):
    r = _req(cx, rid)
    rows = [dict(x) for x in cx.execute("SELECT * FROM cf_criteria WHERE req_id=? ORDER BY CAST(substr(id,4) AS INTEGER)", (rid,))]
    lines = [f"# Acceptance Criteria：{r['title']}（{rid}）", ""]
    for k in ("functional", "system"):
        lines += [f"## {KIND_ZH[k]}", ""]
        items = [x for x in rows if x["kind"] == k and x["status"] != "dropped"]
        lines += [f"- [{'x' if x['status'] == 'confirmed' else ' '}] **{x['id']}**　{x['text']}" + ("" if x["status"] == "confirmed" else "（待確認）") for x in items] or ["（無）"]
        lines.append("")
    _doc(cx, ctx, rid, 3, "\n".join(lines).rstrip() + "\n")
    fl = {"requirement": rid, "title": r["title"], "features": [
        {"id": x["id"], "category": x["kind"], "description": x["text"], "status": x["status"], "passes": False}
        for x in rows if x["status"] != "dropped"]}
    _queue(ctx, f"specs/factory/{rid}/feature_list.json", json.dumps(fl, ensure_ascii=False, indent=2) + "\n")


def _ac(cx, rid, aid):
    row = cx.execute("SELECT * FROM cf_criteria WHERE req_id=? AND id=?", (rid, aid)).fetchone()
    if row is None:
        raise OpError(f"找不到 {rid} 的驗收標準 {aid}")
    return row


def _kind(k):
    if k not in KIND_ALIAS:
        raise OpError("kind 必須是 functional（功能面）或 system（系統面）")
    return KIND_ALIAS[k]


@op("factory.ac.add")
def ac_add(cx, o, ctx):
    need(o, "req", "kind", "text")
    rid = o["req"]
    out = _gate(cx, rid, 3)
    live = cx.execute("SELECT COUNT(*) FROM cf_criteria WHERE req_id=? AND status<>'dropped'", (rid,)).fetchone()[0]
    mx = int(fcfg(ctx).get("max_criteria", 20))
    if live >= mx:
        raise OpError(f"驗收標準最多 {mx} 條（目前 {live}）；先合併或丟棄幾條")
    aid = o.get("id") or "AC-%d" % (max([int(r[0][3:]) for r in cx.execute("SELECT id FROM cf_criteria WHERE req_id=?", (rid,))], default=0) + 1)
    cx.execute("INSERT INTO cf_criteria(req_id, id, kind, text, status) VALUES (?,?,?,?,?)",
               (rid, aid, _kind(o["kind"]), o["text"], "confirmed" if o.get("confirmed") else "proposed"))
    _render_criteria(cx, ctx, rid)
    out += _invalidate(cx, rid, 3)
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.ac.add", "req": rid, "id": aid})
    return out + [chg(f"{rid}:{aid}", "factory.ac.add", f"{aid}（{KIND_ZH[_kind(o['kind'])]}）{o['text']}")]


@op("factory.ac.set")
def ac_set(cx, o, ctx):
    need(o, "req", "id")
    row = _ac(cx, o["req"], o["id"])
    out = _gate(cx, o["req"], 3)
    check_expect(ctx, o, row)
    sets = {}
    if "text" in o:
        sets["text"] = o["text"]
    if "kind" in o:
        sets["kind"] = _kind(o["kind"])
    if "status" in o:
        if o["status"] not in ("proposed", "confirmed", "dropped"):
            raise OpError("status 必須是 proposed／confirmed／dropped")
        sets["status"] = o["status"]
    ch = [chg(f"{o['req']}:{row['id']}", "factory.ac.set", None, k, row[k], v) for k, v in sets.items() if row[k] != v]
    if ch:
        cx.execute(f"UPDATE cf_criteria SET {', '.join(k + '=?' for k in sets)} WHERE req_id=? AND id=?", (*sets.values(), o["req"], row["id"]))
        _render_criteria(cx, ctx, o["req"])
        out += _invalidate(cx, o["req"], 3)
        _touch(cx, o["req"])
    return out + ch


@op("factory.ac.confirm")
def ac_confirm(cx, o, ctx):
    need(o, "req")
    rid = o["req"]
    ids = o.get("ids")
    rows = cx.execute("SELECT * FROM cf_criteria WHERE req_id=? AND status='proposed'", (rid,)).fetchall()
    if ids not in (None, "all"):
        rows = [r for r in rows if r["id"] in ids]
    out = _gate(cx, rid, 3) if rows else []
    for r in rows:
        cx.execute("UPDATE cf_criteria SET status='confirmed' WHERE req_id=? AND id=?", (rid, r["id"]))
        out.append(chg(f"{rid}:{r['id']}", "factory.ac.set", f"{r['id']} 已確認", "status", "proposed", "confirmed"))
    if rows:
        _render_criteria(cx, ctx, rid)
        _touch(cx, rid)
    return out


@op("factory.ac.remove")
def ac_remove(cx, o, ctx):
    need(o, "req", "id")
    row = _ac(cx, o["req"], o["id"])
    out = _gate(cx, o["req"], 3)
    cx.execute("DELETE FROM cf_criteria WHERE req_id=? AND id=?", (o["req"], row["id"]))
    _render_criteria(cx, ctx, o["req"])
    out += _invalidate(cx, o["req"], 3)
    return out + [chg(f"{o['req']}:{row['id']}", "factory.ac.remove", f"刪除 {row['id']}")]


# ---------- 步驟 5：review ----------
SEV_ZH = {"must": "必改", "should": "建議", "nit": "小事"}
RV_ZH = {"open": "待處理", "adopted": "已採納（待寫進 spec）", "applied": "已寫進 spec", "dismissed": "略過"}


def _render_review(cx, ctx, rid):
    r = _req(cx, rid)
    lines = [f"# Review：{r['title']}（{rid}）", ""]
    rounds = [x[0] for x in cx.execute("SELECT DISTINCT round FROM cf_reviews WHERE req_id=? ORDER BY round", (rid,))]
    for rd in rounds:
        rows = cx.execute("SELECT * FROM cf_reviews WHERE req_id=? AND round=? ORDER BY id", (rid, rd)).fetchall()
        lines += [f"## 第 {rd} 輪（審 spec v{rows[0]['spec_version'] or '?'}）", ""]
        lines += [f"- #{x['id']} [{SEV_ZH[x['severity']]}] {x['body']}　— {RV_ZH[x['status']]}" + (f"（{x['note']}）" if x["note"] else "") for x in rows]
        lines.append("")
    _doc(cx, ctx, rid, 5, "\n".join(lines).rstrip() + "\n")


@op("factory.review.add")
def review_add(cx, o, ctx):
    need(o, "req")
    rid = o["req"]
    if not o.get("clean"):
        need(o, "body")
    out = _gate(cx, rid, 5)
    mx = cx.execute("SELECT COALESCE(MAX(round),0) FROM cf_reviews WHERE req_id=?", (rid,)).fetchone()[0]
    rd = o.get("round")
    rd = mx + 1 if rd == "new" else (int(rd) if rd else max(mx, 1))
    body = o.get("body") or "本輪 review 沒有新的建議"
    sev = o.get("severity", "should")
    cur = cx.execute("INSERT INTO cf_reviews(req_id, round, spec_version, severity, body, source_skill, status) VALUES (?,?,?,?,?,?,?)",
                     (rid, rd, _step(cx, rid, 4)["version"], "nit" if o.get("clean") else sev, body, o.get("skill"),
                      "dismissed" if o.get("clean") else "open"))
    _render_review(cx, ctx, rid)
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.review.add", "req": rid, "id": cur.lastrowid, "round": rd})
    return out + [chg(f"{rid}:review:{cur.lastrowid}", "factory.review.add", f"第 {rd} 輪建議 #{cur.lastrowid}：{body}")]


@op("factory.review.set")
def review_set(cx, o, ctx):
    need(o, "req", "id")
    row = cx.execute("SELECT * FROM cf_reviews WHERE id=? AND req_id=?", (o["id"], o["req"])).fetchone()
    if row is None:
        raise OpError(f"找不到 {o['req']} 的 review 建議 #{o['id']}")
    out = _gate(cx, o["req"], 5)
    check_expect(ctx, o, row)
    sets = {k: o[k] for k in ("status", "note", "severity") if k in o}
    if sets.get("status") not in (None, "open", "adopted", "applied", "dismissed"):
        raise OpError("status 必須是 open／adopted／applied／dismissed")
    ch = [chg(f"{o['req']}:review:{row['id']}", "factory.review.set", f"建議 #{row['id']} → {RV_ZH.get(v, v)}" if k == "status" else None, k, row[k], v)
          for k, v in sets.items() if row[k] != v]
    if ch:
        cx.execute(f"UPDATE cf_reviews SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), row["id"]))
        _render_review(cx, ctx, o["req"])
        _touch(cx, o["req"])
    return out + ch


# ---------- 步驟 6、7：Approve ----------
@op("factory.approve")
def approve(cx, o, ctx):
    need(o, "req", "gate")
    rid, gate = o["req"], o["gate"]
    if gate not in ("spec", "design"):
        raise OpError("gate 必須是 spec（Final Spec → Feature Map）或 design（Architecture＋Feature Map → 展開 Job Card）")
    cfg = fcfg(ctx)
    if gate == "spec":
        row = _step(cx, rid, 6)
        if row["status"] == "done":
            return []
        if row["status"] != "doing":
            raise OpError(f"{_label(6)} 目前「{STATUS_ZH[row['status']]}」，要先開始並存入 Final Spec")
        if not row["hash"]:
            raise OpError("還沒有 Final Spec（factory.step.save --step 6）")
        check_expect(ctx, o, row)
        r = _req(cx, rid)
        sid = f"factory-{rid}"
        ex = cx.execute("SELECT * FROM specs WHERE id=?", (sid,)).fetchone()
        if ex is None:
            cx.execute("INSERT INTO specs(id, kind, path, status, version, hash) VALUES (?,?,?,?,?,?)",
                       (sid, "openspec", row["path"], "active", row["version"], row["hash"]))
        else:
            cx.execute("UPDATE specs SET path=?, status='active', version=?, hash=?, updated_at=datetime('now','localtime') WHERE id=?",
                       (row["path"], row["version"], row["hash"], sid))
        cx.execute("INSERT OR REPLACE INTO cf_links(req_id, kind, ref, meta) VALUES (?,?,?,?)", (rid, "spec", sid, json.dumps({"title": r["title"]}, ensure_ascii=False)))
        _set_status(cx, rid, 6, "done")
        s7 = _step(cx, rid, 7)
        _set_status(cx, rid, 7, "doing")
        _touch(cx, rid)
        _todo(ctx, rid, 7, {"_skills": _skills(s7)})
        return [chg(f"{rid}:S6", "factory.approve", f"Approve：{rid} Final Spec v{row['version']}（{row['hash']}）→ 輸出到 Feature Map", "status", "doing", "done"),
                chg(sid, "spec.status", f"登記規格 {sid}（已核准）"),
                chg(f"{rid}:S7", "factory.step.start", f"{_label(7)} 開始：產生 Feature Map 與 Architecture", "status", s7["status"], "doing")]
    row = _step(cx, rid, 7)
    if row["status"] == "done":
        return []
    if row["status"] != "doing":
        raise OpError(f"{_label(7)} 目前「{STATUS_ZH[row['status']]}」，要先有 Feature Map 與 Architecture")
    if not _links(cx, rid, "feature"):
        raise OpError("還沒有 Feature Map（factory.map.set）")
    if not _links(cx, rid, "diagram"):
        raise OpError("還沒有 Architecture（factory.arch.set）")
    s8 = _step(cx, rid, 8)
    _set_status(cx, rid, 7, "done")
    _set_status(cx, rid, 8, "doing")
    _touch(cx, rid)
    _todo(ctx, rid, 8, {"_skills": _skills(s8)})
    return [chg(f"{rid}:S7", "factory.approve", f"Approve：{rid} Architecture ＋ Feature Map → 展開 Job Card 與 Timeline", "status", "doing", "done"),
            chg(f"{rid}:S8", "factory.step.start", f"{_label(8)} 開始：展開 Job Card 與 Timeline", "status", s8["status"], "doing")]


# ---------- 步驟 7：Feature Map 與 Architecture ----------
def _resolve_feature(cx, rid, ref, keymap):
    if ref in keymap:
        return keymap[ref]
    for l in _links(cx, rid, "feature"):
        if l["ref"] == ref or l["meta"].get("key") == ref:
            return l["ref"]
    raise OpError(f"找不到 feature「{ref}」（用 key 或 F 編號）")


def _clear_features(cx, rid):
    ids = [l["ref"] for l in _links(cx, rid, "feature")]
    for fid in ids:
        cx.execute("DELETE FROM features WHERE id=?", (fid,))
    cx.execute("DELETE FROM cf_links WHERE req_id=? AND kind='feature'", (rid,))
    return ids


@op("factory.map.set")
def map_set(cx, o, ctx):
    need(o, "req", "features")
    rid = o["req"]
    out = _gate(cx, rid, 7)
    feats = o["features"]
    if not isinstance(feats, list) or not feats:
        raise OpError("features 必須是非空陣列")
    if _links(cx, rid, "feature"):
        if not o.get("replace"):
            raise OpError(f"{rid} 已有 Feature Map；要重做請加 replace=true（會刪掉舊的 feature）")
        gone = _clear_features(cx, rid)
        out.append(chg(rid, "factory.map.clear", f"清掉舊 Feature Map（{len(gone)} 個）"))
        ctx["dag_dirty"] = True
    live = {r[0] for r in cx.execute("SELECT id FROM cf_criteria WHERE req_id=? AND status<>'dropped'", (rid,))}
    spec_id = f"factory-{rid}" if cx.execute("SELECT 1 FROM specs WHERE id=?", (f"factory-{rid}",)).fetchone() else None
    keymap, covered = {}, set()
    for i, f in enumerate(feats, 1):
        need(f, "title")
        key = f.get("key") or f"f{i}"
        if key in keymap:
            raise OpError(f"feature key 重複：{key}")
        parents = [keymap[p] if p in keymap else _resolve_existing(cx, p) for p in f.get("parents") or []]
        ac = list(f.get("ac") or [])
        bad = [a for a in ac if a not in live]
        if bad:
            raise OpError(f"feature「{f['title']}」引用了不存在或已丟棄的驗收標準：{', '.join(bad)}")
        fid = f.get("id") or (ops_dag.next_child_id(cx, parents[0]) if parents else ops_dag.next_root_id(cx))
        out.append(ops_dag.add_feature(cx, ctx, fid, f["title"], f.get("summary"), f.get("status", "todo"), spec_id, parents, (), created_by=rid))
        cx.execute("INSERT INTO cf_links(req_id, kind, ref, meta) VALUES (?,?,?,?)", (rid, "feature", fid, json.dumps({"key": key, "ac": ac}, ensure_ascii=False)))
        keymap[key] = fid
        covered.update(ac)
    miss = sorted(live - covered, key=common.natural)
    if miss:
        ctx["warnings"].append("這些驗收標準沒有被任何 feature 涵蓋：" + "、".join(miss))
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.map.set", "req": rid, "features": keymap})
    return out


def _resolve_existing(cx, ref):
    if cx.execute("SELECT 1 FROM features WHERE id=?", (ref,)).fetchone():
        return ref
    raise OpError(f"找不到上游 feature「{ref}」（先在 features 列表裡宣告它，或用既有的 F 編號）")


@op("factory.arch.set")
def arch_set(cx, o, ctx):
    need(o, "req", "nodes")
    rid = o["req"]
    out = _gate(cx, rid, 7)
    dg = o.get("diagram") or {}
    did = dg.get("id") or f"arch-{rid}"
    title = dg.get("title") or f"{rid} 系統架構"
    old = cx.execute("SELECT 1 FROM arch_diagrams WHERE id=?", (did,)).fetchone()
    if old:
        if not o.get("replace"):
            raise OpError(f"架構圖 {did} 已存在；要重畫請加 replace=true")
        cx.execute("DELETE FROM arch_diagrams WHERE id=?", (did,))
        cx.execute("DELETE FROM cf_links WHERE req_id=? AND kind='diagram' AND ref=?", (rid, did))
        out.append(chg(did, "factory.arch.clear", f"清掉舊架構圖 {did}"))
    path = dg.get("path")
    h = common.file_hash(path) if path and common.abspath(path).exists() else None
    cx.execute("INSERT INTO arch_diagrams(id, feature_id, title, path, skill, hash, status) VALUES (?,?,?,?,?,?,?)",
               (did, None, title, path, dg.get("skill"), h, "draft"))
    col_n = {}
    for n in o["nodes"]:
        need(n, "id", "name")
        col = int(n.get("col", 0))
        col_n[col] = col_n.get(col, 0) + 1
        y = int(n["y"]) if "y" in n else 80 + 110 * (col_n[col] - 1)
        infra = n.get("infra_id")
        if infra and not cx.execute("SELECT 1 FROM infra_components WHERE id=?", (infra,)).fetchone():
            infra = None
        cx.execute("INSERT INTO arch_nodes(diagram_id, id, name, descr, kind, col, y, infra_id) VALUES (?,?,?,?,?,?,?,?)",
                   (did, str(n["id"]), n["name"], n.get("descr"), n.get("kind", "self"), col, y, infra))
    for e in o.get("edges") or []:
        need(e, "src", "dst")
        cx.execute("INSERT INTO arch_edges(diagram_id, src, dst, label, style) VALUES (?,?,?,?,?)",
                   (did, str(e["src"]), str(e["dst"]), e.get("label"), e.get("style", "solid")))
    keymap = {}
    for l in _links(cx, rid, "feature"):
        keymap[l["meta"].get("key", l["ref"])] = l["ref"]
    for a in o.get("assess") or []:
        need(a, "feature", "verdict", "rationale")
        ops_arch.arch_assess(cx, {"feature": _resolve_feature(cx, rid, a["feature"], keymap), "diagram": did, "verdict": a["verdict"],
                                  "rationale": a["rationale"], "nodes": a.get("nodes") or [], "skill": dg.get("skill") or "plan-system-design"}, ctx)
    cx.execute("INSERT INTO cf_links(req_id, kind, ref, meta) VALUES (?,?,?,?)", (rid, "diagram", did, json.dumps({"skill": dg.get("skill")}, ensure_ascii=False)))
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.arch.set", "req": rid, "diagram": did})
    return out + [chg(did, "factory.arch.set", f"架構圖 {did}：{len(o['nodes'])} 個方塊、{len(o.get('edges') or [])} 條箭頭")]


# ---------- 步驟 8：Job Card 與 Timeline ----------
def _next_workday(d, hol):
    while not is_workday(d, hol):
        d += timedelta(days=1)
    return d


@op("factory.jobs.set")
def jobs_set(cx, o, ctx):
    need(o, "req", "cards")
    rid = o["req"]
    out = _gate(cx, rid, 8)
    cards = o["cards"]
    if not isinstance(cards, list) or not cards:
        raise OpError("cards 必須是非空陣列")
    old = _links(cx, rid, "task")
    if old:
        if not o.get("replace"):
            raise OpError(f"{rid} 已有 Job Card；要重做請加 replace=true（只能刪還沒開始的）")
        bad = [l["ref"] for l in old if cx.execute("SELECT status FROM tasks WHERE id=?", (l["ref"],)).fetchone()[0] not in ("backlog", "todo")]
        if bad:
            raise OpError("這些任務已開始或完成，不能被取代：" + "、".join(bad))
        for l in old:
            cx.execute("DELETE FROM tasks WHERE id=?", (l["ref"],))
        cx.execute("DELETE FROM cf_links WHERE req_id=? AND kind='task'", (rid,))
        out.append(chg(rid, "factory.jobs.clear", f"清掉舊 Job Card（{len(old)} 張）"))
    hol = ctx["holidays"]
    base = common.parse_date(o.get("start")) or common.parse_date(ctx["today"])
    base = _next_workday(base, hol)
    fmap = {}
    for l in _links(cx, rid, "feature"):
        fmap[l["meta"].get("key", l["ref"])] = l["ref"]
        fmap[l["ref"]] = l["ref"]
    live = {r[0] for r in cx.execute("SELECT id FROM cf_criteria WHERE req_id=? AND status<>'dropped'", (rid,))}
    spec_id = f"factory-{rid}" if cx.execute("SELECT 1 FROM specs WHERE id=?", (f"factory-{rid}",)).fetchone() else None
    keymap, ends = {}, {}
    for i, c in enumerate(cards, 1):
        need(c, "title")
        key = c.get("key") or f"j{i}"
        if key in keymap:
            raise OpError(f"card key 重複：{key}")
        after = []
        for a in c.get("after") or []:
            if a in keymap:
                after.append(keymap[a])
            elif cx.execute("SELECT 1 FROM tasks WHERE id=?", (a,)).fetchone():
                after.append(a)
            else:
                raise OpError(f"card「{c['title']}」的前置「{a}」不存在（前置的 card 要排在前面）")
        ac = list(c.get("ac") or [])
        bad = [a for a in ac if a not in live]
        if bad:
            raise OpError(f"card「{c['title']}」引用了不存在或已丟棄的驗收標準：{', '.join(bad)}")
        wd = max(1, int(c.get("workdays", 2)))
        if c.get("start_date"):
            sd = common.parse_date(c["start_date"])
        else:
            prev_end = [common.parse_date(ends[a]) for a in after if a in ends]
            sd = _next_workday(add_workdays(max(prev_end), 1, hol), hol) if prev_end else base
        ed = common.parse_date(c["end_date"]) if c.get("end_date") else add_workdays(sd, wd - 1, hol)
        stage = STAGE_ALIAS.get(str(c.get("stage", "開發")).lower(), c.get("stage", "開發"))
        note = c.get("note") or ""
        if ac:
            note = (note + "；" if note else "") + "對應驗收標準 " + "、".join(ac)
        tid = ops_task._next_task_id(cx)
        out += ops_task.task_add(cx, {"id": tid, "title": c["title"], "stage": stage, "status": c.get("status", "todo" if not after else "backlog"),
                                      "owner": c.get("owner"), "skill": c.get("skill"), "spec_id": spec_id, "start_date": sd.isoformat(),
                                      "end_date": ed.isoformat(), "note": note or None, "after": after}, ctx)
        for fr in c.get("features") or []:
            if fr not in fmap:
                raise OpError(f"card「{c['title']}」的 feature「{fr}」不存在")
            cx.execute("INSERT OR IGNORE INTO feature_tasks(feature_id, task_id) VALUES (?,?)", (fmap[fr], tid))
        cx.execute("INSERT INTO cf_links(req_id, kind, ref, meta) VALUES (?,?,?,?)",
                   (rid, "task", tid, json.dumps({"key": key, "ac": ac, "workdays": wd}, ensure_ascii=False)))
        keymap[key] = tid
        ends[tid] = ed.isoformat()
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.jobs.set", "req": rid, "cards": keymap})
    return out
