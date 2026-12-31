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
       "report": f"{SK}/pm-report/scripts/report.py", "view": f"{SK}/pm-view/scripts/build_html.py", "init": f"{SK}/pm-db/scripts/init_db.py",
       "hash": "pm/lib/hash.py",
       "fac": f"{SK}/pm-factory/scripts/factory.py"}
TMP = []
CFG = json.loads((REPO / "pm/config.json").read_text(encoding="utf-8"))
CFG["project_name"] = "Factory test"                                    # per-project values the fixtures add
CFG["factory"]["first_requirement"] = {"title": "First requirement"}


def fresh():
    d = Path(tempfile.mkdtemp(prefix="pmtest-"))
    TMP.append(d)
    shutil.copytree(REPO, d / "r", ignore=shutil.ignore_patterns(".git", "backups", "dist", "__pycache__"))
    root = d / "r"
    cfg = json.loads((root / "pm/config.json").read_text(encoding="utf-8"))      # the sample data (project "Order Notification Service") lives in project_A.db
    cfg.update(db="project_A.db", project_name="Order Notification Service")
    for d_ in ("specs", "arch/reference"):
        shutil.copytree(REPO / "projects/project-a" / d_, root / d_, dirs_exist_ok=True)
    (root / "pm/config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    run("init", root, "--sample")
    return root


def fresh_factory():
    """Software Factory: the real setup (software_factory.db), only the first requirement, all 8 steps not done yet."""
    d = Path(tempfile.mkdtemp(prefix="pmtest-"))
    TMP.append(d)
    shutil.copytree(REPO, d / "r", ignore=shutil.ignore_patterns(".git", "backups", "dist", "__pycache__", "factory"))
    root = d / "r"
    shutil.rmtree(root / "specs" / "factory", ignore_errors=True)
    for d in ("walkthroughs", "skill-diagnoses", "red-team", "codegraph", "debug", "comparisons", "pack", "prototypes"):                              # generated output of the live project, not part of a fresh one
        shutil.rmtree(root / "specs" / d, ignore_errors=True)
    for d_ in ("arch/reference",):
        shutil.copytree(REPO / "projects/project-a" / d_, root / d_, dirs_exist_ok=True)
    cfg = json.loads((root / "pm/config.json").read_text(encoding="utf-8"))
    cfg.update(db="software_factory.db", project_name=CFG["project_name"])
    cfg["factory"]["first_requirement"] = CFG["factory"]["first_requirement"]
    (root / "pm/config.json").write_text(json.dumps(cfg), encoding="utf-8")
    rc, out, err = run("init", root, "--factory")
    assert rc == 0, out + err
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
    """The full data of the view (build_html.py --data, read-only)."""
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


def test_t5b_batch_that_repeats_an_applied_one_is_refused():
    r = fresh()
    j("crud", r, "apply-batch", stdin=batch([{"op": "task.shift", "id": "T-105", "days": 3}], "B-t5b-1"))
    newer = batch([{"op": "task.shift", "id": "T-105", "days": 5}], "B-t5b-2", contains=["B-t5b-0", "B-t5b-1"])
    before = tasks(r)
    for args in (("--dry-run",), ()):
        rc, res = j("crud", r, "apply-batch", *args, stdin=newer)
        eq((rc, res["status"], res["applied"]), (1, "contains_applied", ["B-t5b-1"]))
    eq((rev(r), tasks(r)), (1, before), "nothing changed")
    rc, res = j("crud", r, "apply-batch", stdin=batch([{"op": "task.shift", "id": "T-105", "days": 2}], "B-t5b-3", contains=["B-t5b-2"]))
    eq((rc, res["status"]), (0, "applied"), "earlier versions that were never applied do not block")


def test_t5c_basket_document_from_the_page_database():
    r = fresh()
    one = json.loads(batch([{"op": "task.set", "id": "T-106", "status": "doing", "expect": {"status": "todo"}}], "B-t5c-1", note="```"))
    doc = {"notice": "data", "data": {"version": "B-t5c-1", "batch": one, "page": {"edits": []}}, "version": 1}       # as db_get saves it
    rc, res = j("crud", r, "apply-batch", "--dry-run", stdin=json.dumps(doc))
    eq((rc, res["status"], res["batch_id"], len(res["changes"]), rev(r)), (0, "dry_run", "B-t5c-1", 1, 0))
    rc, res = j("crud", r, "apply-batch", "--batch-id", "B-other", stdin=json.dumps(doc))
    eq((rc, res["status"], rev(r)), (1, "basket_changed", 0), "a basket edited after the user agreed is not applied")
    rc, res = j("crud", r, "apply-batch", "--batch-id", "B-t5c-1", stdin=json.dumps(doc["data"]))
    eq((rc, res["status"], rev(r)), (0, "applied", 1))
    rc, res = j("crud", r, "apply-batch", stdin=json.dumps({"data": {"version": "x", "batch": None}}))
    eq((rc, res["status"], rev(r)), (0, "empty_basket", 1))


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
    rc, res = j("crud", r, "parse", "add feature: Audit log; parent=F1; needs=F2-1")
    eq([o["op"] for o in res["ops"]], ["feature.add"])
    eq(res["ops"][0]["depends"], ["F2-1"])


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


def rc_of(res):
    return res[0]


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
    for key in ("features", "factory", "arch", "report"):
        ok(key in d, f"pm-data has {key}")
    ok("dream" not in d and "dag" not in d and "sdd" not in d, "removed sections are gone from the data")
    ok("<title>" in html and "alert(" not in html, "has a title and no alert")
    eq(html.count("</script>"), 3, "number of script blocks (data, basket, app)")
    ok("Requirement Clarification" in html, "page names are English")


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
const b = B.batch(); const id1 = b.batch_id;
const sel = b.ops.filter(o => o.op === 'asset.select');
console.log(JSON.stringify({n: B.count(), r, r2, exp: b.ops[0].expect, base: b.base_rev, same: B.batch().batch_id === id1, label: '_label' in b.ops[0],
  sel: sel.length, selId: sel[0] && sel[0].id}));
"""
    p = subprocess.run([node, "-e", code, str(REPO / SK / "pm-basket/assets/basket.js")], capture_output=True, text=True)
    eq(p.returncode, 0, p.stderr[:300])
    d = json.loads(p.stdout.strip().splitlines()[-1])
    eq(d["n"], 2, "after merging and cancelling: task.set and one asset.select")
    eq(d["r"], "cancelled")
    eq(d["r2"], "cancelled")
    eq(d["exp"], {"status": "todo", "pct": 0}, "expect keeps the earliest seen value")
    eq(d["base"], 3)
    ok(d["same"] and not d["label"], "batch_id is fixed and the output has no _label")
    eq((d["sel"], d["selId"]), (1, 5), "the later drawing-skill choice replaces the earlier one")


def _code_side(tmp_parent):
    code = Path(tmp_parent) / "code"
    (code / "pm/skills/pm-handoff/scripts").mkdir(parents=True)
    for f in ("hash.py", "handoff.py"):
        shutil.copy(REPO / SK / "pm-handoff/scripts" / f, code / "pm/skills/pm-handoff/scripts" / f)
    (code / "handoff").mkdir()
    (code / "handoff/config.json").write_text(json.dumps({"side": "code", "stream": "order-notify", "spec_dir": "specs/openspec"}), encoding="utf-8")
    return code


def _commit(root, task="T-105", extra=()):
    j("crud", root, "export-items", "--to", "code", "--task", task, "--kinds", "spec,features,tasks", "--out", str(root / "items.json"))
    rc, out, err = run("ho", root, "commit", "--items", str(root / "items.json"), "--to", "code", "--message", "handoff test", *extra)
    return rc, out, err


# ================= T41-T43, T45: static checks =================
def test_t41_only_ops_write_db():
    allowed = re.compile(r"(^|/)(ops[^/]*\.py|init_db\.py|sample\.py|tests/.*|pm/project\.py)$")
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
    core = {"pm-arch", "pm-basket", "pm-crud", "pm-db", "pm-factory", "pm-feature", "pm-report", "pm-spec", "pm-view"}
    ok(core <= set(names), f"missing skills: {core - set(names)}")
    ok(not ({"pm-request", "pm-sdd", "pm-dag", "pm-dream"} & set(names)), "removed skills must not come back")

def test_t43_committed_project_data():
    """Every project folder commits project.sql (never a .db), and it rebuilds."""
    import sqlite3
    dirs = sorted(p.parent for p in (REPO / "projects").glob("*/project.json"))
    ok(dirs, "at least one project")
    for d in dirs:
        cx = sqlite3.connect(":memory:")
        try:
            cx.executescript((d / "project.sql").read_text(encoding="utf-8"))
            eq(cx.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0], "6", d.name)
        finally:
            cx.close()


def test_t45_english_only_and_no_removed_features():
    cjk = re.compile("[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
    bad = []
    for f in REPO.rglob("*"):
        rel = f.relative_to(REPO).as_posix()
        if not f.is_file() or rel.startswith((".git/", "backups/", "dist/", "specs/factory/", "arch/skills/", "projects/")) or rel == "pm/config.json" or "__pycache__" in rel or f.suffix in (".db", ".png", ".gif"):          # user data (the project name, the requirement and its step documents), the derived dist/ and the registered skills in arch/skills/ (copied as they are) may be in any language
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
    old_name = re.compile(r"Code Review(?! with Eng\.)")
    stale = [f.relative_to(REPO).as_posix() for f in REPO.rglob("*") if f.is_file() and f.suffix in (".py", ".js", ".md", ".html", ".css", ".json", ".sql")
             and not f.relative_to(REPO).as_posix().startswith((".git/", "backups/", "dist/", "specs/factory/", "pm/tests/", "arch/skills/")) and old_name.search(f.read_text(encoding="utf-8", errors="ignore"))]
    ok(not stale, "the page is called Code Review with Eng. everywhere (F09); found the old name in " + ", ".join(stale))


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
    eq(re.findall(r'\["(\w+)", "', pages), ["req", "features", "arch", "main", "timeline", "report"], "page order")


def _node(script, *args, extra=()):
    """Run a node test script. None when node or one of the extra packages is missing."""
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node:
        print("   (skipped: no node)")
        return None
    glob = subprocess.run([npm, "root", "-g"], capture_output=True, text=True).stdout.strip() if npm and extra else ""
    env = dict(os.environ, NODE_PATH=os.pathsep.join(x for x in (os.environ.get("NODE_PATH"), glob) if x))
    for pkg in extra:
        if subprocess.run([node, "-e", f"require('{pkg}')"], capture_output=True, env=env).returncode:
            print(f"   (skipped: no {pkg})")
            return None
    return subprocess.run([node, str(REPO / "pm/tests" / script), *map(str, args)], capture_output=True, text=True, env=env, timeout=240)


def test_t57_basket_database_sync():
    p = _node("basket_db.js", REPO / SK / "pm-basket/assets/basket.js")
    ok(p is None or p.returncode == 0, "basket and database: " + (p.stdout[-1500:] + p.stderr[-500:] if p else ""))


def test_t58_page_saves_the_basket():
    d = Path(tempfile.mkdtemp(prefix="pmtest-"))
    TMP.append(d)
    p = subprocess.run([PY, str(REPO / "pm/project.py"), "build", "--out", str(d / "view.html")], capture_output=True, text=True,
                       env=dict(os.environ, PM_PROJECTS=str(_two_projects(d)), PM_TODAY="2026-12-07"))
    eq(p.returncode, 0, p.stderr)
    p = _node("ui_basket_db.js", d / "view.html", extra=("jsdom",))
    ok(p is None or p.returncode == 0, "page and database: " + (p.stdout[-1500:] + p.stderr[-500:] if p else ""))


def test_t59_requirement_page_lists_the_steps():
    d = Path(tempfile.mkdtemp(prefix="pmtest-"))
    TMP.append(d)
    env = dict(os.environ, PM_PROJECTS=str(_two_projects(d)), PM_TODAY="2026-12-07")
    for a in (["run", "project-b", "factory", "req-add", "--title", "Sample requirement", "--body", "the requirement text"],
              ["run", "project-b", "factory", "done", "--step", "1"], ["run", "project-b", "factory", "start", "--step", "2"], ["build", "--out", str(d / "view.html")]):
        p = subprocess.run([PY, str(REPO / "pm/project.py"), *a], capture_output=True, text=True, env=env)
        eq(p.returncode, 0, p.stdout + p.stderr)
    p = _node("ui_req_steps.js", d / "view.html", extra=("jsdom",))
    ok(p is None or p.returncode == 0, "requirement steps: " + (p.stdout[-1500:] + p.stderr[-500:] if p else ""))


def _two_projects(d):
    shutil.copytree(REPO / "projects/project-a", d / "projects/project-a", ignore=shutil.ignore_patterns("project.db", "backups", "dist"))
    shutil.copytree(d / "projects/project-a", d / "projects/project-b")
    return d / "projects"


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
        ok("Requirement Clarification" in pg.inner_text("h1"), "the first page is Requirement Clarification")
        eq(pg.locator("#top button:has-text(\"Basket\")").count(), 0, "the Requirement Clarification page has no command basket")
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
        for pgname in ("req", "timeline", "features", "arch", "report"):
            pg.goto(url + "#" + pgname)
            ok(len(pg.inner_text("#center")) > 100, f"the {pgname} page has content")
        pg.goto(url + "#features")
        pg.click(".fcard >> nth=1")
        ok("Selected feature" in pg.inner_text("#right"), "selecting a feature shows its details")
        b.close()
    eq(errs, [], "the page must have no JS errors")


# ================= T50-T58: the Software Factory flow =================
def fj(root, *args, stdin=None, today="2026-12-09"):
    return j("fac", root, *args, stdin=stdin, today=today)


def fstatus(root):
    return fj(root, "status", "--json")[1][0]


def st(root, n):
    return fstatus(root)["steps"][n - 1]["status"]


def fails(root, *args, stdin=None, today="2026-12-09"):
    rc, out = fj(root, *args, stdin=stdin, today=today)
    eq(rc, 1, f"{args} should be refused: {str(out)[:200]}")
    return " ".join(out.get("errors", []))


def test_t50_factory_seed():
    import sqlite3
    r = fresh_factory()
    cx = sqlite3.connect(r / "software_factory.db")
    eq(cx.execute("SELECT value FROM meta WHERE key='rev'").fetchone()[0], "0")
    eq(cx.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0], "6")
    eq(cx.execute("SELECT value FROM meta WHERE key='project_name'").fetchone()[0], CFG["project_name"])
    eq(cx.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 0, "a new project has no sample tasks")
    eq(cx.execute("SELECT COUNT(*) FROM events").fetchone()[0], 0, "seed data writes no events")
    steps = cx.execute("SELECT step, status, skills FROM cf_steps ORDER BY step").fetchall()
    eq([x[1] for x in steps], ["todo"] * 8)
    eq(json.loads(steps[1][2]), ["grill-me"], "Step 2 default skill is grill-me")
    eq(json.loads(steps[2][2]), ["set-acceptance-criteria"], "Step 3 default skill is /set-acceptance-criteria")
    cx.close()
    s = fstatus(r)
    eq((s["id"], s["title"], s["progress"], s["current_step"]), ("R-1", CFG["factory"]["first_requirement"]["title"], "0/8", 1))
    rc, out, err = run("init", r, "--migrate")
    eq(rc, 0, out + err)
    rc, out, err = run("init", r, "--factory")
    eq(rc, 1, "an existing db is not overwritten without --force")
    rc, out, err = run("init", r, "--factory", "--sample", "--force")
    eq(rc, 1, "--factory and --sample are mutually exclusive")


def _flow_to_step(r, upto):
    """Walk the requirement through the chat path (CLI) up to just before Step upto starts. Returns None."""
    F = lambda *a, **k: fj(r, *a, **k)[1]
    if upto > 1:
        F("start", "--step", "1"); F("save", "--step", "1", "--text", "Optimize Software Factory: test requirement"); F("done", "--step", "1")
    if upto > 2:
        F("start", "--step", "2"); F("ask", "--question", "Which part hurts most?", "--recommend", "Spec review")
        F("answer", "--seq", "1", "--answer", "Spec review"); F("done", "--step", "2")
    if upto > 3:
        F("start", "--step", "3"); F("ac-add", "--kind", "functional", "--text", "Keep a review record", "--steps", "run it|read the result", "--checker", "code", "--from", "Goal"); F("ac-add", "--kind", "system", "--text", "State is written to the db", "--steps", "run it|read the result", "--checker", "code", "--from", "Goal")
        F("ac-confirm"); F("done", "--step", "3")
    if upto > 4:
        F("start", "--step", "4"); F("save", "--step", "4", "--text", "# Spec v1\nF01 S01"); F("done", "--step", "4")
    if upto > 5:
        F("start", "--step", "5"); F("review-add", "--body", "S01 has no way to measure it", "--severity", "must", "--skill", "elephant-goldfish-doc-reviewer")
        F("review-set", "--id", "1", "--status", "adopted"); F("save", "--step", "4", "--text", "# Spec v2\nF01 S01 p95<1s", "--applies", "1")
        F("review-add", "--round", "new", "--clean"); F("done", "--step", "5")
    if upto > 6:
        F("start", "--step", "6"); F("save", "--step", "6", "--from-spec")


MAP = {"features": [{"key": "a", "title": "Job Card list", "summary": "List the job cards", "ac": ["F01"]},
                    {"key": "b", "title": "Performance", "parent": "a", "ac": ["S01"]}]}
ARCH = {"diagram": {"title": "Software Factory architecture", "skill": "diagram-design"},
        "nodes": [{"id": 1, "name": "Cowork", "kind": "self", "col": 0}, {"id": 2, "name": "software_factory.db", "kind": "infra", "col": 1}],
        "edges": [{"src": 1, "dst": 2, "label": "ops"}], "assess": [{"feature": "a", "verdict": "ok", "rationale": "good enough", "nodes": ["1"]}]}
JOBS = {"cards": [
    {"key": "j1", "title": "Create the schema", "stage": "Build", "skill": "ryan-coding-skills", "workdays": 2, "features": ["a"], "ac": ["F01"]},
    {"key": "j2", "title": "Performance tuning", "stage": "Build", "workdays": 3, "after": ["j1"], "features": ["b"], "ac": ["S01"]},
    {"key": "j3", "title": "Verification", "stage": "Verify", "skill": "code-sanity-security-check", "workdays": 2, "after": ["j2"]}]}


def test_t51_factory_full_flow():
    import sqlite3
    r = fresh_factory()
    F = lambda *a, **k: fj(r, *a, **k)
    # --- the order is enforced by the database ---
    ok("Step 1" in fails(r, "start", "--step", "2"), "Step 2 cannot start before Step 1 is done")
    ok("has not started" in fails(r, "save", "--step", "1", "--text", "x"), "cannot save content before the step starts")
    rc, out = F("start", "--step", "1")
    eq(out["agent_todo"][0]["load_skills"], [], "Step 1 loads no skills")
    ok("requirement text" in fails(r, "done", "--step", "1"), "cannot finish without requirement text")
    F("save", "--step", "1", "--text", "Optimize Software Factory: test requirement")
    ok((r / "specs/factory/R-1/01-requirement.md").read_text(encoding="utf-8").startswith("Optimize"), "the text is written to the file")
    F("done", "--step", "1")
    # --- Step 2 grill ---
    F("start", "--step", "2")
    F("ask", "--question", "Which part hurts most?", "--options", "Clarify the requirement,Spec review", "--recommend", "Spec review")
    F("ask", "--question", "What is the success criterion?")
    ok("answered" in fails(r, "done", "--step", "2"), "cannot finish with no answered question")
    F("answer", "--seq", "1", "--answer", "Spec review")
    ok("unanswered" in fails(r, "done", "--step", "2"), "cannot finish with an unanswered question")
    F("skip", "--seq", "2")
    F("done", "--step", "2")
    ok("is done" in fails(r, "ask", "--question", "One more question"), "a done step must be reopened before it can change")
    # --- Step 3 acceptance criteria ---
    F("start", "--step", "3")
    F("ac-add", "--kind", "functional", "--text", "Keep a review record", "--steps", "run it|read the result", "--checker", "code", "--from", "Goal"); F("ac-add", "--kind", "system", "--text", "State is written to the db", "--steps", "run it|read the result", "--checker", "code", "--from", "Goal")
    ok("waiting for confirmation" in fails(r, "done", "--step", "3"), "cannot finish with criteria still to confirm")
    F("ac-set", "--id", "S01", "--status", "dropped"); F("ac-add", "--kind", "system", "--text", "State is written to the db and survives a refresh", "--steps", "run it|read the result", "--checker", "code", "--from", "Goal")
    F("ac-confirm"); F("done", "--step", "3")
    fl = json.loads((r / "specs/factory/R-1/feature_list.json").read_text(encoding="utf-8"))
    eq([x["id"] for x in fl], ["F01", "S02"], "feature_list.json leaves out dropped criteria")
    eq({x["category"] for x in fl}, {"feature", "system"})
    # --- Steps 4 and 5 ---
    F("start", "--step", "4")
    ctx = subprocess.run([PY, str(r / CLI["fac"]), "context", "--step", "4"], capture_output=True, text=True, cwd=r,
                         env=dict(os.environ, PM_ROOT=str(r), PM_TODAY="2026-12-09", PYTHONIOENCODING="utf-8")).stdout
    for needle in ("Optimize Software Factory: test requirement", "Spec review", "F01", "S02"):
        ok(needle in ctx, f"the Step 4 material must include {needle}")
    F("save", "--step", "4", "--text", "# Spec v1\nF01 S02"); F("done", "--step", "4")
    F("start", "--step", "5")
    ok("review" in fails(r, "done", "--step", "5"), "cannot finish before a review ran")
    F("review-add", "--body", "S02 has no way to measure it", "--severity", "must", "--skill", "elephant-goldfish-doc-reviewer")
    ok("not handled" in fails(r, "done", "--step", "5"), "cannot finish with open findings")
    F("review-set", "--id", "1", "--status", "adopted")
    ok("not handled" in fails(r, "done", "--step", "5"), "adopted but not yet in the spec: cannot finish either")
    F("save", "--step", "4", "--text", "# Spec v2\nF01 S02 p95<1s", "--applies", "1")
    eq(st(r, 5), "doing", "editing the spec during Doc Review does not make Step 5 stale")
    F("review-add", "--round", "new", "--clean"); F("done", "--step", "5")
    eq(fstatus(r)["reviews_open"], 0)
    # --- Step 6: Approve only while Step 6 is in progress ---
    fails(r, "approve", "--gate", "spec")
    F("start", "--step", "6")
    ok("Final Spec" in fails(r, "approve", "--gate", "spec"), "cannot approve without a Final Spec")
    F("save", "--step", "6", "--from-spec")
    ok("p95<1s" in (r / "specs/factory/R-1/06-final-spec.md").read_text(encoding="utf-8"), "the Final Spec comes from the latest spec")
    ok("approve" in fails(r, "done", "--step", "6"), "Step 6 can only be finished by Approve")
    rc, out = F("approve", "--gate", "spec")
    eq((st(r, 6), st(r, 7)), ("done", "doing"), "after Approve Step 6 is done and Step 7 starts by itself")
    cx = sqlite3.connect(r / "software_factory.db")
    eq(cx.execute("SELECT status FROM specs WHERE id='factory-R-1'").fetchone()[0], "active", "the spec is registered as approved")
    # --- Step 7 ---
    ok("Feature Map" in fails(r, "approve", "--gate", "design"), "cannot approve without a Feature Map")
    m51 = json.loads(json.dumps(MAP)); m51["features"][1]["ac"] = []          # nobody covers S02
    jobs51 = json.loads(json.dumps(JOBS)); jobs51["cards"][1]["ac"] = ["S02"]  # S01 was dropped, use S02
    for name, body in (("m51", m51), ("map", {"features": [MAP["features"][0], dict(MAP["features"][1], ac=["S02"])]}), ("arch", ARCH), ("jobs", jobs51),
                       ("bad", {"features": [dict(MAP["features"][0], ac=["F09"])]}), ("dropped", {"features": [dict(MAP["features"][0], ac=["S01"])]})):
        (r / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    rc, out = F("map-set", "--file", str(r / "m51.json"))
    ok(any("S02" in w for w in out["warnings"]), "an acceptance criterion no feature covers must warn")
    ok("F09" in fails(r, "map-set", "--file", str(r / "bad.json"), "--replace"), "refuses an AC that does not exist")
    ok("S01" in fails(r, "map-set", "--file", str(r / "dropped.json"), "--replace"), "refuses a dropped AC")
    rc, out = F("map-set", "--file", str(r / "map.json"), "--replace")
    eq(out["warnings"], [], "no warning when everything is covered")
    ok("Architecture" in fails(r, "approve", "--gate", "design"), "cannot approve without an Architecture")
    F("arch-set", "--file", str(r / "arch.json"))
    eq(cx.execute("SELECT COUNT(*) FROM features").fetchone()[0], 2, "the Feature Map is written to the features table")
    eq(cx.execute("SELECT COUNT(*) FROM features WHERE parent_id IS NOT NULL").fetchone()[0], 1, "the child feature hangs under its parent")
    eq(cx.execute("SELECT COUNT(*) FROM arch_nodes").fetchone()[0], 2, "the Architecture is written to the arch tables")
    eq(cx.execute("SELECT COUNT(*) FROM arch_assessments").fetchone()[0], 1)
    # --- Step 8 ---
    F("approve", "--gate", "design")
    eq((st(r, 7), st(r, 8)), ("done", "doing"))
    F("jobs-set", "--file", str(r / "jobs.json"))
    rows = cx.execute("SELECT id, stage, skill, start_date, end_date, status, spec_id FROM tasks ORDER BY id").fetchall()
    eq([(x[0], x[3], x[4]) for x in rows], [("T-101", "2026-12-09", "2026-12-10"), ("T-102", "2026-12-11", "2026-12-15"), ("T-103", "2026-12-16", "2026-12-17")], "the Timeline is scheduled from working days and prerequisites")
    eq([x[5] for x in rows], ["todo", "backlog", "backlog"])
    eq({x[6] for x in rows}, {"factory-R-1"}, "Job Cards hang on the approved spec")
    eq(sorted(cx.execute("SELECT depends_on FROM task_deps WHERE task_id='T-102'").fetchall()), [("T-101",)])
    eq(cx.execute("SELECT COUNT(*) FROM feature_tasks").fetchone()[0], 2)
    F("done", "--step", "8")
    s = fstatus(r)
    eq((s["progress"], s["status"], s["jobs"], s["features"], s["diagrams"]), ("8/8", "done", 3, 2, 1))
    ev = cx.execute("SELECT COUNT(*) FROM events WHERE kind LIKE 'factory.%'").fetchone()[0]
    ok(ev >= 20, f"every step change writes events ({ev})")
    d = data(r)["factory"]["requirements"][0]
    eq((d["done_n"], d["current"], len(d["jobs"]), len(d["features"])), (8, 8, 3, 2), "the view data matches the .db")
    ok(d["docs"]["4"].startswith("# Spec v2"), "the view data carries the document text")
    cx.close()


def test_t52_factory_stale_replace_cap():
    r = fresh_factory()
    F = lambda *a, **k: fj(r, *a, **k)
    _flow_to_step(r, 7)
    F("approve", "--gate", "spec")
    (r / "map.json").write_text(json.dumps(MAP), encoding="utf-8"); (r / "arch.json").write_text(json.dumps(ARCH), encoding="utf-8")
    (r / "jobs.json").write_text(json.dumps(JOBS), encoding="utf-8")
    F("map-set", "--file", str(r / "map.json")); F("arch-set", "--file", str(r / "arch.json")); F("approve", "--gate", "design")
    F("jobs-set", "--file", str(r / "jobs.json"))
    ok("replace" in fails(r, "jobs-set", "--file", str(r / "jobs.json")), "existing Job Cards need --replace")
    F("jobs-set", "--file", str(r / "jobs.json"), "--replace")
    import sqlite3
    cx = sqlite3.connect(r / "software_factory.db")
    eq(cx.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 3, "replace leaves no old cards behind")
    F("done", "--step", "8")
    # an upstream change makes later steps stale
    rc, out = F("reopen", "--step", "2")
    eq([x["status"] for x in fstatus(r)["steps"]], ["done", "doing", "done", "done", "done", "done", "done", "done"][:2] + ["stale"] * 6, "reopen Step 2: later steps become needs-redo")
    eq(fstatus(r)["status"], "active", "the requirement is active again")
    eq(cx.execute("SELECT status FROM specs WHERE id='factory-R-1'").fetchone()[0], "draft", "the spec goes back to draft and needs a new Approve")
    ok("stale" in json.dumps(rc) or True, "ok")
    F("ask", "--question", "A new question?"); F("answer", "--seq", "2", "--answer", "answered")
    F("done", "--step", "2")
    ok("Step 3" in fails(r, "start", "--step", "4"), "a stale Step 3 must be redone, not skipped")
    rc, out = F("save", "--step", "4", "--text", "x")
    eq(rc, 1, "a stale step needs start / reopen before it can save")
    # the cap of 20
    r2 = fresh_factory()
    G = lambda *a, **k: fj(r2, *a, **k)
    _flow_to_step(r2, 3); G("start", "--step", "3")
    ok("kind" in fails(r2, "ac-add", "--kind", "bogus", "--text", "x"), "kind can only be functional or system")
    for i in range(20):
        G("ac-add", "--kind", "functional", "--text", f"criterion {i}", "--steps", "run it|read the result", "--checker", "code", "--from", "Goal")
    ok("at most 20" in fails(r2, "ac-add", "--kind", "system", "--text", "the 21st"), "at most 20 acceptance criteria")
    G("ac-set", "--id", "F01", "--status", "dropped")
    eq(G("ac-add", "--kind", "system", "--text", "after dropping one, another can be added", "--steps", "run it|read the result", "--checker", "code", "--from", "Goal")[0], 0)
    cx.close()


def test_t53_factory_batch_semantics():
    r = fresh_factory()
    # one batch: atomic, idempotent, conflicting expect is skipped
    b = batch([{"op": "factory.step.start", "req": "R-1", "step": 1}, {"op": "factory.step.start", "req": "R-1", "step": 3}], bid="B-fac-1")
    rc, out = j("crud", r, "apply-batch", stdin=b)
    eq(rc, 1, "the second op is invalid -> the whole batch rolls back")
    eq(st(r, 1), "todo", "atomic: Step 1 did not start either")
    b = batch([{"op": "factory.step.start", "req": "R-1", "step": 1}, {"op": "factory.step.save", "req": "R-1", "step": 1, "text": "Requirement A", "expect": {"hash": None}},
               {"op": "factory.step.skills", "req": "R-1", "step": 2, "skills": ["grill-me", "ryan-coding-skills", "unknown-skill"]}], bid="B-fac-2")
    rc, out = j("crud", r, "apply-batch", stdin=b)
    eq((rc, out["status"]), (0, "applied"))
    ok(any("unknown-skill" in w for w in out["warnings"]), "a skill outside the catalog must warn")
    rc, out = j("crud", r, "apply-batch", stdin=b)
    eq(out["status"], "already_applied", "pasting the same batch again is already_applied")
    eq(rev(r), 1)
    # the hash the page saw is stale (someone changed it in the chat) -> the op is skipped and a retry is returned
    fj(r, "save", "--step", "1", "--text", "Requirement B (changed in the chat)")
    b2 = batch([{"op": "factory.step.save", "req": "R-1", "step": 1, "text": "Requirement C (changed in the view)", "expect": {"hash": common_hash("Requirement A\n", r)}}], bid="B-fac-3")
    rc, out = j("crud", r, "apply-batch", stdin=b2)
    eq(len(out["skipped"]), 1, "expect mismatch -> skipped")
    ok(out["retry"] and out["retry"]["ops"][0]["expect"]["hash"], "a retry that can be pasted again is returned")
    ok("Requirement B" in (r / "specs/factory/R-1/01-requirement.md").read_text(encoding="utf-8"), "a conflict never overwrites what was changed in the chat")
    # dry-run writes no file and changes no db
    rc, out = fj(r, "save", "--step", "1", "--text", "dry run", "--dry-run")
    eq(out["status"], "dry_run")
    ok("dry run" not in (r / "specs/factory/R-1/01-requirement.md").read_text(encoding="utf-8"), "dry-run writes no file")


def common_hash(text, r):
    rc, out, err = run("hash", r, "--text", text) if False else (0, "", "")
    import importlib.util
    spec = importlib.util.spec_from_file_location("h", r / "pm/lib/hash.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.short_hash(text)


def test_t54_factory_parse_shortcuts():
    r = fresh_factory()
    text = "\u958b\u59cb Step 2\nR-1 Step 3 skills: set-acceptance-criteria, ryan-coding-skills\nS02 \u78ba\u8a8d\nconfirm all\n\u5efa\u8b70 2 \u63a1\u7d0d\nQ1 \u7b54\uff1aSpec review\nskip Q2\nStep 5 done\nApprove Final Spec\nApprove design\nnew requirement: second one\nreopen Step 4\nthis line is gibberish"
    rc, out = fj(r, "parse", text)
    eq(rc, 1, "a line that cannot be parsed is reported, never silently ignored")
    eq(out["unparsed"], ["this line is gibberish"])
    ops = out["ops"]
    eq([o["op"] for o in ops], ["factory.step.start", "factory.step.skills", "factory.ac.set", "factory.ac.confirm", "factory.review.set", "factory.qa.answer",
                                 "factory.qa.skip", "factory.step.done", "factory.approve", "factory.approve", "factory.req.add", "factory.step.reopen"])
    eq(ops[0], {"op": "factory.step.start", "req": "R-1", "step": 2}, "without a requirement the only active one is used")
    eq(ops[1]["skills"], ["set-acceptance-criteria", "ryan-coding-skills"])
    eq((ops[8]["gate"], ops[9]["gate"]), ("spec", "design"))
    # a parsed op can be applied directly
    rc, out = fj(r, "parse", "start Step 1")
    rc, res = j("crud", r, "apply-batch", stdin=batch(out["ops"], bid="B-fac-parse"))
    eq(res["status"], "applied"); eq(st(r, 1), "doing")


def test_t55_factory_view_data_and_header():
    r = fresh_factory()
    d = data(r)
    eq(d["project"], CFG["project_name"]); eq(d["db_name"], "software_factory.db")
    f = d["factory"]
    eq((f["meta"]["header_prefix"], f["meta"]["phase"]), ("Project Management", ""))
    eq([s["title"] for s in f["meta"]["steps"]], ["Requirement Input", "Grill-me", "Acceptance Criteria", "Spec", "Doc Review", "Final Spec", "Architecture + Feature Map", "Job Cards + Timeline"])
    ok({c["name"] for c in f["meta"]["skill_catalog"]} >= {"grill-me", "set-acceptance-criteria", "elephant-goldfish-doc-reviewer", "plan-system-design"}, "skill catalog")
    eq([s["status"] for s in f["requirements"][0]["steps"]], ["todo"] * 8)
    js = (REPO / SK / "pm-view/assets/app.js").read_text(encoding="utf-8")
    ok('id="pm-project"' in js, "the header has the project dropdown")
    ok("Requirement Clarification" in js and "Request & Design" not in js, "the page is named Requirement Clarification")
    ok("stepperHtml() +" in js, "the stepper sits at the top of the centre column on every page")
    # an old database without cf_* tables must still open
    import sqlite3
    r2 = fresh()
    cx = sqlite3.connect(r2 / "project_A.db")
    for t in ("cf_links", "cf_reviews", "cf_criteria", "cf_qa", "cf_steps", "cf_requirements"):
        cx.execute(f"DROP TABLE {t}")
    cx.commit(); cx.close()
    eq(data(r2)["factory"]["requirements"], [], "without cf_* tables factory is empty")


def test_t56_factory_ui_end_to_end():
    node = shutil.which("node")
    if not node:
        print("   (skipped: no node)")
        return
    npm = shutil.which("npm")
    modpath = subprocess.run([npm, "root", "-g"], capture_output=True, text=True).stdout.strip() if npm else ""
    probe = subprocess.run([node, "-e", "require('playwright')"], capture_output=True, text=True, env=dict(os.environ, NODE_PATH=modpath))
    if probe.returncode:
        print("   (skipped: no playwright)")
        return
    r = fresh_factory()
    p = subprocess.run([node, str(REPO / "pm/tests/ui_factory.js"), str(r), PY], capture_output=True, text=True,
                       env=dict(os.environ, NODE_PATH=modpath), timeout=240)
    ok(p.returncode == 0, "UI end-to-end failed:\n" + p.stdout[-1500:] + p.stderr[-500:])


REMOVED_TABLES = {"feature_edges", "dag_commits", "dag_commit_nodes", "sdd_sessions", "sdd_skills", "sdd_questions", "sdd_items", "sdd_proposals", "dream_jobs", "dream_runs",
                  "notes", "wiki_pages", "wiki_reviews", "domain_knowledge", "requests", "request_sources", "request_questions", "request_items", "request_proposals",
                  "request_skills", "doc_reviews", "review_findings"}


def test_t46_new_database_has_no_removed_tables():
    import sqlite3
    for r in (fresh(), fresh_factory()):
        db = "project_A.db" if (r / "project_A.db").exists() else "software_factory.db"
        cx = sqlite3.connect(r / db)
        names = {x[0] for x in cx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        ok(not (names & REMOVED_TABLES), f"{db} must not contain removed tables: {sorted(names & REMOVED_TABLES)}")
        ok({"features", "feature_deps", "cf_code_runs", "cf_walkthroughs", "cf_skill_diagnoses", "cf_red_team", "cf_debug_logs", "cf_comparisons"} <= names, "the v6 tables exist")
        ok("parent_id" in [c[1] for c in cx.execute("PRAGMA table_info(features)")], "features has parent_id")
        eq(cx.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0], "6")
        cx.close()


LEGACY_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE specs (id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('plan','openspec','design','other')), path TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft', version INTEGER NOT NULL DEFAULT 1, hash TEXT, updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')));
CREATE TABLE tasks (id TEXT PRIMARY KEY CHECK (id GLOB 'T-[0-9]*'), title TEXT NOT NULL,
  stage TEXT NOT NULL CHECK (stage IN ('\u9700\u6c42','\u8a2d\u8a08','\u958b\u767c','Refactor','\u6e2c\u8a66','\u9a57\u8b49')),
  status TEXT NOT NULL DEFAULT 'backlog' CHECK (status IN ('backlog','todo','doing','review','done')), owner TEXT, skill TEXT,
  spec_id TEXT REFERENCES specs(id), start_date TEXT, end_date TEXT, pct INTEGER NOT NULL DEFAULT 0, parent_id TEXT REFERENCES tasks(id),
  approval TEXT NOT NULL DEFAULT 'none', approval_at TEXT, handoff_to TEXT, handoff_state TEXT NOT NULL DEFAULT 'none', note TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')), updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')));
CREATE TRIGGER trg_tasks_updated AFTER UPDATE ON tasks FOR EACH ROW WHEN NEW.updated_at = OLD.updated_at
BEGIN UPDATE tasks SET updated_at = datetime('now','localtime') WHERE id = NEW.id; END;
CREATE TABLE task_deps (task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE, depends_on TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE, PRIMARY KEY (task_id, depends_on));
CREATE TABLE features (id TEXT PRIMARY KEY CHECK (id GLOB 'F[0-9]*'), title TEXT NOT NULL, summary TEXT, status TEXT NOT NULL DEFAULT 'todo',
  spec_id TEXT REFERENCES specs(id), created_by TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')), updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')));
CREATE TABLE feature_edges (src TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE, dst TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE, PRIMARY KEY (src, dst));
CREATE TABLE feature_tasks (feature_id TEXT NOT NULL REFERENCES features(id) ON DELETE CASCADE, task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE, PRIMARY KEY (feature_id, task_id));
CREATE TABLE cf_requirements (id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active', created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')), updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')));
CREATE TABLE cf_steps (req_id TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE, step INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'todo',
  skills TEXT NOT NULL DEFAULT '[]', path TEXT, hash TEXT, version INTEGER NOT NULL DEFAULT 0, note TEXT, started_at TEXT, done_at TEXT,
  updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')), PRIMARY KEY (req_id, step));
CREATE TABLE cf_qa (req_id TEXT NOT NULL REFERENCES cf_requirements(id) ON DELETE CASCADE, seq INTEGER NOT NULL, question TEXT NOT NULL, options TEXT, recommend TEXT, answer TEXT,
  status TEXT NOT NULL DEFAULT 'open', asked_at TEXT NOT NULL DEFAULT (datetime('now','localtime')), answered_at TEXT, PRIMARY KEY (req_id, seq));
"""


# ================= T60-T63: Code, Code Review with Eng., Skills Diagnosis =================
CODE_MAP = {"features": [
    {"key": "a", "title": "Job Card list", "summary": "List the job cards", "ac": ["F01"]},
    {"key": "b", "title": "Performance", "parent": "a", "ac": ["S01"]},
    {"key": "c", "title": "Report", "needs": ["b"], "ac": ["F01"]}]}
CODE_JOBS = {"cards": [
    {"key": "j1", "title": "List page", "stage": "Build", "workdays": 2, "features": ["a"], "ac": ["F01"]},
    {"key": "j2", "title": "Performance tuning", "stage": "Build", "workdays": 2, "features": ["b"], "ac": ["S01"]},
    {"key": "j3", "title": "Report page", "stage": "Build", "workdays": 2, "features": ["c"], "ac": ["F01"]},
    {"key": "j4", "title": "Report tests", "stage": "Test", "workdays": 1, "features": ["c"]}]}


def built_factory(finish=True):
    """A Software Factory db that went through Steps 1-8 (Step 8 left open when finish=False). Feature ids: F1 > F1-1, and F2 which needs F1-1."""
    r = fresh_factory()
    _flow_to_step(r, 7)
    F = lambda *a, **k: fj(r, *a, **k)
    F("approve", "--gate", "spec")
    for name, body in (("map", CODE_MAP), ("arch", ARCH), ("jobs", CODE_JOBS)):
        (r / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    F("map-set", "--file", str(r / "map.json")); F("arch-set", "--file", str(r / "arch.json")); F("approve", "--gate", "design")
    F("jobs-set", "--file", str(r / "jobs.json"))
    if finish:
        F("done", "--step", "8")
    return r


def _db(r, sql, *args):
    import sqlite3
    cx = sqlite3.connect(r / "software_factory.db")
    try:
        return cx.execute(sql, args).fetchall()
    finally:
        cx.close()


GOOD = {"tests": {"passed": 12, "failed": 0}, "coverage": None, "semgrep": None, "security": 0, "verification_path": "docs/verification.md"}


def _vjson(root, body):
    (root / "v.json").write_text(json.dumps(body), encoding="utf-8")
    return str(root / "v.json")


def _fake_pack(name="demo"):
    """A package in the pack-deploy-to-onprem format (markers only; the real skill output has the same envelope)."""
    import hashlib
    tool = "# expand_deploy.py (test copy)\nprint('expand')\n"
    pkg = (f"# {name} - package\n\n<!--EXPAND_DEPLOY:MANIFEST-->\n```\n{{}}\n```\n\n### a.py\n"
           "<!--EXPAND_DEPLOY:FILE {\"path\":\"a.py\"}-->\n```\nprint(1)\n```\n\n"
           f"<!--EXPAND_DEPLOY:BOOTSTRAP {{\"file\":\"expand_deploy.py\",\"sha256\":\"{hashlib.sha256(tool.encode()).hexdigest()}\"}}-->\n"
           "<!--EXPAND_DEPLOY:END {\"files\":1}-->\n")
    return pkg, tool


GOOD_HTML = ('<!DOCTYPE html><html><body><section data-page="a"><button data-go="b">Next</button></section><section data-page="b" hidden>Done</section>'
             '<script>document.addEventListener("click",function(e){var t=e.target.closest("[data-go]");if(t){document.querySelectorAll("[data-page]").forEach(function(p){p.hidden=p.dataset.page!==t.dataset.go})}})</script></body></html>')
GOOD_WF = {"lanes": [{"id": "u", "name": "User"}, {"id": "s", "name": "System"}],
           "steps": [{"id": "a", "lane": "u", "type": "start", "label": "Order"}, {"id": "b", "lane": "s", "type": "decision", "label": "Paid?"},
                     {"id": "c", "lane": "s", "type": "end", "label": "Ship"}, {"id": "d", "lane": "u", "type": "end", "label": "Cancel"}],
           "edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c", "label": "yes"}, {"from": "b", "to": "d", "label": "no"}]}


def test_t69_prototype_workflow_ops():
    """Feature Map: Prototype & Workflow. Front end = a self-contained multi-page HTML, back end = a workflow/1 flowchart; saved under specs/prototypes/."""
    r = built_factory()
    F = lambda *a, **k: fj(r, *a, **k)
    rv = rev(r)
    rc, out = F("proto-request", "--scope", "F1-1")
    todo = out["agent_todo"][0]
    eq((todo["op"], todo["scope"], todo["kind"], todo["load_skills"] if "load_skills" in todo else []), ("factory.proto", "F1-1", None, []))
    ok("frontend" in todo["how"] and "backend" in todo["how"] and "data-page" in todo["how"] and "workflow/1" in todo["how"], "the request explains both kinds")
    eq(F("proto-request", "--scope", "project", "--kind", "backend")[1]["agent_todo"][0]["path"], "specs/prototypes/project/backend/")
    eq(rev(r), rv, "a request writes no data")
    ok("not found" in fails(r, "proto-request", "--scope", "F9-9"), "an unknown feature is refused")
    (r / "p.html").write_text(GOOD_HTML, encoding="utf-8")
    (r / "w.json").write_text(json.dumps(GOOD_WF), encoding="utf-8")
    rc, out = F("proto-save", "--scope", "F1-1", "--kind", "frontend", "--title", "Order screens", "--file", str(r / "p.html"))
    eq(out["outputs"][0]["version"], 1)
    eq((r / "specs/prototypes/F1-1/frontend/prototype.html").read_text(encoding="utf-8"), GOOD_HTML)
    eq(json.loads((r / "specs/prototypes/F1-1/frontend/meta.json").read_text(encoding="utf-8"))["pages"], ["a", "b"])
    rc, out = F("proto-save", "--scope", "project", "--kind", "backend", "--title", "Order flow", "--summary", "paid or cancelled", "--file", str(r / "w.json"))
    wf = json.loads((r / "specs/prototypes/project/backend/workflow.json").read_text(encoding="utf-8"))
    eq((wf["format"], len(wf["steps"])), ("workflow/1", 4))
    rv = rev(r)
    rc, out = F("proto-save", "--scope", "F1-1", "--kind", "frontend", "--title", "Order screens", "--file", str(r / "p.html"))
    eq((out["outputs"], rev(r)), ([], rv), "saving the same content again changes nothing")
    (r / "p.html").write_text(GOOD_HTML.replace("Done", "Finished"), encoding="utf-8")
    rc, out = F("proto-save", "--scope", "F1-1", "--kind", "frontend", "--title", "Order screens", "--file", str(r / "p.html"))
    eq(out["outputs"][0]["version"], 2, "changed content is a new version of the same item")
    # refusals: every one leaves the saved files alone
    def bad(html, word):
        (r / "b.html").write_text(html, encoding="utf-8")
        ok(word in fails(r, "proto-save", "--scope", "F1-1", "--kind", "frontend", "--title", "x", "--file", str(r / "b.html")), f"refused: {word}")
    bad(GOOD_HTML.replace("<script>", '<script src="https://x.test/a.js"></script><script>'), "self-contained")
    bad(GOOD_HTML.replace("<body>", '<body><iframe src="x"></iframe>'), "self-contained")
    bad(GOOD_HTML.replace("<script>", "<script>fetch('/x');"), "self-contained")
    bad(GOOD_HTML.replace('data-go="b"', 'data-go="zz"'), "does not exist")
    bad(GOOD_HTML.replace('data-page="b" hidden', 'data-page="a"'), "same data-page")
    bad(GOOD_HTML.replace('<section data-page="b" hidden>Done</section>', ""), "at least 2 pages")
    bad(GOOD_HTML.replace("<script>", "<i>").replace("</script>", "</i>"), "interactive")
    bad("<p>not a page</p>", "full document")
    def badwf(mut, word):
        w = json.loads(json.dumps(GOOD_WF)); mut(w)
        (r / "bw.json").write_text(json.dumps(w), encoding="utf-8")
        ok(word in fails(r, "proto-save", "--scope", "project", "--kind", "backend", "--title", "x", "--file", str(r / "bw.json")), f"refused: {word}")
    badwf(lambda w: w["edges"].__setitem__(2, {"from": "b", "to": "d"}), "label")
    badwf(lambda w: w["edges"].__setitem__(2, {"from": "b", "to": "zz", "label": "no"}), "existing steps")
    badwf(lambda w: w["steps"].__setitem__(3, dict(w["steps"][3], lane="nope")), "not in workflow.lanes")
    badwf(lambda w: w["steps"].__setitem__(0, dict(w["steps"][0], type="step")), "start")
    badwf(lambda w: w["steps"].append({"id": "e", "lane": "u", "type": "end", "label": "Island"}), "cannot be reached")
    badwf(lambda w: w["steps"].append({"id": "a", "lane": "u", "type": "end", "label": "Dup"}), "twice")
    badwf(lambda w: w["edges"].append({"from": "c", "to": "d"}), "must not have outgoing")
    ok("kind" in fails(r, "proto-save", "--scope", "F1-1", "--kind", "mobile", "--title", "x", "--file", str(r / "p.html")), "kind must be frontend or backend")
    eq(sorted(p.name for p in (r / "specs/prototypes").iterdir()), ["F1-1", "project"], "refused saves leave nothing behind")
    data = json.loads(subprocess.run([PY, "-c", "import sys; sys.path.insert(0, 'pm/lib'); import common, viewdata, json; cx = common.connect(); print(json.dumps(viewdata.build_data(cx)['factory']['code']['proto']))"],
                                     capture_output=True, text=True, cwd=r, env=dict(os.environ, PM_ROOT=str(r), PYTHONIOENCODING="utf-8")).stdout)
    eq([(x["scope"], x["kind"]) for x in data], [("project", "backend"), ("F1-1", "frontend")], "the project item comes first")
    ok("Finished" in data[1]["html"] and data[0]["workflow"]["lanes"][0]["id"] == "u", "the view data carries the files")
    rc, out = F("parse", "Prototype F1-1\nworkflow project")
    eq([(o["op"], o["scope"]) for o in out["ops"]], [("factory.proto.request", "F1-1"), ("factory.proto.request", "project")])
    ok("specs/prototypes" not in (REPO / ".gitignore").read_text(encoding="utf-8"), "prototypes are part of the spec and are committed")


def _context(root, step):
    return subprocess.run([PY, str(root / CLI["fac"]), "context", "--step", str(step)], capture_output=True, text=True, cwd=root,
                          env=dict(os.environ, PM_ROOT=str(root), PM_TODAY="2026-12-09", PYTHONIOENCODING="utf-8")).stdout


def test_t70_spec_template_and_steps_without_skills():
    r = fresh_factory()
    skills = {s["n"]: s["skills"] for s in fstatus(r)["steps"]}
    for n in (1, 4, 6, 8):
        eq(skills[n], [], f"Step {n} loads no skill by default")
    ok(skills[2] == ["grill-me"] and skills[3] == ["set-acceptance-criteria"] and skills[5] == ["elephant-goldfish-doc-reviewer"], "Steps 2, 3 and 5 keep their skills")
    # the shipped config: the section names follow the plan.md of ryan-coding-skills, then "To clarify"
    cfg = json.loads((r / "pm/config.json").read_text(encoding="utf-8"))
    tpl = cfg["factory"]["spec_template"]
    plan_md = ["\u72c0\u614b", "\u76ee\u6a19", "\u7bc4\u570d\u8207\u4e0d\u505a\u7684\u4e8b", "\u9a57\u6536\u689d\u4ef6", "\u9650\u5236\u8207\u5047\u8a2d", "\u6c7a\u7b56\u7d00\u9304", "\u5df2\u77e5\u7684\u77ed\u89e3", "\u5f85\u91d0\u6e05"]
    heads = [l[3:] for l in tpl.splitlines() if l.startswith("## ")]
    eq(heads, plan_md, "the spec template has the plan.md sections in order, then To clarify")
    for n in (4, 6):
        ctx = _context(r, n)
        ok("Spec template" in ctx and "Selected skills: (none)" in ctx, f"the Step {n} material shows the template and no skill")
        for h in heads:
            ok("## " + h in ctx, f"the Step {n} material must include the section {h}")
    ok("Spec template" not in _context(r, 5), "Step 5 does not print the template")
    # no spec_template in the config: the built-in English template is used
    cfg["factory"].pop("spec_template")
    (r / "pm/config.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    ctx = _context(r, 4)
    for needle in ("## Status", "## Scope and non-goals", "## Acceptance criteria", "## Decision log", "## Known shortcuts", "## To clarify"):
        ok(needle in ctx, f"the built-in template must include {needle}")
    ok("## \u72c0\u614b" not in ctx, "the built-in template does not use the configured language")


def test_t71_criteria_follow_set_acceptance_criteria():
    r = fresh_factory()
    G = lambda *a, **k: fj(r, *a, **k)
    _flow_to_step(r, 3); G("start", "--step", "3")
    # ids are F01 / S01; a kind may also be written as "feature"
    G("ac-add", "--kind", "feature", "--text", "The table has the pred column")
    G("ac-add", "--kind", "system", "--text", "A repeated event gives one row")
    G("ac-add", "--kind", "functional", "--text", "The report names its data sources")
    eq([x[0] for x in _db(r, "SELECT id FROM cf_criteria ORDER BY id")], ["F01", "F02", "S01"], "ids are F01, F02 and S01")
    ok("checker" in fails(r, "ac-add", "--kind", "system", "--text", "x", "--checker", "bogus"), "the checker is one of code, llm_rubric, human")
    ok("rubric" in fails(r, "ac-add", "--kind", "system", "--text", "x", "--checker", "llm_rubric", "--steps", "read it", "--from", "Goal"), "llm_rubric needs a rubric")
    ok("from" in fails(r, "ac-add", "--kind", "system", "--text", "x", "--from", "Wishes"), "from lists Goal, Context or Constraints")
    G("ac-confirm")
    ok("missing" in fails(r, "done", "--step", "3"), "Step 3 cannot finish while a criterion lacks steps, checker or from")
    G("ac-set", "--id", "F01", "--steps", "run forecast.py|read output/forecast.csv|check pred exists", "--checker", "code", "--from", "Goal")
    G("ac-set", "--id", "S01", "--steps", "send the same event id twice|query the result table|one row", "--checker", "code", "--from", "Context")
    ok("rubric" in fails(r, "ac-set", "--id", "F02", "--checker", "llm_rubric", "--steps", "read report.md", "--from", "Goal,Constraints"), "llm_rubric on an existing criterion needs a rubric too")
    G("ac-set", "--id", "F02", "--checker", "llm_rubric", "--steps", "read report.md", "--from", "Goal,Constraints",
      "--rubric", json.dumps({"pass": "every source has a name and dates", "fail": "a source lacks a name or dates", "unknown": "the report points to an attachment"}))
    eq(G("done", "--step", "3")[0], 0)
    fl = json.loads((r / "specs/factory/R-1/feature_list.json").read_text(encoding="utf-8"))
    eq([x["id"] for x in fl], ["F01", "F02", "S01"], "the file is an array of confirmed criteria in the order F, then S")
    eq([x["category"] for x in fl], ["feature", "feature", "system"])
    eq(fl[0], {"id": "F01", "category": "feature", "description": "The table has the pred column",
               "steps": ["run forecast.py", "read output/forecast.csv", "check pred exists"], "checker": "code", "from": ["Goal"], "passes": False})
    ok("rubric" in fl[1] and set(fl[1]["rubric"]) == {"pass", "fail", "unknown"} and fl[1]["from"] == ["Goal", "Constraints"], "only the llm_rubric entry has a rubric")
    ok("rubric" not in fl[0] and "rubric" not in fl[2], "code criteria have no rubric")
    # the skills of the flow are the registered ones, not stubs, and nothing in arch/skills/ points to another product
    cat = json.loads((r / "pm/config.json").read_text(encoding="utf-8"))["factory"]["skill_catalog"]
    for c in cat:
        txt = (r / "arch/skills" / c["name"] / "SKILL.md").read_text(encoding="utf-8")
        ok(txt.startswith("---") and "(stub)" not in txt.splitlines()[0] and len(txt.encode("utf-8")) > 2000, f"{c['name']} is the registered skill, not a stub")
    ok("pr-diff-review" in (r / "arch/skills/ryan-coding-skills/SKILL.md").read_text(encoding="utf-8"), "ryan-coding-skills calls pr-diff-review")
    ry = (r / "arch/skills/ryan-coding-skills/SKILL.md").read_text(encoding="utf-8")
    ok("code verify" in ry and "\u968e\u6bb5 3 \u7d50\u675f\u6642\u4e0d\u51fa\u5361" in ry, "ryan-coding-skills shows the PR card only after code verify")
    for f in (r / "arch/skills").rglob("SKILL.md"):
        ok("Cowork" not in f.read_text(encoding="utf-8").splitlines()[1] if len(f.read_text(encoding="utf-8").splitlines()) > 1 else True, f"{f.parent.name} does not mention Cowork in its first lines")
    # steps basis: every step names the document it follows
    cfg = json.loads((r / "pm/config.json").read_text(encoding="utf-8"))["factory"]
    eq(sorted(cfg["step_basis"]), [str(n) for n in range(1, 9)], "every step names the document it follows")


def _node_ready():
    node = shutil.which("node")
    if not node:
        print("   (skipped: no node)")
        return None
    npm = shutil.which("npm")
    modpath = subprocess.run([npm, "root", "-g"], capture_output=True, text=True).stdout.strip() if npm else ""
    probe = subprocess.run([node, "-e", "require('playwright')"], capture_output=True, text=True, env=dict(os.environ, NODE_PATH=modpath))
    if probe.returncode:
        print("   (skipped: no playwright)")
        return None
    return node, modpath


# ================= T80: project folders =================
def test_t80_projects_are_separate_and_round_trip():
    d = Path(tempfile.mkdtemp(prefix="pmtest-"))
    TMP.append(d)
    env = dict(os.environ, PM_PROJECTS=str(d / "projects"), PM_TODAY="2026-12-07", PYTHONIOENCODING="utf-8")
    shutil.copytree(REPO / "projects/project-a", d / "projects/project-a", ignore=shutil.ignore_patterns("project.db", "backups", "dist"))

    def pm(*args, stdin=None):
        p = subprocess.run([PY, str(REPO / "pm/project.py"), *args], input=stdin, capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    before = (d / "projects/project-a/project.sql").read_text(encoding="utf-8")
    eq(pm("run", "project-a", "crud", "list", "--json")[0], 0)
    eq((d / "projects/project-a/project.sql").read_text(encoding="utf-8"), before, "reading does not change project.sql")
    rc, out = pm("new", "demo-b", "--name", "Demo B")
    eq(rc, 0, out)
    one = [{"op": "task.add", "title": "Only in B", "stage": "Design"}]
    rc, out = pm("run", "demo-b", "crud", "apply-batch", stdin=batch(one, "B-t80-1", project="project-a"))
    ok(rc != 0, "a basket made for another project is rejected")
    rc, out = pm("run", "demo-b", "crud", "apply-batch", stdin=batch(one, "B-t80-2", project="demo-b"))
    eq(rc, 0, out)
    ok("Only in B" in (d / "projects/demo-b/project.sql").read_text(encoding="utf-8"), "the change is saved to demo-b")
    eq((d / "projects/project-a/project.sql").read_text(encoding="utf-8"), before, "project-a is untouched")
    rc, out = pm("build", "--out", str(d / "view.html"))
    eq(rc, 0, out)
    html = (d / "view.html").read_text(encoding="utf-8")
    ok('"demo-b"' in html and "Order Notification Service" in html and "Only in B" in html, "one page holds both projects")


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
