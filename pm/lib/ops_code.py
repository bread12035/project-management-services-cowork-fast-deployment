"""Software Factory: Code page, Code Review with Eng. and Skills Diagnosis ops.

Code            factory.code.repo.set / code.start / code.verify / code.complete   (cf_code_runs)
Walkthrough      factory.walkthrough.request / walkthrough.save                      (cf_walkthroughs)
Code map         factory.codegraph.request / codegraph.save                         (specs/codegraph/code-graph.json)
Skills Diagnosis factory.skilldiag.add                                              (cf_skill_diagnoses)

The agent does the real work in the target repo (ryan-coding-skills stages 3-5); these ops only record it.
Verification results are self-reported: the op stores the numbers and applies the pass rules, nothing more.
Text output lives in files; the database keeps path, hash and version.
"""
import json
import re

import common
import ops_factory
import ops_feature
import ops_task
from ops import OpError, check_expect, chg, need, op

MIN_COVERAGE = 70                          # percent; applies only when coverage is reported
DEFAULT_REPO_KEY = "code.default_repo"
CODE_SKILL = "ryan-coding-skills"
PR_SKILL = "pr-diff-review"
DEFAULT_GIT = {"integration_branch": "dev", "release_branch": "main"}   # feature -> dev (after the PR card is approved), dev -> release only when the user asks
SCOPE_RE = re.compile(r"F\d+(?:-\d+)*")


# ---------- read helpers ----------
def default_repo(cx):
    row = cx.execute("SELECT value FROM meta WHERE key=?", (DEFAULT_REPO_KEY,)).fetchone()
    return (row[0] or "").strip() or None if row else None


def _feature(cx, fid):
    row = cx.execute("SELECT * FROM features WHERE id=?", (fid,)).fetchone()
    if row is None:
        raise OpError(f"feature {fid} not found")
    return row


def _req_of(cx, fid):
    row = cx.execute("SELECT req_id FROM cf_links WHERE kind='feature' AND ref=? ORDER BY rowid LIMIT 1", (fid,)).fetchone()
    return row[0] if row else None


def _run(cx, rid):
    try:
        rid = int(rid)
    except (TypeError, ValueError):
        raise OpError(f"run must be an integer: {rid!r}") from None
    row = cx.execute("SELECT * FROM cf_code_runs WHERE id=?", (rid,)).fetchone()
    if row is None:
        raise OpError(f"code run {rid} not found")
    return row


def _run_for(cx, o, status):
    """The run an op refers to: run=<id>, or feature=<id> (the running run for verify, the latest passed one for complete)."""
    if o.get("run") not in (None, ""):
        return _run(cx, o["run"])
    need(o, "feature")
    _feature(cx, o["feature"])
    row = cx.execute("SELECT * FROM cf_code_runs WHERE feature_id=? AND status=? ORDER BY id DESC LIMIT 1", (o["feature"], status)).fetchone()
    if row is None:
        raise OpError(f"{o['feature']} has no {status} code run")
    return row


def _entity(run_id):
    return f"CR-{run_id}"


def _count(v, name, allow_none=False):
    if v is None and allow_none:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise OpError(f"{name} must be a non-negative integer")
    return v


def _repo(o, cx):
    r = (o.get("repo") or "").strip()
    return r or default_repo(cx)


def _need_repo_todo(ctx, what, **extra):
    ctx["agent_todo"].append({"op": "factory.code.repo", "for": what, "how": "No repository is set. Ask the user which repo to use "
                              "(a local absolute path that is a git repo, or a GitHub owner/name this session can reach), "
                              "then record it with factory.code.repo.set and repeat the request.", **extra})


# ---------- Code page ----------
@op("factory.code.repo.set")
def code_repo_set(cx, o, ctx):
    need(o, "repo")
    repo = str(o["repo"]).strip()
    if not repo:
        raise OpError("repo is empty")
    old = default_repo(cx)
    check_expect(ctx, o, {"repo": old})
    if old == repo:
        return []
    cx.execute("INSERT INTO meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (DEFAULT_REPO_KEY, repo))
    return [chg("code", "factory.code.repo.set", f"default repo set to {repo}", "repo", old, repo)]


def _inputs(cx, rid, fid):
    """What the agent builds from: the Final Spec, the acceptance criteria and the architecture of the feature's requirement."""
    meta = {}
    for ref, m in cx.execute("SELECT ref, meta FROM cf_links WHERE req_id=? AND kind='feature'", (rid,)):
        if ref == fid:
            meta = common.jload(m, {})
    paths = {n: p for n, p in cx.execute("SELECT step, path FROM cf_steps WHERE req_id=?", (rid,)) if p}
    tasks = [r[0] for r in cx.execute("SELECT task_id FROM feature_tasks WHERE feature_id=? ORDER BY task_id", (fid,))]
    return {"final_spec": paths.get(6), "acceptance": paths.get(3), "feature_list": f"specs/factory/{rid}/feature_list.json", "ac": meta.get("ac", []), "job_cards": tasks,
            "architecture": [r[0] for r in cx.execute("SELECT ref FROM cf_links WHERE req_id=? AND kind='diagram'", (rid,))]}


def git_flow():
    """The branch flow of the project: feature/<id>-<slug> -> integration (dev) -> release (main). Names come from config factory.git."""
    g = (common.config().get("factory") or {}).get("git") or {}
    return {"integration": str(g.get("integration_branch") or DEFAULT_GIT["integration_branch"]), "release": str(g.get("release_branch") or DEFAULT_GIT["release_branch"])}


def feature_branch(fid, title):
    slug = re.sub(r"[^a-z0-9]+", "-", str(title).lower()).strip("-")[:30].strip("-")
    return f"feature/{fid}" + (f"-{slug}" if slug else "")


def _code_todo(ctx, run, feat, repo, inputs):
    gf = git_flow()
    branch = feature_branch(feat["id"], feat["title"])
    ctx["agent_todo"].append({
        "op": "factory.code", "run": run, "feature": feat["id"], "title": feat["title"], "repo": repo, "load_skills": [CODE_SKILL],
        "git": {"branch": branch, "base": gf["integration"], "integration": gf["integration"], "release": gf["release"]},
        "scope_ask": {"question": f"How big should the {branch} -> {gf['integration']} PR be?",
                      "options": ["one leaf feature, checks clean (Recommended)", "one job card", "custom scope"]},
        "inputs": inputs,
        "how": f"Before any code, ask the user how big the {branch} -> {gf['integration']} PR should be (scope_ask; AskUserQuestion, recommended option first; "
               "if the user answered before, put that answer first). Record the answer in the decision log, and when that scope is met and the checks are clean report factory.code.verify. "
               f"Check the repo exists. Prepare the repo first (once per requirement; skip what is already there): write docs/plan.md from the Final Spec ({inputs.get('final_spec')}; its sections are the plan.md sections: "
               "Status, Goal, Scope and non-goals, Acceptance criteria, Constraints and assumptions, Decision log, Known shortcuts, To clarify, then add Design from the architecture) "
               f"and copy the feature list ({inputs.get('feature_list')}) to docs/feature_list.json; without them {CODE_SKILL} stages 3-5 and code-sanity-security-check stop. "
               f"Load {CODE_SKILL} and do stages 3-5 (develop, test, verify) inside the repo for this feature only; "
               "stages 1-2 are already done: build from the Final Spec, the listed acceptance criteria and the architecture. "
               "Write docs/verification.md in the repo, then report with factory.code.verify "
               "(tests passed/failed, coverage, lint = {tool, error, warning} (Ruff first), semgrep error/warning or null if not run, security blockers, verification_path). "
               f"Pass needs: tests failed = 0, lint errors = 0, semgrep errors = 0, security blockers = 0, coverage >= {MIN_COVERAGE} if reported. "
               f"Git: work on the feature branch {branch}, cut from {gf['integration']}; if {gf['integration']} does not exist yet, ask the user before creating it from {gf['release']} or pushing it. "
               f"Never commit straight to {gf['integration']} or {gf['release']}. Do not show the PR card before the verification passes: when it passes you get a factory.code.pr todo; then show the PR job card with /{PR_SKILL} and wait for the user's approval before code-complete."})


@op("factory.code.start")
def code_start(cx, o, ctx):
    need(o, "feature")
    feat = _feature(cx, o["feature"])
    check_expect(ctx, o, feat)
    fid = feat["id"]
    kids = [r[0] for r in cx.execute("SELECT id FROM features WHERE parent_id=?", (fid,))]
    if kids:
        raise OpError(f"{fid} has sub-features ({', '.join(kids)}); only leaf features can be developed")
    rid = _req_of(cx, fid)
    if rid is None:
        raise OpError(f"{fid} is not part of a requirement's Feature Map (no Software Factory requirement owns it)")
    pending = [n for (n, st) in cx.execute("SELECT step, status FROM cf_steps WHERE req_id=? ORDER BY step", (rid,)) if st != "done"]
    if pending:
        raise OpError(f"{rid} Step {pending[0]} is not done yet; all of Steps 1-8 must be done before developing its features")
    undone = [r[0] for r in cx.execute("SELECT d.depends_on FROM feature_deps d JOIN features p ON p.id=d.depends_on "
                                       "WHERE d.feature_id=? AND p.status<>'done' ORDER BY d.depends_on", (fid,))]
    if undone:
        raise OpError(f"{fid} depends on features that are not done yet: {', '.join(undone)}")
    inputs = _inputs(cx, rid, fid)
    running = cx.execute("SELECT * FROM cf_code_runs WHERE feature_id=? AND status='running'", (fid,)).fetchone()
    if running:                                                       # resume the same run
        out = []
        repo = (o.get("repo") or "").strip() or running["repo"]
        if repo != running["repo"]:
            cx.execute("UPDATE cf_code_runs SET repo=? WHERE id=?", (repo, running["id"]))
            out.append(chg(_entity(running["id"]), "factory.code.repo", f"run repo changed to {repo}", "repo", running["repo"], repo))
        ctx["outputs"].append({"op": "factory.code.start", "run": running["id"], "resumed": True})
        _code_todo(ctx, running["id"], feat, repo, inputs)
        return out
    if feat["status"] == "done":
        raise OpError(f"{fid} is already done; reopen it with feature.set status=doing before running it again")
    repo = _repo(o, cx)
    if not repo:
        _need_repo_todo(ctx, f"develop {fid}", feature=fid)
        return []
    cur = cx.execute("INSERT INTO cf_code_runs(req_id, feature_id, repo) VALUES (?,?,?)", (rid, fid, repo))
    run = cur.lastrowid
    out = [chg(_entity(run), "factory.code.start", f"started developing {fid} {feat['title']} in {repo}", "status", None, "running")]
    out += ops_feature.feature_set(cx, {"op": "feature.set", "id": fid, "status": "doing"}, ctx)
    ctx["outputs"].append({"op": "factory.code.start", "run": run, "resumed": False})
    _code_todo(ctx, run, feat, repo, inputs)
    return out


@op("factory.code.verify")
def code_verify(cx, o, ctx):
    need(o, "tests", "verification_path")
    run = _run_for(cx, o, "running")
    check_expect(ctx, o, run)
    if run["status"] != "running":
        raise OpError(f"run {run['id']} is already {run['status']}")
    t = o["tests"]
    if not isinstance(t, dict):
        raise OpError("tests must be an object {passed, failed}")
    tests = {"passed": _count(t.get("passed"), "tests.passed"), "failed": _count(t.get("failed"), "tests.failed")}
    cov = o.get("coverage")
    if cov is not None and (isinstance(cov, bool) or not isinstance(cov, (int, float)) or not 0 <= cov <= 100):
        raise OpError("coverage must be a number from 0 to 100, or null when not reported")
    lint = o.get("lint")
    if lint is not None:
        if not isinstance(lint, dict) or not str(lint.get("tool") or "").strip():
            raise OpError("lint must be {tool, error, warning} (for example the tool ruff), or null when no linter was run")
        lint = {"tool": str(lint["tool"]).strip(), "error": _count(lint.get("error"), "lint.error"), "warning": _count(lint.get("warning", 0), "lint.warning")}
    sg = o.get("semgrep")
    if sg is not None:
        if not isinstance(sg, dict):
            raise OpError("semgrep must be {error, warning}, or null when it was not run")
        sg = {"error": _count(sg.get("error"), "semgrep.error"), "warning": _count(sg.get("warning", 0), "semgrep.warning")}
    sec = o.get("security")
    sec = sec.get("blockers") if isinstance(sec, dict) else sec
    sec = _count(sec, "security (blocker count)")
    path = str(o["verification_path"]).strip()
    if not path or path.startswith("/") or ".." in path.replace("\\", "/").split("/"):
        raise OpError("verification_path must be a path inside the repo (relative, no ..)")
    fails = []
    if tests["failed"]:
        fails.append({"type": "tests", "value": tests["failed"], "need": 0})
    if lint is not None and lint["error"]:
        fails.append({"type": "lint", "value": lint["error"], "need": 0})
    if sg is not None and sg["error"]:
        fails.append({"type": "semgrep", "value": sg["error"], "need": 0})
    if sec:
        fails.append({"type": "security", "value": sec, "need": 0})
    if cov is not None and cov < MIN_COVERAGE:
        fails.append({"type": "coverage", "value": cov, "need": MIN_COVERAGE})
    res = {"tests": tests, "coverage": cov, "lint": lint, "semgrep": sg, "security": sec, "failures": fails, "notes": o.get("notes")}
    ent = _entity(run["id"])
    if not fails:
        cx.execute("UPDATE cf_code_runs SET status='passed', results=?, verification_path=?, finished_at=datetime('now','localtime') WHERE id=?",
                   (json.dumps(res, ensure_ascii=False), path, run["id"]))
        ctx["outputs"].append({"op": "factory.code.verify", "run": run["id"], "passed": True})
        ctx["agent_todo"].append({
            "op": "factory.code.pr", "run": run["id"], "feature": run["feature_id"], "repo": run["repo"], "load_skills": [PR_SKILL],
            "git": {"from": feature_branch(run["feature_id"], _feature(cx, run["feature_id"])["title"]), "to": git_flow()["integration"], "release": git_flow()["release"]},
            "how": f"Load {PR_SKILL} (/{PR_SKILL}) and show one PR job card for this feature in the chat (one leaf feature = one PR): side-by-side diff, "
                   "a short description, steps diff for backend or page before/after for frontend. Wait for the user to approve; "
                   "run factory.code.complete only after the approval. "
                   f"The PR goes {feature_branch(run['feature_id'], _feature(cx, run['feature_id'])['title'])} -> {git_flow()['integration']}: after the user approves, merge it into {git_flow()['integration']} and do nothing with {git_flow()['release']}."})
        return [chg(ent, "factory.code.verify", f"verification passed for {run['feature_id']} ({tests['passed']} tests)", "status", "running", "passed")]
    cx.execute("UPDATE cf_code_runs SET results=?, verification_path=? WHERE id=?", (json.dumps(res, ensure_ascii=False), path, run["id"]))
    ctx["outputs"].append({"op": "factory.code.verify", "run": run["id"], "passed": False})
    ctx["agent_todo"].append({"op": "factory.code.fix", "run": run["id"], "feature": run["feature_id"], "failures": fails,
                              "how": "Fix every failing item in the repo, rerun the checks and report again with factory.code.verify."})
    return [chg(ent, "factory.code.verify", f"verification failed for {run['feature_id']}: " + ", ".join(f["type"] for f in fails))]


@op("factory.code.complete")
def code_complete(cx, o, ctx):
    run = _run_for(cx, o, "passed") if o.get("run") in (None, "") else _run(cx, o["run"])
    check_expect(ctx, o, run)
    if run["status"] != "passed":
        raise OpError(f"run {run['id']} has not passed verification (status {run['status']}); report a passing factory.code.verify first")
    out = []
    for (tid,) in cx.execute("SELECT task_id FROM feature_tasks WHERE feature_id=? ORDER BY task_id", (run["feature_id"],)).fetchall():
        if cx.execute("SELECT status FROM tasks WHERE id=?", (tid,)).fetchone()[0] != "done":
            out += ops_task.task_set(cx, {"op": "task.set", "id": tid, "status": "done"}, ctx)
    if _feature(cx, run["feature_id"])["status"] != "done":
        out += ops_feature.feature_set(cx, {"op": "feature.set", "id": run["feature_id"], "status": "done"}, ctx)
    rid = _req_of(cx, run["feature_id"])
    leaves = [r[0] for r in cx.execute("SELECT f.id FROM cf_links l JOIN features f ON f.id=l.ref WHERE l.req_id=? AND l.kind='feature' "
                                       "AND NOT EXISTS (SELECT 1 FROM features c WHERE c.parent_id=f.id)", (rid,))]
    if leaves and all(_feature(cx, f)["status"] == "done" for f in leaves):
        gf = git_flow()
        ctx["agent_todo"].append({"op": "factory.release.ask", "requirement": rid, "git": {"from": gf["integration"], "to": gf["release"]},
                                  "how": f"Every feature of {rid} is done and merged into {gf['integration']}. Ask the user (one question, recommend waiting if they have not said otherwise) whether to open the "
                                         f"release PR {gf['integration']} -> {gf['release']} now. Do not open or merge it unless the user says yes. If yes: run factory.release.request."})
    return out


@op("factory.release.request", "R")
def release_request(cx, o, ctx):
    gf = git_flow()
    repo = _repo(o, cx)
    if not repo:
        _need_repo_todo(ctx, "release", release=True)
        return []
    done = [{"id": f["id"], "title": f["title"]} for f in common.fetch(cx, "SELECT id, title FROM features WHERE status='done' AND id NOT IN (SELECT DISTINCT parent_id FROM features WHERE parent_id IS NOT NULL) ORDER BY id")]
    ctx["agent_todo"].append({"op": "factory.release", "repo": repo, "load_skills": [PR_SKILL], "git": {"from": gf["integration"], "to": gf["release"]}, "features": done,
                              "how": f"Load {PR_SKILL} and show ONE release PR card {gf['integration']} -> {gf['release']}: the list of features in this release (feature id, AC ids, one sentence, +lines -lines; "
                                     "no hunks, an expand button per feature), the merged steps diff, and the check evidence. Check first that the two branches exist and that "
                                     f"{gf['integration']} has commits {gf['release']} does not; if not, tell the user why and stop. Merge only after the user approves the card. This is a release: never force-push, never skip the checks."})
    return []


# ---------- Code Review with Eng. ----------
def _scope(cx, scope):
    scope = str(scope).strip()
    if scope == "project":
        return scope
    if not SCOPE_RE.fullmatch(scope):
        raise OpError("scope must be a feature id such as F1-2, or project")
    _feature(cx, scope)
    return scope


@op("factory.walkthrough.request", "R")
def walkthrough_request(cx, o, ctx):
    need(o, "scope")
    scope = _scope(cx, o["scope"])
    repo = _repo(o, cx)
    if not repo:
        _need_repo_todo(ctx, f"walkthrough {scope}", scope=scope)
        return []
    feats = [r[0] for r in cx.execute("SELECT id FROM features ORDER BY id")] if scope == "project" else [scope]
    ctx["agent_todo"].append({
        "op": "factory.walkthrough", "scope": scope, "repo": repo, "features": feats, "path": f"specs/walkthroughs/{scope}.md",
        "how": "Read the repo along the Feature Map and write a walkthrough that helps an engineer learn the codebase: suggested reading order, "
               "files and key functions, data flow, the acceptance criteria and tests that cover it, and known trade-offs. "
               "Do not run tests, Semgrep or a security review. Save it with factory.walkthrough.save (scope, text, repo, repo_commit = HEAD of the repo)."})
    return []


@op("factory.walkthrough.save")
def walkthrough_save(cx, o, ctx):
    need(o, "scope", "text")
    scope = _scope(cx, o["scope"])
    text = o["text"]
    rel = f"specs/walkthroughs/{scope}.md"
    row = cx.execute("SELECT * FROM cf_walkthroughs WHERE scope=?", (scope,)).fetchone()
    check_expect(ctx, o, row if row is not None else {"version": 0})
    p = common.abspath(rel)
    if p.exists() and not o.get("force"):
        if row is None or common.file_hash(rel) != row["hash"]:
            raise OpError(f"the walkthrough {rel} was edited by hand (or is not recorded); add force=true to overwrite it")
    h = common.text_hash(text)
    repo = (o.get("repo") or "").strip() or (row["repo"] if row else None) or default_repo(cx)
    commit = o.get("repo_commit") or (row["repo_commit"] if row else None)
    ops_factory._queue(ctx, rel, text)
    if row is not None and row["hash"] == h:
        return []
    if row is None:
        cx.execute("INSERT INTO cf_walkthroughs(scope, path, hash, version, repo, repo_commit) VALUES (?,?,?,?,?,?)", (scope, rel, h, 1, repo, commit))
        ver = 1
    else:
        ver = row["version"] + 1
        cx.execute("UPDATE cf_walkthroughs SET hash=?, version=?, repo=?, repo_commit=?, updated_at=datetime('now','localtime') WHERE scope=?",
                   (h, ver, repo, commit, scope))
    return [chg(f"WT:{scope}", "factory.walkthrough.save", f"saved walkthrough {scope} v{ver}", "version", row["version"] if row else None, ver)]


# ---------- Code map (output of the understand-codebase skill) ----------
CODEGRAPH_PATH = "specs/codegraph/code-graph.json"


@op("factory.codegraph.request", "R")
def codegraph_request(cx, o, ctx):
    repo = _repo(o, cx)
    if not repo:
        _need_repo_todo(ctx, "code map")
        return []
    ctx["agent_todo"].append({
        "op": "factory.codegraph", "repo": repo, "path": CODEGRAPH_PATH, "load_skills": ["understand-codebase"],
        "how": "Load the understand-codebase skill and run it in the repo: scan.py, imports.py, read every .py file and write its description, "
               "then validate.py. It writes .codegraph/code-graph.json (format code-graph/1). Do not run tests, Semgrep or a security review. "
               "Save the result with factory.codegraph.save (text = the content of code-graph.json)."})
    return []


@op("factory.codegraph.save")
def codegraph_save(cx, o, ctx):
    need(o, "text")
    try:
        g = json.loads(o["text"])
    except ValueError as e:
        raise OpError(f"the code map is not valid JSON: {e}")
    if not isinstance(g, dict) or g.get("format") != "code-graph/1":
        raise OpError("the code map must be a code-graph/1 JSON file (the output of the understand-codebase skill)")
    nodes, edges = g.get("nodes"), g.get("edges")
    if not isinstance(nodes, list) or not nodes or not isinstance(edges, list):
        raise OpError("the code map needs a non-empty nodes list and an edges list")
    ids = {n.get("id") for n in nodes if isinstance(n, dict)}
    bad = [e for e in edges if not isinstance(e, dict) or e.get("source") not in ids or e.get("target") not in ids]
    if bad:
        raise OpError(f"{len(bad)} edge(s) point to a file that is not in nodes")
    h = common.text_hash(o["text"])
    p = common.abspath(CODEGRAPH_PATH)
    if p.exists() and common.file_hash(CODEGRAPH_PATH) == h:
        return []
    ops_factory._queue(ctx, CODEGRAPH_PATH, o["text"])
    repo = (o.get("repo") or "").strip() or default_repo(cx) or "-"
    return [chg("CG:project", "factory.codegraph.save", f"saved code map: {len(nodes)} files, {len(edges)} imports ({repo}, {(g.get('project') or {}).get('gitCommit') or 'no commit'})",
                "hash", None, h)]


# ---------- Skills Diagnosis ----------
@op("factory.skilldiag.add")
def skilldiag_add(cx, o, ctx):
    need(o, "name", "source", "diagnosis")
    nums = [int(r[0][3:]) for r in cx.execute("SELECT id FROM cf_skill_diagnoses")]
    sid = f"SD-{max(nums, default=0) + 1}"
    folder = f"specs/skill-diagnoses/{sid}"
    ops_factory._queue(ctx, f"{folder}/source.md", o["source"])
    ops_factory._queue(ctx, f"{folder}/diagnosis.md", o["diagnosis"])
    cx.execute("INSERT INTO cf_skill_diagnoses(id, name, source_hash, diagnosis_hash, path) VALUES (?,?,?,?,?)",
               (sid, o["name"], common.text_hash(o["source"]), common.text_hash(o["diagnosis"]), folder + "/"))
    ctx["outputs"].append({"op": "factory.skilldiag.add", "id": sid})
    return [chg(sid, "factory.skilldiag.add", f"diagnosed skill \"{o['name']}\" as {sid}")]
