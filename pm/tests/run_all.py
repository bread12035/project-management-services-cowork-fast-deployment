#!/usr/bin/env python3
"""run_all.py: acceptance tests. Every test runs on a temporary copy of the project (env PM_ROOT), so the real project_A.db is never touched.

  python pm/tests/run_all.py            everything
  python pm/tests/run_all.py -k handoff only tests whose name contains "handoff"
Standard library only; CLIs are called as subprocesses, the way a user really works. The browser test needs playwright and is skipped without it.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
SK = "pm/skills"
CLI = {"crud": f"{SK}/pm-crud/scripts/crud.py", "feature": f"{SK}/pm-feature/scripts/feature.py", "request": f"{SK}/pm-request/scripts/request.py",
       "spec": f"{SK}/pm-spec/scripts/spec.py", "arch": f"{SK}/pm-arch/scripts/arch.py",
       "report": f"{SK}/pm-report/scripts/report.py", "view": f"{SK}/pm-view/scripts/build_view.py", "init": f"{SK}/pm-db/scripts/init_db.py",
       "ho": f"{SK}/pm-handoff/scripts/handoff.py", "hash": f"{SK}/pm-handoff/scripts/hash.py"}
TMP = []


def fresh():
    d = Path(tempfile.mkdtemp(prefix="pmtest-"))
    TMP.append(d)
    shutil.copytree(REPO, d / "r", ignore=shutil.ignore_patterns(".git", "backups", "dist", "__pycache__"))
    root = d / "r"
    (root / "project_A.db").unlink(missing_ok=True)
    run("init", root, "--sample")
    return root


def run(name, root, *args, stdin=None, today="2026-12-07"):
    env = dict(os.environ, PM_ROOT=str(root), PM_TODAY=today, PYTHONIOENCODING="utf-8")
    p = subprocess.run([PY, str(root / CLI[name]), *args], input=stdin, capture_output=True, text=True, env=env, cwd=root)
    return p.returncode, p.stdout, p.stderr


def j(name, root, *args, stdin=None, today="2026-12-07"):
    rc, out, err = run(name, root, *args, stdin=stdin, today=today)
    try:
        return rc, json.loads(out)
    except ValueError:
        raise AssertionError(f"{name} {args} did not print JSON (rc={rc}): {out[:300]} {err[:300]}")


def batch(ops, bid="B-test-0001", **kw):
    return json.dumps({"format": "pm-changes/1", "batch_id": bid, "ops": ops, **kw}, ensure_ascii=False)


def tasks(root):
    return {t["id"]: t for t in j("crud", root, "list", "--json")[1]}


def data(root):
    """The full data of the view (build_view.py --data, read-only)."""
    return j("view", root, "--data")[1]


def rev(root):
    return j("crud", root, "snapshot", "--json")[1]["rev"]


def apply(root, ops, bid=None, **kw):
    return j("crud", root, "apply-batch", stdin=batch(ops, bid or "B-t-" + str(abs(hash(json.dumps(ops))))[:8], **kw))


def feats(root):
    return {f["id"]: f for f in data(root)["features"]["nodes"]}


def eq(a, b, msg=""):
    assert a == b, f"{msg} expected {b!r}, got {a!r}"


def ok(c, msg):
    assert c, msg


# ================= T1-T8: core =================
def test_t1_sample_loaded():
    r = fresh()
    t = tasks(r)
    eq(len(t), 10, "task count")
    eq(rev(r), 0, "rev")
    eq(t["T-105"]["end_date"], "2026-12-17")


def test_t2_report_numbers():
    r = fresh()
    run("report", r)
    d = json.loads((r / "dist" / "report.json").read_text(encoding="utf-8"))
    eq(d["kpi"]["completion"], 36, "completion")
    eq(d["kpi"]["risks"], 2, "risk count")
    ok(any(x["rule"] == "approval_pending" for x in d["risks"]), "needs the approval-pending risk")
    ok(any(x["rule"] == "same_spec" for x in d["risks"]), "needs the same-spec risk")
    ok(any("blocked" in x["text"] for x in d["reminders"]), "blocked features show up as reminders, not risks")


def test_t3_dry_run_no_write():
    r = fresh()
    rc, res = j("crud", r, "apply-batch", "--dry-run", stdin=batch([{"op": "task.set", "id": "T-106", "status": "doing"}]))
    eq(rc, 0)
    eq(rev(r), 0, "dry-run must not change rev")
    eq(tasks(r)["T-106"]["status"], "todo")


def test_t4_shift_cascade():
    r = fresh()
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "task.shift", "id": "T-105", "days": 3}]))
    eq(rc, 0)
    t = tasks(r)
    eq(t["T-105"]["end_date"], "2026-12-22")
    casc = {c if isinstance(c, str) else c.get("id") for c in res.get("cascaded", [])}
    ok({"T-108", "T-109", "T-110"} <= casc, f"cascade should include T-108/109/110: {casc}")
    ok("T-106" not in casc and "T-107" not in casc, "T-106 / T-107 are not affected")
    eq(rev(r), 1)


def test_t5_idempotent():
    r = fresh()
    b = batch([{"op": "task.set", "id": "T-106", "status": "doing"}])
    j("crud", r, "apply-batch", stdin=b)
    rc, res = j("crud", r, "apply-batch", stdin=b)
    eq(res["status"], "already_applied")
    eq(rev(r), 1)


def test_t6_atomic():
    r = fresh()
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "task.set", "id": "T-106", "status": "doing"},
                                                      {"op": "task.set", "id": "T-999", "status": "done"}]))
    eq(rc, 1)
    ok(res["ok"] is False, "should fail")
    ok("2" in json.dumps(res["errors"], ensure_ascii=False), "the error names operation 2")
    eq(tasks(r)["T-106"]["status"], "todo", "nothing may be written")
    eq(rev(r), 0)


def test_t7_conflict_modes():
    r = fresh()
    op = {"op": "task.set", "id": "T-106", "status": "doing", "expect": {"status": "backlog"}}
    rc, res = j("crud", r, "apply-batch", stdin=batch([op, {"op": "task.set", "id": "T-107", "pct": 5}], bid="B-c1"))
    eq(rc, 0)
    eq(len(res["skipped"]), 1, "the conflicting op is skipped")
    ok(res.get("retry"), "retry is attached")
    eq(tasks(r)["T-106"]["status"], "todo")
    eq(tasks(r)["T-107"]["pct"], 5, "the other op still applies")
    rc, res = j("crud", r, "apply-batch", "--on-conflict", "abort", stdin=batch([op], bid="B-c2"))
    eq(rc, 1, "abort fails the whole batch")
    rc, res = j("crud", r, "apply-batch", "--on-conflict", "warn", stdin=batch([op], bid="B-c3"))
    eq(tasks(r)["T-106"]["status"], "doing", "warn still applies")
    ok(res["warnings"], "warn carries a warning")


def test_t8_noop_keeps_rev():
    r = fresh()
    j("crud", r, "apply-batch", stdin=batch([{"op": "task.set", "id": "T-106", "status": "todo"}]))
    eq(rev(r), 0, "rev stays when nothing really changed")


def test_t8b_batch_options_in_json():
    r = fresh()
    op = {"op": "task.set", "id": "T-106", "status": "doing", "expect": {"status": "backlog"}}
    rc, res = j("crud", r, "apply-batch", stdin=batch([op], on_conflict="abort"))
    eq(rc, 1, "on_conflict inside the JSON takes effect")


def test_t8c_board_drag_ops():
    """A board drag-and-drop arrives as task.set with expect: apply it, then a stale one is skipped."""
    r = fresh()
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "task.set", "id": "T-104", "status": "review", "expect": {"status": "doing"}}], bid="B-d1"))
    eq(rc, 0)
    eq(tasks(r)["T-104"]["status"], "review")
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "task.set", "id": "T-104", "status": "done", "expect": {"status": "doing"}}], bid="B-d2"))
    eq(len(res["skipped"]), 1, "a drag made from an older snapshot is skipped")
    eq(tasks(r)["T-104"]["status"], "review")


# ================= T14: text shortcuts =================
def test_t14_parse():
    r = fresh()
    rc, res = j("crud", r, "parse", "T-105 delay 3 days\nT-106 -> doing\nT-108 after T-105\nF1-3 needs F2-1\ngibberish line")
    eq(len(res["ops"]), 4)
    eq(len(res["unparsed"]), 1, "unparsable lines are listed")
    eq(res["ops"][0], {"op": "task.shift", "id": "T-105", "days": 3})
    eq(res["ops"][3], {"op": "feature.dep.add", "feature": "F1-3", "after": "F2-1"})
    rc, res = j("crud", r, "parse", "new request: Audit log; feature=F1\nreview REQ-1\naccept finding 3")
    eq([o["op"] for o in res["ops"]], ["request.start", "request.review", "finding.set"])


# ================= T15-T20: Feature Map =================
def test_t15_feature_map_rollup():
    r = fresh()
    d = data(r)["features"]
    f = {x["id"]: x for x in d["nodes"]}
    eq(len(f), 11)
    ok("F1-3" in d["blocked"] and f["F1-3"]["blocked_by"], "F1-3 is blocked by unfinished prerequisites")
    ok(f["F1-1"]["progress"] == 100 and f["F1-1"]["layer"] == 0, "F1-1 done and in the first layer")
    ok(f["F1-3"]["layer"] > f["F1-1"]["layer"], "a feature sits after the features it needs")
    ok(f["F1"]["n_tasks"] >= 1 and 0 < f["F1"]["progress"] < 100, "a parent rolls up from its tasks")
    ok(set(d["order"]) == set(f), "the build order lists every feature")


def test_t16_feature_cycle_rejected():
    r = fresh()
    rc, res = apply(r, [{"op": "feature.dep.add", "feature": "F1-1", "after": "F1-3"}])
    eq(rc, 1)
    ok("cycle" in json.dumps(res).lower(), "should say the dependency forms a cycle")
    rc, res = apply(r, [{"op": "feature.set", "id": "F1", "parent_id": "F1-3"}])
    eq(rc, 1, "a feature cannot move under its own descendant")


def test_t17_feature_ops():
    r = fresh()
    before = set(feats(r))
    rc, res = apply(r, [{"op": "feature.add", "title": "Audit trail", "parent": "F1", "depends": ["F1-1"], "tasks": ["T-110"]}], bid="B-f1")
    eq(rc, 0, json.dumps(res))
    nf = sorted(set(feats(r)) - before)
    eq(len(nf), 1, "one new feature")
    fid = nf[0]
    ok(fid.startswith("F1-"), f"child id {fid}")
    eq(feats(r)[fid]["task_ids"], ["T-110"])
    rc, res = apply(r, [{"op": "feature.remove", "id": fid}], bid="B-f2")
    eq(rc, 1, "removing needs confirm")
    rc, res = apply(r, [{"op": "feature.remove", "id": "F1-1", "confirm": True}], bid="B-f3")
    eq(rc, 1, "removing a feature that others need is refused")
    rc, res = apply(r, [{"op": "feature.remove", "id": fid, "confirm": True}], bid="B-f4")
    eq(rc, 0)
    ok(fid not in feats(r), "removed")
    rc, out, err = run("feature", r, "show")
    eq(rc, 0, err)
    ok("F1-3" in out, "feature.py show prints the outline")


# ================= T18-T22: Request & Design =================
URD = "Audit URD\n\nR1. Every order change is logged.\nR2. Logs are kept 90 days.\n"


def _start_request(r):
    rc, res = j("request", r, "start", "--title", "Audit log", "--feature", "F1")
    eq(rc, 0, json.dumps(res))
    rid = [x for x in data(r)["requests"]["detail"] if x not in ("REQ-1", "REQ-2")][0]
    return rid


def test_t18_request_flow_and_traceability():
    r = fresh()
    rid = _start_request(r)
    eq(rc_of(j("request", r, "add-source", rid, "--kind", "urd", "--title", "Audit URD v1", stdin=URD)), 0)
    eq(rc_of(j("request", r, "ask", rid, "--question", "How long are logs kept?", "--option", "30 days", "--option", "90 days")), 0)
    eq(rc_of(j("request", r, "answer", rid, "1", "--text", "90 days")), 0)
    eq(rc_of(j("request", r, "item", rid, "--kind", "decision", "--text", "Keep logs 90 days", "--from-seq", "1")), 0)
    eq(rc_of(j("request", r, "write-spec", rid, stdin="## Requirements\n- Every order change is logged. [URD-1 R1]\n- Logs are kept 90 days. [URD-1 R2, Q1]\n")), 0)
    base = r / "specs" / "requests" / rid
    spec = (base / "spec.md").read_text(encoding="utf-8")
    ok("Traceability" in spec and "URD-1" in spec and "backup/urd-1.md" in spec, "spec.md carries the traceability block")
    ok("Keep logs 90 days" in spec and "90 days" in spec, "decisions and answers are listed")
    ok((base / "backup" / "urd-1.md").read_text(encoding="utf-8").count("R2. Logs are kept 90 days.") == 1, "the URD is backed up unchanged")
    ok("How long are logs kept?" in (base / "backup" / "grill.md").read_text(encoding="utf-8"), "the Q&A is backed up")
    det = data(r)["requests"]["detail"][rid]
    eq(det["sources"][0]["label"], "URD-1")
    eq(det["spec"]["version"], 1)


def rc_of(res):
    return res[0]


def test_t19_spec_hand_edit_guard():
    r = fresh()
    sp = r / "specs" / "requests" / "REQ-1" / "spec.md"
    sp.write_text(sp.read_text(encoding="utf-8") + "\nhand edited line\n", encoding="utf-8")
    rc, res = j("request", r, "write-spec", "REQ-1", stdin="## Requirements\n- A changed requirement. [URD-1 R2]\n")
    eq(rc, 0, json.dumps(res))
    ok("hand edited line" in sp.read_text(encoding="utf-8"), "a hand-edited spec.md is never overwritten")
    ok((sp.parent / "spec.md.new").exists(), "the new text goes to spec.md.new")


def test_t20_review_flow():
    r = fresh()
    rc, res = j("request", r, "review", "REQ-2")
    eq(rc, 1, "review needs a spec")
    rc, res = j("request", r, "review", "REQ-1")
    eq(rc, 0, json.dumps(res))
    ok(any(t.get("skill") == "elephant-goldfish-doc-reviewer" for t in res.get("agent_todo", [])), "agent_todo names the review skill")
    review = {"verdict": "revise", "summary": "Needs one more rule.", "report": "Details.",
              "findings": [{"severity": "major", "section": "Requirements", "finding": "Retention is missing.", "suggestion": "Add 90 days."}]}
    rc, res = j("request", r, "review-add", "REQ-1", "--file", _write(r, "rv.json", json.dumps(review)))
    eq(rc, 0, json.dumps(res))
    rvs = data(r)["requests"]["detail"]["REQ-1"]["reviews"]
    done = [x for x in rvs if x["status"] == "done"][0]
    ok((r / done["report_path"]).exists(), "the review report file is written")
    ok("Retention is missing." in (r / done["report_path"]).read_text(encoding="utf-8"), "the report lists the findings")
    fid = done["findings"][0]["id"]
    rc, res = apply(r, [{"op": "finding.set", "id": fid, "status": "accepted"}], bid="B-fd1")
    eq(rc, 0)
    ok(res.get("agent_todo"), "an accepted finding leaves work for the agent")
    rc, res = apply(r, [{"op": "finding.set", "id": fid, "status": "bogus"}], bid="B-fd2")
    eq(rc, 1, "bad finding status")


def _write(root, name, text):
    p = root / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_t21_proposals_finish_adds_features():
    r = fresh()
    det = data(r)["requests"]["detail"]["REQ-1"]
    tmp = det["proposals"][0]["temp_id"]
    before = set(feats(r))
    rc, res = apply(r, [{"op": "request.proposal", "request": "REQ-1", "temp_id": tmp, "decision": "accept"}], bid="B-p1")
    eq(rc, 0)
    rc, res = apply(r, [{"op": "request.finish", "request": "REQ-1"}], bid="B-p2")
    eq(rc, 0, json.dumps(res))
    after = feats(r)
    ok(tmp in after and tmp not in before, "the accepted proposal becomes a feature")
    eq(after[tmp]["status"], "draft")
    eq(after[tmp]["request_id"], "REQ-1")
    eq(data(r)["requests"]["detail"]["REQ-1"]["status"], "done")


def test_t22_request_skills_and_design():
    r = fresh()
    eq(data(r)["requests"]["default_skills"], {"clarify": "grill-me", "design": "plan-system-design", "review": "elephant-goldfish-doc-reviewer"})
    rc, res = apply(r, [{"op": "request.skill", "request": "REQ-1", "role": "design", "skill": "ryan-coding-skills"}], bid="B-s1")
    eq(rc, 0)
    eq(data(r)["requests"]["detail"]["REQ-1"]["skills"]["design"], "ryan-coding-skills")
    rc, res = apply(r, [{"op": "request.design", "request": "REQ-1"}], bid="B-s2")
    eq(rc, 0)
    ok(any(t.get("op") == "request.design" for t in res.get("agent_todo", [])), "design is an R op")
    eq(rev(r), 1, "the skill choice is the only db change")


# ================= T23: specs =================
def test_t23_spec_sync_hash():
    r = fresh()
    sp = r / "specs" / "openspec" / "notify-api" / "spec.md"
    sp.write_text(sp.read_text(encoding="utf-8") + "\nOne more requirement\n", encoding="utf-8")
    rc, res = j("spec", r, "sync")
    eq(rc, 0)
    row = [s for s in data(r)["specs"] if s["id"] == "notify-api"][0]
    eq(row["version"], 2, "content changed: version +1")
    rc, out, _ = run("hash", r, str(sp))
    ok(row["hash"] in out, "the db hash equals hash.py")


# ================= T24-T26: architecture =================
def test_t24_infra_sync_apply_stale():
    r = fresh()
    rc, res = j("arch", r, "infra-sync", "arch/reference/infra-catalog-next.json")
    eq(rc, 0)
    pend = [u for u in data(r)["arch"]["infra_updates"] if u["status"] == "pending"]
    ok(len(pend) >= 3, f"after sync there are pending updates (2 existing + new): {len(pend)}")
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "infra.apply"}]))
    eq(rc, 0)
    after = data(r)["arch"]
    ok(not [u for u in after["infra_updates"] if u["status"] == "pending"], "nothing pending after apply")
    stale = [a for d in after["diagrams"] for a in d["assessments"] if a["stale"]]
    ok(len(stale) >= 1, "assessments citing the component become stale")
    ok(len(j("arch", r, "stale")[1]) >= 1, "arch.py stale lists what to reassess")


def test_t25_infra_sync_idempotent():
    r = fresh()
    j("arch", r, "infra-sync", "arch/reference/infra-catalog-next.json")
    j("arch", r, "infra-sync", "arch/reference/infra-catalog-next.json")
    pend = [u for u in data(r)["arch"]["infra_updates"] if u["status"] == "pending"]
    ids = [(u["component_id"], u["new_version"]) for u in pend]
    eq(len(ids), len(set(ids)), "syncing twice must not duplicate pending updates")


def test_t26_assess_replaces():
    r = fresh()
    op = {"op": "arch.assess", "feature": "F1-3", "diagram": "arch-f1", "verdict": "adjust", "rationale": "test"}
    j("crud", r, "apply-batch", stdin=batch([op]))
    a = [x for x in data(r)["arch"]["diagrams"] if x["id"] == "arch-f1"][0]["assessments"]
    eq(len([x for x in a if x["feature_id"] == "F1-3"]), 1, "one assessment per feature and diagram")


def test_t27_arch_skill_selection():
    r = fresh()
    A = data(r)["arch"]
    eq([a["name"] for a in A["drawing_skills"] if a["selected"]], ["diagram-design"])
    eq([a["name"] for a in A["design_skills"] if a["selected"]], ["plan-system-design"])
    other = [a for a in A["drawing_skills"] if not a["selected"]][0]
    rc, res = apply(r, [{"op": "asset.select", "id": other["id"], "kind": "drawing_skill"}], bid="B-a1")
    eq(rc, 0, json.dumps(res))
    A = data(r)["arch"]
    eq([a["name"] for a in A["drawing_skills"] if a["selected"]], [other["name"]], "only one drawing skill is selected")
    rc, res = apply(r, [{"op": "arch.design"}, {"op": "arch.redraw", "diagram": "arch-f1"}], bid="B-a2")
    eq(rc, 0, json.dumps(res))
    todo = {t["op"]: t for t in res.get("agent_todo", [])}
    eq(todo["arch.design"]["skill"], "plan-system-design")
    eq(todo["arch.redraw"]["skill"], other["name"], "redraw uses the selected drawing skill")


# ================= T31: the view =================
def test_t31_view_builds_and_parses():
    r = fresh()
    rc, out, err = run("view", r)
    eq(rc, 0, err)
    html = (r / "dist" / "view.html").read_text(encoding="utf-8")
    m = re.search(r'<script id="pm-data" type="application/json">(.*?)</script>', html, re.S)
    ok(m, "pm-data not found")
    d = json.loads(m.group(1).replace("<\\/", "</"))
    eq(d["rev"], 0)
    eq(len(d["tasks"]), 10)
    for key in ("features", "requests", "arch", "handoff", "report"):
        ok(key in d, f"pm-data has {key}")
    ok("dream" not in d and "dag" not in d and "sdd" not in d, "removed sections are gone from the data")
    ok("<title>" in html and "alert(" not in html, "has a title and no alert")
    eq(html.count("</script>"), 3, "number of script blocks (data, basket, app)")
    ok("Request &amp; Design" in html or "Request & Design" in html, "page names are English")


def test_t31b_js_syntax():
    node = shutil.which("node")
    if not node:
        print("   (skipped: no node)")
        return
    for f in (REPO / SK / "pm-basket/assets/basket.js", REPO / SK / "pm-view/assets/app.js"):
        p = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
        eq(p.returncode, 0, f"{f.name} syntax: {p.stderr[:200]}")


def test_t31c_basket_merge_rules():
    node = shutil.which("node")
    if not node:
        print("   (skipped: no node)")
        return
    code = r"""
global.window = global; const fs = require('fs'); eval(fs.readFileSync(process.argv[1], 'utf8'));
const B = new PMBasket({db_name: 'x', rev: 3, applied_batches: []});
B.clear();
B.addOp({op:'task.set', id:'T-1', status:'doing', expect:{status:'todo'}}, 'a');
B.addOp({op:'task.set', id:'T-1', pct:10, expect:{pct:0, status:'doing'}}, 'b');
B.addOp({op:'task.shift', id:'T-2', days:2}, 'c'); B.addOp({op:'task.shift', id:'T-2', days:-2}, 'd');
B.addOp({op:'dep.add', task:'T-3', after:'T-1'}, 'e'); const r = B.addOp({op:'dep.remove', task:'T-3', after:'T-1'}, 'f');
B.addOp({op:'feature.dep.add', feature:'F1', after:'F2'}, 'g'); const r2 = B.addOp({op:'feature.dep.remove', feature:'F1', after:'F2'}, 'h');
B.addOp({op:'asset.select', id:4, kind:'drawing_skill'}, 'i'); B.addOp({op:'asset.select', id:5, kind:'drawing_skill'}, 'j');
B.addOp({op:'finding.set', id:1, status:'accepted', expect:{status:'open'}}, 'k'); B.addOp({op:'finding.set', id:1, status:'rejected'}, 'l');
const b = B.batch(); const id1 = b.batch_id;
const sel = b.ops.filter(o => o.op === 'asset.select'), fnd = b.ops.filter(o => o.op === 'finding.set');
console.log(JSON.stringify({n: B.count(), r, r2, exp: b.ops[0].expect, base: b.base_rev, same: B.batch().batch_id === id1, label: '_label' in b.ops[0],
  sel: sel.length, selId: sel[0] && sel[0].id, fnd: fnd.length, fndSt: fnd[0] && fnd[0].status, fndExp: fnd[0] && fnd[0].expect}));
"""
    p = subprocess.run([node, "-e", code, str(REPO / SK / "pm-basket/assets/basket.js")], capture_output=True, text=True)
    eq(p.returncode, 0, p.stderr[:300])
    d = json.loads(p.stdout.strip().splitlines()[-1])
    eq(d["n"], 3, "after merging and cancelling: task.set, one asset.select, one finding.set")
    eq(d["r"], "cancelled")
    eq(d["r2"], "cancelled")
    eq(d["exp"], {"status": "todo", "pct": 0}, "expect keeps the earliest seen value")
    eq(d["base"], 3)
    ok(d["same"] and not d["label"], "batch_id is fixed and the output has no _label")
    eq((d["sel"], d["selId"]), (1, 5), "the later drawing-skill choice replaces the earlier one")
    eq((d["fnd"], d["fndSt"], d["fndExp"]), (1, "rejected", {"status": "open"}), "finding.set merges and keeps the earliest expect")


# ================= T32-T40: handoff =================
def _code_side(tmp_parent):
    code = Path(tmp_parent) / "code"
    (code / "pm/skills/pm-handoff/scripts").mkdir(parents=True)
    for f in ("hash.py", "handoff.py"):
        shutil.copy(REPO / SK / "pm-handoff/scripts" / f, code / "pm/skills/pm-handoff/scripts" / f)
    (code / "handoff").mkdir()
    (code / "handoff/config.json").write_text(json.dumps({"side": "code", "stream": "order-notify", "spec_dir": "specs/openspec"}), encoding="utf-8")
    return code


def _commit(root, task="T-105", extra=()):
    j("crud", root, "export-items", "--to", "code", "--task", task, "--kinds", "spec,features,tasks,decisions", "--out", str(root / "items.json"))
    rc, out, err = run("ho", root, "commit", "--items", str(root / "items.json"), "--to", "code", "--message", "handoff test", *extra)
    return rc, out, err


def test_t32_handoff_self_contained():
    import ast
    std = set(sys.stdlib_module_names)
    for f in ("handoff.py", "hash.py"):
        tree = ast.parse((REPO / SK / "pm-handoff/scripts" / f).read_text(encoding="utf-8"))
        mods = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                mods |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module:
                mods.add(n.module.split(".")[0])
        ok(mods <= std, f"{f} may import only the standard library: {sorted(mods - std)}")
        ok("sqlite3" not in mods, f"{f} must not read the db")


def test_t33_roundtrip():
    r = fresh()
    code = _code_side(r.parent)
    rc, pkt, _ = _commit(r)
    eq(rc, 0)
    ho = lambda *a, stdin=None: subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), *a], input=stdin, capture_output=True, text=True)
    p = ho("apply", stdin=pkt)
    eq(p.returncode, 0, p.stdout + p.stderr)
    ok((code / "specs/openspec/notify-api/spec.md").exists(), "the spec is written on the code side")
    eq(json.loads(ho("apply", stdin=pkt).stdout)["code"], "already_applied")
    p = ho("make-report", "--reply-to", "HO-0001", "--status", "applied", "--progress", "T-105=100:review", "--notes", "done")
    eq(p.returncode, 0, p.stdout + p.stderr)
    rc, out, err = run("ho", r, "apply", stdin=p.stdout)
    res = json.loads(out)
    eq(rc, 0, out + err)
    eq(res["ahead"], 0, "ahead returns to 0 after the report")
    ok(res["suggested_changes"]["ops"][0]["id"] == "T-105", "suggested pm-changes are attached")
    rem = json.loads((r / "handoff/remotes.json").read_text(encoding="utf-8"))["code"]
    eq(rem["acked"], rem["head"])


def test_t34_tamper_detected():
    r = fresh()
    code = _code_side(r.parent)
    rc, pkt, _ = _commit(r)
    bad = pkt.replace("handoff test", "tampered text", 1)
    p = subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), "apply"], input=bad, capture_output=True, text=True)
    eq(p.returncode, 1)
    eq(json.loads(p.stdout)["code"], "bad_body_hash")
    ok(not (code / "specs").exists(), "a failed verification writes nothing")


def test_t35_truncated_packet():
    r = fresh()
    code = _code_side(r.parent)
    rc, pkt, _ = _commit(r)
    p = subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), "apply"], input=pkt[: len(pkt) // 2], capture_output=True, text=True)
    eq(p.returncode, 1)
    eq(json.loads(p.stdout)["code"], "unparsable")


def test_t36_ahead_blocks_without_stack():
    r = fresh()
    _commit(r)
    rc, out, err = _commit(r)
    eq(rc, 1)
    ok("ahead_unacked" in out, "by default a second send is refused while the first is unconfirmed")
    rc, out, err = _commit(r, extra=("--stack",))
    eq(rc, 0, out + err)


def test_t37_missing_parent():
    r = fresh()
    code = _code_side(r.parent)
    _commit(r)
    rc, pkt2, err = _commit(r, extra=("--stack",))
    p = subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), "apply"], input=pkt2, capture_output=True, text=True)
    eq(p.returncode, 1)
    eq(json.loads(p.stdout)["code"], "missing_parent")


def test_t38_base_mismatch():
    r = fresh()
    code = _code_side(r.parent)
    rc, pkt, _ = _commit(r)
    ho = lambda *a, stdin=None: subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), *a], input=stdin, capture_output=True, text=True)
    eq(ho("apply", stdin=pkt).returncode, 0)
    (code / "specs/openspec/notify-api/spec.md").write_text("The other side changed this\n", encoding="utf-8")
    rep = ho("make-report", "--reply-to", "HO-0001", "--status", "applied").stdout
    eq(run("ho", r, "apply", stdin=rep)[0], 0)
    sp = r / "specs/openspec/notify-api/spec.md"
    sp.write_text(sp.read_text(encoding="utf-8") + "\nI changed a little more\n", encoding="utf-8")
    rc, pkt2, err = _commit(r)
    eq(rc, 0, err)
    p = ho("apply", stdin=pkt2)
    eq(p.returncode, 1)
    eq(json.loads(p.stdout)["code"], "base_mismatch", "a spec changed by the other side is never overwritten")


def test_t39_wrong_recipient():
    r = fresh()
    code = _code_side(r.parent)
    (code / "handoff/config.json").write_text(json.dumps({"side": "someone", "stream": "order-notify"}), encoding="utf-8")
    rc, pkt, _ = _commit(r)
    p = subprocess.run([PY, str(code / CLI["ho"]), "--root", str(code), "apply"], input=pkt, capture_output=True, text=True)
    eq(json.loads(p.stdout)["code"], "wrong_recipient")


def test_t39b_feature_handoff_items():
    r = fresh()
    rc, res = j("crud", r, "export-items", "--to", "code", "--feature", "F1-3", "--kinds", "spec,features,tasks,decisions,review", "--out", str(r / "fi.json"))
    eq(rc, 0, json.dumps(res))
    kinds = {i["kind"] for i in json.loads((r / "fi.json").read_text(encoding="utf-8"))["items"]}
    ok({"features", "tasks"} <= kinds, f"a feature handoff carries its map slice and tasks: {kinds}")
    ok("dag" not in kinds, "no dag kind any more")


def test_t40_bundle_and_hash_stable():
    r = fresh()
    rc, out, err = run("ho", r, "bundle")
    eq(rc, 0, err)
    ok("=== FILE: pm/skills/pm-handoff/scripts/handoff.py ===" in out and '"side": "code"' in out, "bundle content")
    a = run("hash", r, "specs/openspec/notify-api/spec.md")[1]
    p = r / "specs/openspec/notify-api/spec.md"
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
    b = run("hash", r, "specs/openspec/notify-api/spec.md")[1]
    eq(a, b, "line endings (LF / CRLF) do not change the hash")


# ================= T41-T43, T45: static checks =================
def test_t41_only_ops_write_db():
    allowed = re.compile(r"(^|/)(ops[^/]*\.py|init_db\.py|sample\.py|tests/.*)$")
    bad = []
    for f in (REPO / "pm").rglob("*.py"):
        rel = f.relative_to(REPO).as_posix()
        if allowed.search(rel):
            continue
        s = f.read_text(encoding="utf-8")
        for m in re.finditer(r"\b(INSERT\s+(OR\s+\w+\s+)?INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|executescript)\b", s):
            line = s[: m.start()].count("\n") + 1
            bad.append(f"{rel}:{line}")
    ok(not bad, "only ops*.py / init_db.py / sample.py / tests may write the database: " + ", ".join(bad))


def test_t42_skills_have_frontmatter():
    names = []
    for f in sorted((REPO / SK).glob("*/SKILL.md")):
        s = f.read_text(encoding="utf-8")
        m = re.match(r"---\nname: (\S+)\ndescription: (.+)\n---\n", s)
        ok(m, f"{f.parent.name} lacks frontmatter")
        eq(m.group(1), f.parent.name)
        ok(len(m.group(2)) > 30, "description should say when to use the skill")
        ok(s.count("\n") <= 150, f"{f.parent.name} is over 150 lines")
        names.append(m.group(1))
    eq(sorted(names), sorted(["pm-arch", "pm-basket", "pm-crud", "pm-db", "pm-feature", "pm-handoff", "pm-report", "pm-request", "pm-spec", "pm-view"]), "skill set")


def test_t43_committed_db_is_clean():
    import sqlite3
    cx = sqlite3.connect(f"file:{REPO / 'project_A.db'}?mode=ro", uri=True)
    try:
        rv = cx.execute("SELECT value FROM meta WHERE key='rev'").fetchone()
        eq(int(rv[0]), 0, "the sample db in version control should be rev 0 (clean)")
        sv = cx.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        eq(int(sv[0]), 3, "schema version")
    finally:
        cx.close()


def test_t45_english_only_and_no_removed_features():
    cjk = re.compile("[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
    bad = []
    for f in REPO.rglob("*"):
        rel = f.relative_to(REPO).as_posix()
        if not f.is_file() or rel.startswith((".git/", "backups/")) or "__pycache__" in rel or f.suffix in (".db", ".png", ".gif"):
            continue
        try:
            s = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if cjk.search(s):
            bad.append(rel)
    ok(not bad, "everything shipped in the repo should be English: " + ", ".join(bad[:8]))
    for gone in ("pm-dream", "pm-dag", "pm-sdd"):
        ok(not (REPO / SK / gone).exists(), f"{gone} was removed")
    for gone in ("dreaming", "domain"):
        ok(not (REPO / gone).exists(), f"{gone}/ was removed")
    js = (REPO / SK / "pm-view/assets/app.js").read_text(encoding="utf-8")
    ok(not re.search(r"dreaming|Dreaming", js), "the view no longer has a Dreaming page")


# ================= T44: view layout rules =================
def test_t44_view_layout_rules():
    css = (REPO / SK / "pm-view/assets/style.css").read_text(encoding="utf-8")
    js = (REPO / SK / "pm-view/assets/app.js").read_text(encoding="utf-8")
    shell = (REPO / SK / "pm-view/assets/shell.html").read_text(encoding="utf-8")
    ok("@import" not in css and "http://" not in css and "https://" not in css and "url(" not in css, "no external fonts or resources")
    ok("<link" not in shell and "src=" not in shell, "the shell has no external link / src")
    root = re.search(r":root\s*\{(.*?)\}", css, re.S).group(1)
    for tok, val in (("--bg", "#FAF9F5"), ("--panel", "#F5F3EC"), ("--text", "#141413"), ("--accent", "#B5502F"), ("--border", "#E4E0D4"), ("--ok", "#2F7D57")):
        ok(re.search(rf"{tok}:\s*{val}", root, re.I), f"token {tok} should be {val}")
    a, b = css.index("PALETTE-CLASSES START"), css.index("PALETTE-CLASSES END")
    outside = css[:css.index(":root")] + css[css.index("}", css.index(":root")):a] + css[b:]
    ok(not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", outside), "color codes only in :root and the PALETTE block")
    ok(not re.search(r"(?<![.\w])(alert|prompt|confirm)\(", js), "app.js must not use alert/prompt/confirm")
    ok("prefers-reduced-motion" in css and "560px" in css, "needs reduced-motion and the 560px centre column")
    ok("pm:" in js and '"prefs"' in js and "closed" in js, "prefs and the collapsible right panel")
    for ev in ("dragstart", "dragover", "drop", "dragend"):
        ok(f'"{ev}"' in js, f"board drag and drop needs the {ev} handler")
    ok('draggable="true"' in js and "data-col" in js, "cards are draggable and columns are drop targets")
    pages = re.search(r"var PAGES = \[(.*?)\];", js, re.S).group(1)
    eq(re.findall(r'\["(\w+)", "', pages), ["request", "main", "timeline", "features", "arch", "handoff", "report"], "page order: Request & Design first")


def _launch(p):
    try:
        return p.chromium.launch()
    except Exception:                                 # noqa: BLE001  (no bundled browser: try the system Chrome)
        for exe in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
            if Path(exe).exists():
                return p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        raise


def test_t44b_view_interaction():
    try:
        from playwright.sync_api import sync_playwright
    except Exception:                                 # noqa: BLE001
        print("   (skipped: no playwright)")
        return
    r = fresh()
    rc, out, err = run("view", r)
    eq(rc, 0, err)
    url = (r / "dist" / "view.html").as_uri()
    with sync_playwright() as p:
        try:
            b = _launch(p)
        except Exception as e:                        # noqa: BLE001
            print(f"   (skipped: no browser: {str(e)[:60]})")
            return
        pg = b.new_page(viewport={"width": 1360, "height": 860})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(url)
        ok("Request & Design" in pg.inner_text("h1"), "the first page is Request & Design")
        pg.goto(url + "#main")
        ok(pg.evaluate("document.getElementById('right').children.length") > 0, "the right panel is open by default")
        pg.click("text=Hide details")
        eq(pg.evaluate("document.getElementById('right').children.length"), 0, "a closed right panel is removed from the DOM")
        pg.reload()
        ok("closed" in pg.evaluate("document.getElementById('right').className"), "prefs survive a reload")
        pg.click(".kcard >> nth=0")
        ok("closed" not in pg.evaluate("document.getElementById('right').className"), "selecting a card opens the right panel")
        pg.click("text=Focus mode")
        eq(pg.evaluate("document.getElementById('left').className"), "left rail")
        pg.click("text=Focus mode")
        eq(pg.evaluate("JSON.stringify(Object.keys(localStorage).filter(k=>k.endsWith(':basket')))"), "[]", "view-only changes never touch the basket")
        # drag and drop: a card moves to another column, only the basket changes, dragging back removes the change
        pg.goto(url + "#main")
        pg.wait_for_timeout(500)                      # let the focus-mode layout transition finish
        col = lambda cid: pg.locator(f'.kcard[data-card="{cid}"]').locator("xpath=ancestor::section").get_attribute("data-col")
        eq(col("T-104"), "doing")
        pg.evaluate("document.querySelector('.board').scrollLeft = 400")   # the board scrolls sideways: bring "doing" and "review" into view
        pg.locator('.kcard[data-card="T-104"]').drag_to(pg.locator('.bcol[data-col="review"] .ch'))
        eq(col("T-104"), "review", "the card shows in its new column")
        bk = [k for k in pg.evaluate("Object.keys(localStorage)") if k.endswith(":basket")][0]
        ops = json.loads(pg.evaluate("k=>localStorage.getItem(k)", bk))["ops"]
        eq([(o["op"], o["id"], o["status"], o["expect"]) for o in ops], [("task.set", "T-104", "review", {"status": "doing"})])
        pg.evaluate("document.querySelector('.board').scrollLeft = 200")
        pg.locator('.kcard[data-card="T-104"]').drag_to(pg.locator('.bcol[data-col="doing"] .ch'))
        eq(json.loads(pg.evaluate("k=>localStorage.getItem(k)", bk))["ops"], [], "dragging back removes the change")
        for pgname in ("request", "timeline", "features", "arch", "handoff", "report"):
            pg.goto(url + "#" + pgname)
            ok(len(pg.inner_text("#center")) > 100, f"the {pgname} page has content")
        pg.goto(url + "#features")
        pg.click(".fcard >> nth=1")
        ok("Selected feature" in pg.inner_text("#right"), "selecting a feature shows its details")
        pg.goto(url + "#request")
        pg.click("button:has-text(\"Review with /elephant-goldfish-doc-reviewer\")")
        ok(json.loads(pg.evaluate("k=>localStorage.getItem(k)", bk))["ops"][0]["op"] == "request.review", "the review button adds request.review to the basket")
        b.close()
    eq(errs, [], "the page must have no JS errors")


def main():
    only = sys.argv[sys.argv.index("-k") + 1] if "-k" in sys.argv else None
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and (not only or only in n)]
    fails = 0
    for n, f in tests:
        try:
            f()
            print(f"PASS {n}")
        except Exception as e:                       # noqa: BLE001
            fails += 1
            print(f"FAIL {n}: {e}")
    for d in TMP:
        shutil.rmtree(d, ignore_errors=True)
    print(f"\n{len(tests) - fails}/{len(tests)} passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
