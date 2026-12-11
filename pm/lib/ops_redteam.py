"""Software Factory: Error Analysis, Red Team card ops (cf_red_team).

  factory.redteam.request   (R) ask Claude to red-team a repo: returns an agent_todo, or asks for a repo when none is set
  factory.redteam.save      (W) record one run: the report file, the self-reported test results and the failure taxonomy
  factory.redteam.rerun     (W) record a regression re-run of the same attack tests after fixes

The agent follows the red-team-error-analysis skill in the target repo (attack tests in tests/red_team/, never touching the code under test)
and runs the tests there. These ops only record what it reports; the numbers are self-reported.
"""
import json

import common
import ops_code
import ops_factory
from ops import OpError, chg, need, op

SKILL = "red-team-error-analysis"
ANALYSIS_SKILL = "fail-cases-error-analysis"


def _run(cx, rid):
    rid = str(rid).strip()
    if rid.isdigit():
        rid = f"RT-{rid}"
    row = cx.execute("SELECT * FROM cf_red_team WHERE id=?", (rid,)).fetchone()
    if row is None:
        raise OpError(f"red-team run {rid} not found")
    return row


def _tests(t, what="tests"):
    if not isinstance(t, dict):
        raise OpError(f"{what} must be an object {{total, failed}}")
    total, failed = ops_code._count(t.get("total"), f"{what}.total"), ops_code._count(t.get("failed"), f"{what}.failed")
    if total < 1:
        raise OpError(f"{what}.total must be at least 1: the attack tests have to be run in the codebase")
    if failed > total:
        raise OpError(f"{what}.failed ({failed}) is larger than {what}.total ({total})")
    return total, failed


@op("factory.redteam.request", "R")
def redteam_request(cx, o, ctx):
    need(o, "scope")
    scope = ops_code._scope(cx, o["scope"])
    repo = ops_code._repo(o, cx)
    if not repo:
        ops_code._need_repo_todo(ctx, f"red team {scope}", scope=scope)
        return []
    feats = [r[0] for r in cx.execute("SELECT id FROM features ORDER BY id")] if scope == "project" else [scope]
    item = {"op": "factory.redteam", "scope": scope, "repo": repo, "features": feats, "load_skills": [SKILL, ANALYSIS_SKILL],
            "how": f"Load {SKILL} and follow it in the repo: ask what is missing (test framework and how to run it, a safe test environment), read the code, "
                   "list the attack surface, build the attack matrix and have the user confirm it before writing tests. Write the attack tests only under tests/red_team/ "
                   "(never change the code under test, no real data, no production, no external systems), run them, rerun every failure 3 times, hand the failures to "
                   f"{ANALYSIS_SKILL}, and write docs/red_team_report.md. Then record the run with factory.redteam.save (scope, text = the report, repo, repo_commit = HEAD, "
                   "tests {total, failed}, test_command, failure_types [{name, count}], fail_cases = the text of docs/red_team/fail_cases.json when there are failures). "
                   "Say plainly that zero failures does not mean the code is safe. Fix nothing without asking the user."}
    if scope != "project":
        rid = ops_code._req_of(cx, scope)
        if rid:
            item["inputs"] = ops_code._inputs(cx, rid, scope)
    ctx["agent_todo"].append(item)
    return []


@op("factory.redteam.save")
def redteam_save(cx, o, ctx):
    need(o, "scope", "text", "tests", "test_command")
    scope = ops_code._scope(cx, o["scope"])
    total, failed = _tests(o["tests"])
    cmd = str(o["test_command"]).strip()
    if not cmd:
        raise OpError("test_command is empty: say how the attack tests were run")
    types = o.get("failure_types") or []
    if not isinstance(types, list):
        raise OpError("failure_types must be a list of {name, count}")
    clean = [{"name": str(t.get("name", "")).strip(), "count": ops_code._count(t.get("count"), "failure_types.count")} for t in types]
    if any(not t["name"] for t in clean):
        raise OpError("every failure type needs a name")
    if failed == 0 and clean:
        raise OpError("failure_types given but tests.failed is 0")
    nums = [int(r[0][3:]) for r in cx.execute("SELECT id FROM cf_red_team")]
    rid = f"RT-{max(nums, default=0) + 1}"
    folder = f"specs/red-team/{rid}"
    ops_factory._queue(ctx, f"{folder}/report.md", o["text"])
    cases = o.get("fail_cases")
    cases_path = None
    if cases:
        if failed == 0:
            raise OpError("fail_cases given but tests.failed is 0")
        cases_path = f"{folder}/fail_cases.json"
        ops_factory._queue(ctx, cases_path, cases)
    repo = (o.get("repo") or "").strip() or ops_code.default_repo(cx)
    cx.execute("INSERT INTO cf_red_team(id, scope, repo, repo_commit, total, failed, test_command, failure_types, report_path, report_hash, cases_path) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
               (rid, scope, repo, o.get("repo_commit"), total, failed, cmd, json.dumps(clean, ensure_ascii=False) if clean else None,
                f"{folder}/report.md", common.text_hash(o["text"]), cases_path))
    ctx["outputs"].append({"op": "factory.redteam.save", "id": rid})
    return [chg(rid, "factory.redteam.save", f"red team {scope}: {total} attack tests, {failed} failed", "failed", None, failed)]


@op("factory.redteam.rerun")
def redteam_rerun(cx, o, ctx):
    need(o, "run", "tests")
    row = _run(cx, o["run"])
    total, failed = _tests(o["tests"])
    now = cx.execute("SELECT datetime('now','localtime')").fetchone()[0]
    reruns = common.jload(row["reruns"], [])
    reruns.append({"at": now, "total": total, "failed": failed})
    cx.execute("UPDATE cf_red_team SET reruns=? WHERE id=?", (json.dumps(reruns), row["id"]))
    return [chg(row["id"], "factory.redteam.rerun", f"re-ran the attack tests of {row['id']}: {failed} of {total} failed", "reruns", len(reruns) - 1, len(reruns))]
