"""Software Factory ops (the cf_* tables).

One requirement (R-n) goes through 8 steps:
  1 Requirement Input -> 2 Grill-me -> 3 Acceptance Criteria -> 4 Spec -> 5 Doc Review
  -> 6 Final Spec (Approve -> Feature Map) -> 7 Architecture + Feature Map (Approve -> expand) -> 8 Job Cards + Timeline
Every step is driven from the chat (factory.py). The view only shows the result. Everything goes through the ops in this file, so it always lands in the .db.
The text output lives in files (specs/factory/<R-id>/); the database keeps only path, hash, version and status.
"""
import json
import re
from datetime import timedelta

import common
import ops_arch
import ops_feature
import ops_task
from ops import OpError, add_workdays, check_expect, chg, is_workday, need, op

STEPS = {
    1: ("requirement", "Requirement Input"),
    2: ("grill", "Grill-me"),
    3: ("criteria", "Acceptance Criteria"),
    4: ("spec", "Spec"),
    5: ("review", "Doc Review"),
    6: ("final", "Final Spec"),
    7: ("design", "Architecture + Feature Map"),
    8: ("jobs", "Job Cards + Timeline"),
}
DOC_FILES = {1: "01-requirement.md", 2: "02-grill.md", 3: "03-acceptance.md", 4: "04-spec.md", 5: "05-review.md", 6: "06-final-spec.md"}
EDITABLE = (1, 4, 6)                         # steps whose whole text is saved directly; the documents of steps 2, 3 and 5 are generated from Q&A, criteria and findings
# The spec template (Steps 4 and 6 use it; no skill). The section names follow the plan.md of ryan-coding-skills, so the Final Spec can become docs/plan.md.
# A project can replace it with factory.spec_template in pm/config.json (for example to write the sections in its own language).
SPEC_TEMPLATE_DEFAULT = """## Status
Stage 1 done.

## Goal
One sentence.

## Scope and non-goals
What is in. What is out.

## Acceptance criteria
See `feature_list.json`

### AC-1 <the criterion as written>
How the spec covers it. One section per criterion; a criterion without a section was missed.

## Constraints and assumptions
Include deployment and infrastructure assumptions.

## Decision log
Question -> answer. Copy the grill result; do not change it.

## Known shortcuts
Places that can only be done a temporary way. Write "None" if there are none.

## To clarify
What is still undecided.
"""
HOW = {
    1: "Tidy up the requirement text the user gave and save it with factory.step.save. The user's words win; do not invent anything.",
    2: "Load the selected skill (grill-me). Ask one question at a time: factory.qa.ask (with your recommended answer) -> the user answers -> factory.qa.answer. Run factory.step.done once nothing is vague.",
    3: "Load /set-acceptance-criteria and follow it (its format wins). From the requirement and the grill answers, list feature and system criteria with factory.ac.add (at most 20); every one needs steps (input and expected output), a checker (code, llm_rubric or human), a rubric when the checker is llm_rubric (pass / fail / unknown) and from (Goal, Context, Constraints). Confirm them one by one with the user (factory.ac.set status=confirmed), then factory.step.done. The file specs/factory/<R>/feature_list.json is written in the format of the skill.",
    4: "No skill. Combine the requirement, the grill answers and the criteria into a spec that follows the spec template: run factory.py context --req <R> --step 4 to get the material and the template, then factory.step.save --step 4. Every AC must have its own section.",
    5: "Review the current spec with the selected skill (elephant-goldfish-doc-reviewer) and add each finding with factory.review.add. When the user adopts one (factory.review.set status=adopted), change the spec (factory.step.save --step 4 --applies <finding id>) and run the next round. When nothing is left open, factory.step.done.",
    6: "No skill. Save the final version as the Final Spec (factory.step.save --step 6 --from spec, or paste the full text) and ask the user to approve it (factory.approve gate=spec). Keep the section names of the spec template (factory.py context --step 6 shows it).",
    7: "Read the Final Spec and the criteria: build the Feature Map with factory.map.set and draw the Architecture with factory.arch.set (plan-system-design / diagram-design). Once both exist, ask the user to approve (factory.approve gate=design).",
    8: "Expand the Feature Map and the Architecture into Job Cards and a Timeline with factory.jobs.set; then factory.step.done.",
}
STAGE_ALIAS = {"requirement": "Requirements", "requirements": "Requirements", "design": "Design", "dev": "Build", "develop": "Build", "build": "Build", "implementation": "Build", "impl": "Build",
               "refactor": "Refactor", "test": "Test", "testing": "Test", "verify": "Verify", "verification": "Verify"}
KIND_ALIAS = {"functional": "functional", "function": "functional", "feature": "functional", "system": "system"}
CHECKERS = ("code", "llm_rubric", "human")
SOURCES = ("Goal", "Context", "Constraints")
STATUS_LABEL = {"todo": "not done yet", "doing": "in progress", "done": "done", "stale": "needs redo"}


def fcfg(ctx):
    return (ctx.get("cfg") or {}).get("factory") or {}


def spec_template(cfg):
    """The spec template of Steps 4 and 6: factory.spec_template in pm/config.json, else the built-in English one."""
    t = ((cfg or {}).get("factory") or {}).get("spec_template")
    return t if isinstance(t, str) and t.strip() else SPEC_TEMPLATE_DEFAULT


# ---------- read helpers ----------
def _req(cx, rid):
    row = cx.execute("SELECT * FROM cf_requirements WHERE id=?", (rid,)).fetchone()
    if row is None:
        raise OpError(f"requirement {rid} not found")
    return row


def _step(cx, rid, n):
    n = _n(n)
    row = cx.execute("SELECT * FROM cf_steps WHERE req_id=? AND step=?", (rid, n)).fetchone()
    if row is None:
        _req(cx, rid)
        raise OpError(f"{rid} has no Step {n}")
    return row


def _n(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        raise OpError(f"step must be an integer from 1 to 8: {n!r}") from None
    if n not in STEPS:
        raise OpError(f"step must be 1 to 8: {n}")
    return n


def _label(n):
    return f"Step {n} {STEPS[n][1]}"


def _skills(row):
    return common.jload(row["skills"], [])


def _text(ctx, row):
    """The current content of a step document (a document queued earlier in the same batch and not yet written wins)."""
    if not row["path"]:
        return ""
    q = ctx.get("_cf_files") or {}
    if row["path"] in q:
        return q[row["path"]]
    p = common.abspath(row["path"])
    return p.read_text(encoding="utf-8") if p.exists() else ""


def doc_text(rid, n, cx=None):
    """For the view and the CLI (read-only): the full text of a step document."""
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


# ---------- write helpers ----------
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
    """Write (queue the write of) a step document and update path / hash / version in cf_steps. No version bump if the content did not change. True means it changed."""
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
    """The content of step n changed: later steps that were done are marked "needs redo"."""
    out = []
    for (s,) in cx.execute("SELECT step FROM cf_steps WHERE req_id=? AND step>? AND status='done' ORDER BY step", (rid, n)).fetchall():
        cx.execute("UPDATE cf_steps SET status='stale', updated_at=datetime('now','localtime') WHERE req_id=? AND step=?", (rid, s))
        out.append(chg(f"{rid}:S{s}", "factory.step.stale", f"{_label(s)} needs redo (upstream {_label(n)} changed)", "status", "done", "stale"))
    if out:
        cx.execute("UPDATE cf_requirements SET status='active' WHERE id=? AND status='done'", (rid,))
    return out


def _gate(cx, rid, n):
    """Content changes are only allowed in a step that is in progress. Returns the status change (stale -> doing) as a chg."""
    row = _step(cx, rid, n)
    st = row["status"]
    if st == "doing":
        return []
    if n == 4 and _step(cx, rid, 5)["status"] == "doing":   # during Doc Review the spec may be edited directly
        return []
    if st == "stale":
        raise OpError(f"{_label(n)} needs redo (upstream changed); redo in order: say \"Start Step {n}\" first (factory.step.start)")
    if st == "todo":
        raise OpError(f"{_label(n)} has not started; say \"Start Step {n}\" first (factory.step.start)")
    raise OpError(f"{_label(n)} is done; reopen it first to change it (factory.step.reopen)")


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


# ---------- requirements ----------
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
    out = [chg(rid, "factory.req.add", f"added requirement {rid} {o['title']} (all 8 steps are \"not done yet\")")]
    if o.get("body"):
        _set_status(cx, rid, 1, "doing")
        _doc(cx, ctx, rid, 1, o["body"].rstrip() + "\n")
        out.append(chg(f"{rid}:S1", "factory.step.save", "saved the requirement text"))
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


# ---------- step control ----------
@op("factory.step.start")
def step_start(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    row = _step(cx, rid, n)
    if row["status"] == "doing":
        return []
    if row["status"] == "done":
        raise OpError(f"{_label(n)} is done; use factory.step.reopen to change it")
    if n > 1:
        prev = _step(cx, rid, n - 1)
        if prev["status"] != "done":
            raise OpError(f"{_label(n - 1)} is not done yet (now \"{STATUS_LABEL[prev['status']]}\"), so {_label(n)} cannot start")
    old = row["status"]
    _set_status(cx, rid, n, "doing")
    _touch(cx, rid)
    _todo(ctx, rid, n, {"_skills": _skills(row)})
    return [chg(f"{rid}:S{n}", "factory.step.start", f"started {_label(n)} (skills: {', '.join(_skills(row)) or 'none'})", "status", old, "doing")]


@op("factory.step.skills")
def step_skills(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    sk = o.get("skills")
    if not isinstance(sk, list) or not all(isinstance(s, str) and s.strip() for s in sk):
        raise OpError("skills must be an array of skill names (it may be empty)")
    sk = list(dict.fromkeys(s.strip() for s in sk))
    if n == 1 and sk:
        raise OpError("Step 1 (Requirement Input) uses no skills")
    row = _step(cx, rid, n)
    cur = _skills(row)
    check_expect(ctx, o, {"skills": cur})
    if cur == sk:
        return []
    known = {s["name"] for s in fcfg(ctx).get("skill_catalog", [])}
    for s in sk:
        if known and s not in known:
            ctx["warnings"].append(f"skill {s} is not in the skill catalog (factory.skill_catalog in pm/config.json); recorded anyway")
    cx.execute("UPDATE cf_steps SET skills=?, updated_at=datetime('now','localtime') WHERE req_id=? AND step=?",
               (json.dumps(sk, ensure_ascii=False), rid, n))
    _touch(cx, rid)
    return [chg(f"{rid}:S{n}", "factory.step.skills", f"{_label(n)} skills: {', '.join(sk) or '(none)'}", "skills", cur, sk)]


@op("factory.step.save")
def step_save(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    if n not in EDITABLE:
        raise OpError(f"the document of {_label(n)} is generated from data; only Steps {', '.join(map(str, EDITABLE))} take a full text")
    out = _gate(cx, rid, n)
    row = _step(cx, rid, n)
    check_expect(ctx, o, row)
    if o.get("from") == "spec":
        text = _text(ctx, _step(cx, rid, 4))
    elif o.get("from"):
        raise OpError("from only supports spec")
    else:
        text = o.get("text") or ""
    if not text.strip():
        raise OpError("nothing to save (text is empty; with from=spec, Step 4 needs a spec first)")
    text = text.rstrip() + "\n"
    if _doc(cx, ctx, rid, n, text):
        v = _step(cx, rid, n)["version"]
        out.append(chg(f"{rid}:S{n}", "factory.step.save", f"{_label(n)} saved as v{v} ({common.text_hash(text)})", "hash", row["hash"], common.text_hash(text)))
        out += _invalidate(cx, rid, n)
    for rv in o.get("applies") or []:
        r = cx.execute("SELECT * FROM cf_reviews WHERE id=? AND req_id=?", (rv, rid)).fetchone()
        if r is None:
            raise OpError(f"{rid} has no review finding #{rv}")
        if r["status"] in ("open", "adopted"):
            cx.execute("UPDATE cf_reviews SET status='applied' WHERE id=?", (rv,))
            out.append(chg(f"{rid}:review:{rv}", "factory.review.set", f"finding #{rv} is now in the spec", "status", r["status"], "applied"))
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
        raise OpError(f"{_label(n)} is finished by the user's approval (factory.approve gate={'spec' if n == 6 else 'design'})")
    row = _step(cx, rid, n)
    if row["status"] == "done":
        return []
    if row["status"] != "doing":
        raise OpError(f"{_label(n)} has not started (now \"{STATUS_LABEL[row['status']]}\")")
    force = bool(o.get("force"))
    _check_done(cx, rid, n, row, ctx, force)
    _set_status(cx, rid, n, "done")
    out = [chg(f"{rid}:S{n}", "factory.step.done", f"{_label(n)} done", "status", "doing", "done")]
    if n == 8:
        cx.execute("UPDATE cf_requirements SET status='done', updated_at=datetime('now','localtime') WHERE id=?", (rid,))
        out.append(chg(rid, "factory.req.set", f"requirement {rid} done", "status", "active", "done"))
    _touch(cx, rid)
    return out


def _check_done(cx, rid, n, row, ctx, force):
    def count(sql, *a):
        return cx.execute(sql, (rid, *a)).fetchone()[0]
    if n == 1 and not row["hash"]:
        raise OpError("there is no requirement text yet (factory.step.save --step 1)")
    if n == 2:
        if not count("SELECT COUNT(*) FROM cf_qa WHERE req_id=? AND status='answered'"):
            raise OpError("no grill question has been answered yet")
        opens = count("SELECT COUNT(*) FROM cf_qa WHERE req_id=? AND status='open'")
        if opens and not force:
            raise OpError(f"{opens} question(s) are unanswered (answer them, skip them, or add force)")
    if n == 3:
        live = count("SELECT COUNT(*) FROM cf_criteria WHERE req_id=? AND status<>'dropped'")
        if not live:
            raise OpError("there are no acceptance criteria yet (factory.ac.add)")
        pend = count("SELECT COUNT(*) FROM cf_criteria WHERE req_id=? AND status='proposed'")
        if pend and not force:
            raise OpError(f"{pend} acceptance criteria are waiting for confirmation (confirm or drop them, or add force)")
        gaps = criterion_gaps([dict(x) for x in cx.execute("SELECT * FROM cf_criteria WHERE req_id=? AND status<>'dropped' ORDER BY id", (rid,))])
        if gaps and not force:
            raise OpError("/set-acceptance-criteria needs steps, checker, rubric (for llm_rubric) and from on every criterion; missing: " + "; ".join(gaps[:6]) + " (or add force)")
    if n == 4 and not row["hash"]:
        raise OpError("there is no spec yet (factory.step.save --step 4)")
    if n == 5:
        if not count("SELECT COUNT(*) FROM cf_reviews WHERE req_id=?") and not force:
            raise OpError("no review has run yet; run one (record factory.review.add --clean even if nothing was found), or add force")
        left = count("SELECT COUNT(*) FROM cf_reviews WHERE req_id=? AND status IN ('open','adopted')")
        if left and not force:
            raise OpError(f"{left} review finding(s) are not handled (adopted ones must be written into the spec, or dismiss them)")
    if n == 8 and not _links(cx, rid, "task"):
        raise OpError("there are no Job Cards yet (factory.jobs.set)")


@op("factory.step.reopen")
def step_reopen(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    row = _step(cx, rid, n)
    if row["status"] not in ("done", "stale"):
        return []
    _set_status(cx, rid, n, "doing")
    out = [chg(f"{rid}:S{n}", "factory.step.reopen", f"reopened {_label(n)}", "status", row["status"], "doing")]
    out += _invalidate(cx, rid, n)
    if n <= 6:
        sid = f"factory-{rid}"
        if cx.execute("UPDATE specs SET status='draft', updated_at=datetime('now','localtime') WHERE id=? AND status='active'", (sid,)).rowcount:
            out.append(chg(sid, "spec.status", "spec goes back to draft (it needs a new approval)", "status", "active", "draft"))
    _touch(cx, rid)
    _todo(ctx, rid, n, {"_skills": _skills(row)})
    return out


@op("factory.step.run", "R")
def step_run(cx, o, ctx):
    need(o, "req", "step")
    rid, n = o["req"], _n(o["step"])
    row = _step(cx, rid, n)
    if row["status"] not in ("doing", "stale"):
        raise OpError(f"{_label(n)} is \"{STATUS_LABEL[row['status']]}\"; start this step before asking Claude to work on it")
    _todo(ctx, rid, n, {"_skills": _skills(row), "note": o.get("note")})
    return []


# ---------- Step 2: grill-me ----------
def _render_grill(cx, ctx, rid):
    r = _req(cx, rid)
    lines = [f"# Grill-me: {r['title']} ({rid})", ""]
    for q in cx.execute("SELECT * FROM cf_qa WHERE req_id=? ORDER BY seq", (rid,)):
        lines += [f"## Q{q['seq']}  {q['question']}", ""]
        opts = common.jload(q["options"], [])
        if opts:
            lines += ["Options: " + " / ".join(opts), ""]
        if q["recommend"]:
            lines += [f"- Recommended: {q['recommend']}"]
        lines += [f"- Answer: {q['answer']}" if q["status"] == "answered" else ("- Answer: (skipped)" if q["status"] == "skipped" else "- Answer: (not answered yet)"), ""]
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
    return out + [chg(f"{rid}:Q{seq}", "factory.qa.ask", f"Q{seq}: {o['question']}")]


def _qa(cx, o):
    need(o, "req", "seq")
    row = cx.execute("SELECT * FROM cf_qa WHERE req_id=? AND seq=?", (o["req"], o["seq"])).fetchone()
    if row is None:
        raise OpError(f"{o['req']} has no Q{o['seq']}")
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
    return out + [chg(f"{o['req']}:Q{o['seq']}", "factory.qa.answer", f"Q{o['seq']} answered: {o['answer']}", "answer", row["answer"], o["answer"])]


@op("factory.qa.skip")
def qa_skip(cx, o, ctx):
    row = _qa(cx, o)
    out = _gate(cx, o["req"], 2)
    if row["status"] == "skipped":
        return out
    cx.execute("UPDATE cf_qa SET status='skipped' WHERE req_id=? AND seq=?", (o["req"], o["seq"]))
    _render_grill(cx, ctx, o["req"])
    return out + [chg(f"{o['req']}:Q{o['seq']}", "factory.qa.skip", f"skipped Q{o['seq']}")]


# ---------- Step 3: acceptance criteria (the feature list of /set-acceptance-criteria) ----------
KIND_LABEL = {"functional": "functional", "system": "system"}


CRIT_ORDER = "ORDER BY kind, CAST(substr(id, length(rtrim(id,'0123456789'))+1) AS INTEGER)"


def feature_list_json(rows):
    """The docs/feature_list.json of /set-acceptance-criteria: one entry per confirmed criterion; coding agents may only change `passes` later."""
    out = []
    for x in rows:
        if x["status"] != "confirmed":
            continue
        e = {"id": x["id"], "category": "feature" if x["kind"] == "functional" else "system", "description": x["text"]}
        if x.get("steps") is not None:
            e["steps"] = common.jload(x["steps"], [])
        if x.get("checker"):
            e["checker"] = x["checker"]
        if x.get("rubric"):
            e["rubric"] = common.jload(x["rubric"], {})
        if x.get("source") is not None:
            e["from"] = common.jload(x["source"], [])
        e["passes"] = False
        out.append(e)
    return out


def _render_criteria(cx, ctx, rid):
    r = _req(cx, rid)
    rows = [dict(x) for x in cx.execute(f"SELECT * FROM cf_criteria WHERE req_id=? {CRIT_ORDER}", (rid,))]
    lines = [f"# Acceptance Criteria: {r['title']} ({rid})", ""]
    for k in ("functional", "system"):
        lines += [f"## {KIND_LABEL[k]}", ""]
        items = [x for x in rows if x["kind"] == k and x["status"] != "dropped"]
        lines += [f"- [{'x' if x['status'] == 'confirmed' else ' '}] **{x['id']}**  {x['text']}" + ("" if x["status"] == "confirmed" else " (to confirm)")
                  + ("" if not x["checker"] else f"  `{x['checker']}`") for x in items] or ["(none)"]
        lines.append("")
    _doc(cx, ctx, rid, 3, "\n".join(lines).rstrip() + "\n")
    _queue(ctx, f"specs/factory/{rid}/feature_list.json", json.dumps(feature_list_json(rows), ensure_ascii=False, indent=2) + "\n")


def _crit_fields(o, partial=False):
    """Validate the optional /set-acceptance-criteria fields of an op; returns the column values that were given."""
    out = {}
    if "steps" in o:
        st = o["steps"]
        if isinstance(st, str):
            st = [x.strip() for x in st.split("|") if x.strip()]
        if not isinstance(st, list) or not all(isinstance(x, str) and x.strip() for x in st):
            raise OpError("steps must be a list of non-empty strings (the CLI takes them separated by |)")
        out["steps"] = json.dumps(st, ensure_ascii=False)
    if "checker" in o:
        if o["checker"] not in CHECKERS:
            raise OpError("checker must be one of: " + ", ".join(CHECKERS))
        out["checker"] = o["checker"]
    if "rubric" in o:
        rb = o["rubric"]
        if isinstance(rb, str):
            try:
                rb = json.loads(rb)
            except ValueError:
                raise OpError("rubric must be JSON {\"pass\": ..., \"fail\": ..., \"unknown\": ...}")
        if not isinstance(rb, dict) or set(rb) != {"pass", "fail", "unknown"} or not all(isinstance(v, str) and v.strip() for v in rb.values()):
            raise OpError("rubric needs exactly pass, fail and unknown, each a non-empty sentence")
        out["rubric"] = json.dumps(rb, ensure_ascii=False)
    if "from" in o:
        fr = o["from"]
        if isinstance(fr, str):
            fr = [x.strip() for x in fr.split(",") if x.strip()]
        if not isinstance(fr, list) or not fr or not all(x in SOURCES for x in fr):
            raise OpError("from must list at least one of: " + ", ".join(SOURCES))
        out["source"] = json.dumps(fr, ensure_ascii=False)
    return out


def criterion_gaps(rows):
    """What a live criterion still lacks before Step 3 can finish (the fields /set-acceptance-criteria requires)."""
    gaps = []
    for x in rows:
        miss = []
        if not common.jload(x["steps"], []) if x["steps"] else True:
            miss.append("steps")
        if not x["checker"]:
            miss.append("checker")
        elif x["checker"] == "llm_rubric" and not x["rubric"]:
            miss.append("rubric")
        if not x["source"]:
            miss.append("from")
        if miss:
            gaps.append(f"{x['id']} ({', '.join(miss)})")
    return gaps


def _ac(cx, rid, aid):
    row = cx.execute("SELECT * FROM cf_criteria WHERE req_id=? AND id=?", (rid, aid)).fetchone()
    if row is None:
        raise OpError(f"{rid} has no acceptance criterion {aid}")
    return row


def _kind(k):
    if k not in KIND_ALIAS:
        raise OpError("kind must be functional or system")
    return KIND_ALIAS[k]


@op("factory.ac.add")
def ac_add(cx, o, ctx):
    need(o, "req", "kind", "text")
    rid = o["req"]
    out = _gate(cx, rid, 3)
    live = cx.execute("SELECT COUNT(*) FROM cf_criteria WHERE req_id=? AND status<>'dropped'", (rid,)).fetchone()[0]
    mx = int(fcfg(ctx).get("max_criteria", 20))
    if live >= mx:
        raise OpError(f"at most {mx} acceptance criteria (now {live}); merge or drop some first")
    kind = _kind(o["kind"])
    extra = _crit_fields(o)
    if extra.get("checker") == "llm_rubric" and "rubric" not in extra:
        raise OpError("a criterion with checker llm_rubric needs a rubric (pass / fail / unknown)")
    if extra.get("checker") != "llm_rubric":
        extra.pop("rubric", None)
    pre = "F" if kind == "functional" else "S"
    nums = [int(m.group(1)) for (i,) in cx.execute("SELECT id FROM cf_criteria WHERE req_id=?", (rid,)) for m in [re.fullmatch(pre + r"(\d+)", i)] if m]
    aid = o.get("id") or f"{pre}{max(nums, default=0) + 1:02d}"
    cols = ["req_id", "id", "kind", "text", "status"] + list(extra)
    cx.execute(f"INSERT INTO cf_criteria({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
               (rid, aid, kind, o["text"], "confirmed" if o.get("confirmed") else "proposed", *extra.values()))
    _render_criteria(cx, ctx, rid)
    out += _invalidate(cx, rid, 3)
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.ac.add", "req": rid, "id": aid})
    return out + [chg(f"{rid}:{aid}", "factory.ac.add", f"{aid} ({KIND_LABEL[_kind(o['kind'])]}) {o['text']}")]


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
            raise OpError("status must be proposed / confirmed / dropped")
        sets["status"] = o["status"]
    sets.update(_crit_fields(o))
    if (sets.get("checker") or row["checker"]) == "llm_rubric" and not (sets.get("rubric") or row["rubric"]):
        raise OpError("a criterion with checker llm_rubric needs a rubric (pass / fail / unknown)")
    if sets.get("checker") in ("code", "human"):
        sets["rubric"] = None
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
        out.append(chg(f"{rid}:{r['id']}", "factory.ac.set", f"{r['id']} confirmed", "status", "proposed", "confirmed"))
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
    return out + [chg(f"{o['req']}:{row['id']}", "factory.ac.remove", f"removed {row['id']}")]


# ---------- Step 5: Doc Review ----------
SEV_LABEL = {"must": "must fix", "should": "should fix", "nit": "nit"}
RV_LABEL = {"open": "open", "adopted": "adopted (not in the spec yet)", "applied": "in the spec", "dismissed": "dismissed"}


def _render_review(cx, ctx, rid):
    r = _req(cx, rid)
    lines = [f"# Doc Review: {r['title']} ({rid})", ""]
    rounds = [x[0] for x in cx.execute("SELECT DISTINCT round FROM cf_reviews WHERE req_id=? ORDER BY round", (rid,))]
    for rd in rounds:
        rows = cx.execute("SELECT * FROM cf_reviews WHERE req_id=? AND round=? ORDER BY id", (rid, rd)).fetchall()
        lines += [f"## Round {rd} (reviewing spec v{rows[0]['spec_version'] or '?'})", ""]
        lines += [f"- #{x['id']} [{SEV_LABEL[x['severity']]}] {x['body']}  - {RV_LABEL[x['status']]}" + (f" ({x['note']})" if x["note"] else "") for x in rows]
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
    body = o.get("body") or "No new findings in this round"
    sev = o.get("severity", "should")
    cur = cx.execute("INSERT INTO cf_reviews(req_id, round, spec_version, severity, body, source_skill, status) VALUES (?,?,?,?,?,?,?)",
                     (rid, rd, _step(cx, rid, 4)["version"], "nit" if o.get("clean") else sev, body, o.get("skill"),
                      "dismissed" if o.get("clean") else "open"))
    _render_review(cx, ctx, rid)
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.review.add", "req": rid, "id": cur.lastrowid, "round": rd})
    return out + [chg(f"{rid}:review:{cur.lastrowid}", "factory.review.add", f"round {rd} finding #{cur.lastrowid}: {body}")]


@op("factory.review.set")
def review_set(cx, o, ctx):
    need(o, "req", "id")
    row = cx.execute("SELECT * FROM cf_reviews WHERE id=? AND req_id=?", (o["id"], o["req"])).fetchone()
    if row is None:
        raise OpError(f"{o['req']} has no review finding #{o['id']}")
    out = _gate(cx, o["req"], 5)
    check_expect(ctx, o, row)
    sets = {k: o[k] for k in ("status", "note", "severity") if k in o}
    if sets.get("status") not in (None, "open", "adopted", "applied", "dismissed"):
        raise OpError("status must be open / adopted / applied / dismissed")
    ch = [chg(f"{o['req']}:review:{row['id']}", "factory.review.set", f"finding #{row['id']} -> {RV_LABEL.get(v, v)}" if k == "status" else None, k, row[k], v)
          for k, v in sets.items() if row[k] != v]
    if ch:
        cx.execute(f"UPDATE cf_reviews SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), row["id"]))
        _render_review(cx, ctx, o["req"])
        _touch(cx, o["req"])
    return out + ch


# ---------- Steps 6 and 7: Approve ----------
@op("factory.approve")
def approve(cx, o, ctx):
    need(o, "req", "gate")
    rid, gate = o["req"], o["gate"]
    if gate not in ("spec", "design"):
        raise OpError("gate must be spec (Final Spec -> Feature Map) or design (Architecture + Feature Map -> expand Job Cards)")
    cfg = fcfg(ctx)
    if gate == "spec":
        row = _step(cx, rid, 6)
        if row["status"] == "done":
            return []
        if row["status"] != "doing":
            raise OpError(f"{_label(6)} is \"{STATUS_LABEL[row['status']]}\"; start it and save the Final Spec first")
        if not row["hash"]:
            raise OpError("there is no Final Spec yet (factory.step.save --step 6)")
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
        return [chg(f"{rid}:S6", "factory.approve", f"Approve: {rid} Final Spec v{row['version']} ({row['hash']}) -> output to the Feature Map", "status", "doing", "done"),
                chg(sid, "spec.status", f"registered spec {sid} (approved)"),
                chg(f"{rid}:S7", "factory.step.start", f"{_label(7)} started: make the Feature Map and the Architecture", "status", s7["status"], "doing")]
    row = _step(cx, rid, 7)
    if row["status"] == "done":
        return []
    if row["status"] != "doing":
        raise OpError(f"{_label(7)} is \"{STATUS_LABEL[row['status']]}\"; it needs a Feature Map and an Architecture first")
    if not _links(cx, rid, "feature"):
        raise OpError("there is no Feature Map yet (factory.map.set)")
    if not _links(cx, rid, "diagram"):
        raise OpError("there is no Architecture yet (factory.arch.set)")
    s8 = _step(cx, rid, 8)
    _set_status(cx, rid, 7, "done")
    _set_status(cx, rid, 8, "doing")
    _touch(cx, rid)
    _todo(ctx, rid, 8, {"_skills": _skills(s8)})
    return [chg(f"{rid}:S7", "factory.approve", f"Approve: {rid} Architecture + Feature Map -> expand Job Cards and Timeline", "status", "doing", "done"),
            chg(f"{rid}:S8", "factory.step.start", f"{_label(8)} started: expand Job Cards and Timeline", "status", s8["status"], "doing")]


# ---------- Step 7: Feature Map and Architecture ----------
def _resolve_feature(cx, rid, ref, keymap):
    if ref in keymap:
        return keymap[ref]
    for l in _links(cx, rid, "feature"):
        if l["ref"] == ref or l["meta"].get("key") == ref:
            return l["ref"]
    raise OpError(f"feature \"{ref}\" not found (use a key or an F number)")


def _clear_features(cx, rid):
    ids = [l["ref"] for l in _links(cx, rid, "feature")]
    for fid in ids:                                              # detach the hierarchy first so the parent / child foreign key never blocks the delete
        cx.execute("UPDATE features SET parent_id=NULL WHERE id=?", (fid,))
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
        raise OpError("features must be a non-empty array")
    if _links(cx, rid, "feature"):
        if not o.get("replace"):
            raise OpError(f"{rid} already has a Feature Map; to redo it add replace=true (the old features are deleted)")
        gone = _clear_features(cx, rid)
        out.append(chg(rid, "factory.map.clear", f"cleared the old Feature Map ({len(gone)})"))
    live = {r[0] for r in cx.execute("SELECT id FROM cf_criteria WHERE req_id=? AND status<>'dropped'", (rid,))}
    spec_id = f"factory-{rid}" if cx.execute("SELECT 1 FROM specs WHERE id=?", (f"factory-{rid}",)).fetchone() else None
    keymap, covered = {}, set()
    for i, f in enumerate(feats, 1):
        need(f, "title")
        key = f.get("key") or f"f{i}"
        if key in keymap:
            raise OpError(f"duplicate feature key: {key}")
        refs = list(f.get("parents") or [])                      # legacy shape: the first parent is the hierarchy, the rest are dependencies
        parent = f.get("parent") if f.get("parent") else (refs.pop(0) if refs else None)
        needs = list(f.get("needs") or []) + refs
        parent = (keymap[parent] if parent in keymap else _resolve_existing(cx, parent)) if parent else None
        needs = [keymap[p] if p in keymap else _resolve_existing(cx, p) for p in needs]
        ac = list(f.get("ac") or [])
        bad = [a for a in ac if a not in live]
        if bad:
            raise OpError(f"feature \"{f['title']}\" refers to acceptance criteria that do not exist or were dropped: {', '.join(bad)}")
        fid = f.get("id") or (ops_feature.next_child_id(cx, parent) if parent else ops_feature.next_root_id(cx))
        out.append(ops_feature.add_feature(cx, ctx, fid, f["title"], f.get("summary"), f.get("status", "todo"), spec_id, parent, needs, (), created_by=rid))
        cx.execute("INSERT INTO cf_links(req_id, kind, ref, meta) VALUES (?,?,?,?)", (rid, "feature", fid, json.dumps({"key": key, "ac": ac}, ensure_ascii=False)))
        keymap[key] = fid
        covered.update(ac)
    miss = sorted(live - covered, key=common.natural)
    if miss:
        ctx["warnings"].append("these acceptance criteria are not covered by any feature: " + ", ".join(miss))
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.map.set", "req": rid, "features": keymap})
    return out


def _resolve_existing(cx, ref):
    if cx.execute("SELECT 1 FROM features WHERE id=?", (ref,)).fetchone():
        return ref
    raise OpError(f"upstream feature \"{ref}\" not found (declare it earlier in the features list, or use an existing F number)")


@op("factory.arch.set")
def arch_set(cx, o, ctx):
    need(o, "req", "nodes")
    rid = o["req"]
    out = _gate(cx, rid, 7)
    dg = o.get("diagram") or {}
    did = dg.get("id") or f"arch-{rid}"
    title = dg.get("title") or f"{rid} system architecture"
    old = cx.execute("SELECT 1 FROM arch_diagrams WHERE id=?", (did,)).fetchone()
    if old:
        if not o.get("replace"):
            raise OpError(f"diagram {did} already exists; to redraw it add replace=true")
        cx.execute("DELETE FROM arch_diagrams WHERE id=?", (did,))
        cx.execute("DELETE FROM cf_links WHERE req_id=? AND kind='diagram' AND ref=?", (rid, did))
        out.append(chg(did, "factory.arch.clear", f"cleared the old diagram {did}"))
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
    return out + [chg(did, "factory.arch.set", f"diagram {did}: {len(o['nodes'])} boxes, {len(o.get('edges') or [])} arrows")]


# ---------- Step 8: Job Cards and Timeline ----------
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
        raise OpError("cards must be a non-empty array")
    old = _links(cx, rid, "task")
    if old:
        if not o.get("replace"):
            raise OpError(f"{rid} already has Job Cards; to redo them add replace=true (only cards that have not started can be removed)")
        bad = [l["ref"] for l in old if cx.execute("SELECT status FROM tasks WHERE id=?", (l["ref"],)).fetchone()[0] not in ("backlog", "todo")]
        if bad:
            raise OpError("these tasks have started or finished and cannot be replaced: " + ", ".join(bad))
        for l in old:
            cx.execute("DELETE FROM tasks WHERE id=?", (l["ref"],))
        cx.execute("DELETE FROM cf_links WHERE req_id=? AND kind='task'", (rid,))
        out.append(chg(rid, "factory.jobs.clear", f"cleared the old Job Cards ({len(old)})"))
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
            raise OpError(f"duplicate card key: {key}")
        after = []
        for a in c.get("after") or []:
            if a in keymap:
                after.append(keymap[a])
            elif cx.execute("SELECT 1 FROM tasks WHERE id=?", (a,)).fetchone():
                after.append(a)
            else:
                raise OpError(f"the prerequisite \"{a}\" of card \"{c['title']}\" does not exist (prerequisite cards must come first)")
        ac = list(c.get("ac") or [])
        bad = [a for a in ac if a not in live]
        if bad:
            raise OpError(f"card \"{c['title']}\" refers to acceptance criteria that do not exist or were dropped: {', '.join(bad)}")
        wd = max(1, int(c.get("workdays", 2)))
        if c.get("start_date"):
            sd = common.parse_date(c["start_date"])
        else:
            prev_end = [common.parse_date(ends[a]) for a in after if a in ends]
            sd = _next_workday(add_workdays(max(prev_end), 1, hol), hol) if prev_end else base
        ed = common.parse_date(c["end_date"]) if c.get("end_date") else add_workdays(sd, wd - 1, hol)
        stage = STAGE_ALIAS.get(str(c.get("stage", "build")).lower(), c.get("stage", "Build"))
        note = c.get("note") or ""
        if ac:
            note = (note + "; " if note else "") + "covers acceptance criteria " + ", ".join(ac)
        tid = ops_task._next_task_id(cx)
        out += ops_task.task_add(cx, {"id": tid, "title": c["title"], "stage": stage, "status": c.get("status", "todo" if not after else "backlog"),
                                      "owner": c.get("owner"), "skill": c.get("skill"), "spec_id": spec_id, "start_date": sd.isoformat(),
                                      "end_date": ed.isoformat(), "note": note or None, "after": after}, ctx)
        for fr in c.get("features") or []:
            if fr not in fmap:
                raise OpError(f"the feature \"{fr}\" of card \"{c['title']}\" does not exist")
            cx.execute("INSERT OR IGNORE INTO feature_tasks(feature_id, task_id) VALUES (?,?)", (fmap[fr], tid))
        cx.execute("INSERT INTO cf_links(req_id, kind, ref, meta) VALUES (?,?,?,?)",
                   (rid, "task", tid, json.dumps({"key": key, "ac": ac, "workdays": wd}, ensure_ascii=False)))
        keymap[key] = tid
        ends[tid] = ed.isoformat()
    _touch(cx, rid)
    ctx["outputs"].append({"op": "factory.jobs.set", "req": rid, "cards": keymap})
    return out
