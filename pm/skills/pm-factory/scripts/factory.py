#!/usr/bin/env python3
"""factory.py: the Software Factory flow (requirement -> ... -> Job Cards). Every write command is a batch of one op, written to the .db through ops.apply_batch.

  status [--req R-1]                         progress overview (read-only)
  context --req R-1 --step 4                 the material for this step (Markdown, read-only)
  req-add --title T [--body-file F | --body TEXT]      req-set --id R-1 [--title T] [--status active|done|archived]
  start|reopen|run --req R-1 --step N        start / reopen / ask Claude to do this step (only returns an agent_todo)
  skills --req R-1 --step N --set a,b        set the skills this step uses
  save --req R-1 --step 1|4|6 [--file F | --text T | stdin | --from-spec] [--applies 1,2]
  done --req R-1 --step N [--force]
  ask --req R-1 --question Q [--options a,b] [--recommend R]    answer --req R-1 --seq N --answer A    skip --req R-1 --seq N
  ac-add --req R-1 --kind feature|system --text T --steps "a|b|c" --checker code|llm_rubric|human [--rubric '{"pass":..,"fail":..,"unknown":..}'] --from Goal,Context [--confirmed]
  ac-set --req R-1 --id F01 [--text T] [--kind K] [--status S] [--steps ..] [--checker ..] [--rubric ..] [--from ..]
  ac-confirm --req R-1 [--ids F01,S01]     ac-remove --req R-1 --id F01
  review-add --req R-1 --body B [--severity must|should|nit] [--skill S] [--round new|N] | --clean     review-set --req R-1 --id N --status adopted|dismissed
  approve --req R-1 --gate spec|design
  map-set|arch-set|jobs-set --req R-1 --file F.json [--replace] [--start YYYY-MM-DD]
  code-repo --repo X [--expect OLD]          set the project's default repo
  code-start --feature F1-2 [--repo X]       start (or resume) developing a leaf feature; returns an agent_todo for ryan-coding-skills
  code-verify --feature F1-2 | --run N --file result.json     record the agent's self-reported verification result
  code-complete --feature F1-2 | --run N     mark the job cards and the feature done (the run must have passed)
  walkthrough-request --scope F1-2|project [--repo X]     ask for a codebase walkthrough (agent_todo)
  walkthrough-save --scope S --file F.md [--repo X] [--repo-commit SHA] [--force]
  codegraph-request [--repo X]                     ask for the code map of the repo (understand-codebase skill; agent_todo)
  codegraph-save --file code-graph.json [--repo X]     record the code map (specs/codegraph/code-graph.json)
  release-request [--repo X]                     ask for the release PR card integration branch (dev) -> release branch (main); only when the user asks or says yes to the question (agent_todo)
  proto-request --scope F1-2|project [--kind frontend|backend]   ask for the prototype (front end) or the business-process flowchart (back end) shown above the Feature Map (agent_todo)
  proto-save --scope S --kind frontend --title T --file prototype.html [--summary S]   |   --kind backend --file workflow.json   record it (specs/prototypes/<scope>/<kind>/)
  pack-request [--project DIR]                           ask Claude to pack the codebase with the pack-deploy-to-onprem skill (agent_todo)
  pack-save --name N --package N-package.md --expand expand_deploy.py [--meta summary.json]   record the two output files (shown on the Handoff page)
  debuglog-request --file LOG.txt [--repo X] [--title T]   store a pasted log and ask Claude for the cause (agent_todo)
  debuglog-save --id DL-1 --file analysis.md --cause "..." [--repo X] [--repo-commit SHA]   record the cause analysis
  comparison-request [--repo X] [--topic T]            ask for a comparison test (failure-analysis-comparison-experiment skill; agent_todo)
  comparison-save [--id CP-1] [--title T] --file report.md [--status draft|final] [--verdict V] [--repo X] [--repo-commit SHA]
  redteam-request --scope F1-2|project [--repo X]      ask Claude to red-team the repo (agent_todo; asks for a repo when none is set)
  redteam-save --scope S --file report.md --results result.json [--fail-cases F]     record a run (tests are run in the repo by Claude)
  redteam-rerun --run RT-1 --total N --failed M        record a regression re-run of the same attack tests
  skilldiag-add --name N --source F --diagnosis F          record one skill diagnosis (files under specs/skill-diagnoses/)
  parse "Start Step 2"                       chat shortcut -> ops JSON (parses only, writes nothing). Chinese chat words work too.
When --req is left out, the only active requirement is used. Exit codes: 0 success, 1 validation failure, 2 system error.
"""
import argparse
import json
import re
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parents[3] / "lib"
sys.path.insert(0, str(LIB))
import common  # noqa: E402
import factorycore  # noqa: E402


def default_req(cx, given):
    if given:
        return given
    order = "ORDER BY CAST(substr(id,3) AS INTEGER)"
    rows = [r[0] for r in cx.execute(f"SELECT id FROM cf_requirements WHERE status='active' {order}")]
    if not rows:                                   # all done: if there is only one requirement, use it
        rows = [r[0] for r in cx.execute(f"SELECT id FROM cf_requirements {order}")]
    if len(rows) == 1:
        return rows[0]
    raise SystemExit(json.dumps({"ok": False, "errors": ["%d candidate requirements, pick one with --req: %s" % (len(rows), ", ".join(rows) or "(none)")]}, ensure_ascii=False))


STEP_WORD = r"(?:step|\u6b65\u9a5f|\u7b2c)\s*(\d)\s*(?:\u6b65)?"


def parse_text(text):
    """Chat shortcuts, one per line; lines that cannot be parsed are listed in unparsed. Chinese chat words are written as unicode escapes so the source stays English. A missing requirement id is req="@", replaced by the caller with the default requirement."""
    ops, bad = [], []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        req = "@"
        m = re.match(r"(R-\d+)\s*[:\uff1a,\uff0c]?\s*(.*)", s)
        if m:
            req, s = m.group(1), m.group(2)
        low = s.lower()
        if m := re.fullmatch(r"(?:\u958b\u59cb|start)\s*" + STEP_WORD, low):
            ops.append({"op": "factory.step.start", "req": req, "step": int(m.group(1))})
        elif m := re.fullmatch(r"(?:\u91cd\u65b0\u958b\u555f|\u91cd\u958b|reopen)\s*" + STEP_WORD, low):
            ops.append({"op": "factory.step.reopen", "req": req, "step": int(m.group(1))})
        elif m := re.fullmatch(STEP_WORD + r"\s*(?:\u5b8c\u6210|done)", low):
            ops.append({"op": "factory.step.done", "req": req, "step": int(m.group(1))})
        elif m := re.fullmatch(STEP_WORD + r"\s*(?:\u6280\u80fd|skills?)\s*[:\uff1a]?\s*(.*)", low):
            raw = re.fullmatch(r".*?(?:\u6280\u80fd|[sS]kills?)\s*[:\uff1a]?\s*(.*)", s).group(1)
            ops.append({"op": "factory.step.skills", "req": req, "step": int(m.group(1)),
                        "skills": [x.strip() for x in re.split(r"[,\uff0c\u3001]", raw) if x.strip()]})
        elif m := re.fullmatch(r"((?:ac-\d+|[fs]\d{2,}))\s*(\u78ba\u8a8d|\u4e1f\u68c4|\u5f85\u78ba\u8a8d)", low):
            ops.append({"op": "factory.ac.set", "req": req, "id": m.group(1).upper(), "status": {"\u78ba\u8a8d": "confirmed", "\u4e1f\u68c4": "dropped", "\u5f85\u78ba\u8a8d": "proposed"}[m.group(2)]})
        elif m := re.fullmatch(r"(confirm|drop)\s+((?:ac-\d+|[fs]\d{2,}))", low):
            ops.append({"op": "factory.ac.set", "req": req, "id": m.group(2).upper(), "status": {"confirm": "confirmed", "drop": "dropped"}[m.group(1)]})
        elif re.fullmatch(r"(?:\u78ba\u8a8d\u5168\u90e8\u9a57\u6536\u6a19\u6e96|\u78ba\u8a8d\u6240\u6709\u9a57\u6536\u6a19\u6e96|confirm all(?: criteria)?)", low):
            ops.append({"op": "factory.ac.confirm", "req": req, "ids": "all"})
        elif m := re.fullmatch(r"(?:\u5efa\u8b70|review|suggestion|finding)\s*#?(\d+)\s*(\u63a1\u7d0d|\u7565\u904e|\u5f85\u8655\u7406)", low):
            ops.append({"op": "factory.review.set", "req": req, "id": int(m.group(1)), "status": {"\u63a1\u7d0d": "adopted", "\u7565\u904e": "dismissed", "\u5f85\u8655\u7406": "open"}[m.group(2)]})
        elif m := re.fullmatch(r"(adopt|dismiss|reopen)\s+(?:review|suggestion|finding)\s*#?(\d+)", low):
            ops.append({"op": "factory.review.set", "req": req, "id": int(m.group(2)), "status": {"adopt": "adopted", "dismiss": "dismissed", "reopen": "open"}[m.group(1)]})
        elif m := re.fullmatch(r"(?:\u8df3\u904e|\u7565\u904e|skip)\s*q(\d+)", low):
            ops.append({"op": "factory.qa.skip", "req": req, "seq": int(m.group(1))})
        elif m := re.fullmatch(r"q(\d+)\s*(?:\u7b54|\u56de\u7b54|answer)\s*[:\uff1a]\s*(.+)", s, re.I):
            ops.append({"op": "factory.qa.answer", "req": req, "seq": int(m.group(1)), "answer": m.group(2).strip()})
        elif re.fullmatch(r"(?:approve|\u6838\u51c6)\s*(?:final\s*)?(?:spec|\u898f\u683c)", low):
            ops.append({"op": "factory.approve", "req": req, "gate": "spec"})
        elif re.fullmatch(r"(?:approve|\u6838\u51c6)\s*(?:the\s*)?(?:design|\u8a2d\u8a08|architecture|\u67b6\u69cb|feature\s*map)", low):
            ops.append({"op": "factory.approve", "req": req, "gate": "design"})
        elif m := re.fullmatch(r"(?:\u958b\u767c|develop)\s+(f\d+(?:-\d+)*)", low):
            ops.append({"op": "factory.code.start", "feature": m.group(1).upper()})
        elif m := re.fullmatch(r"(?:\u5b8c\u6210|complete|finish)\s+(f\d+(?:-\d+)*)", low):
            ops.append({"op": "factory.code.complete", "feature": m.group(1).upper()})
        elif m := re.fullmatch(r"repo\s*(?:\u8a2d\u70ba|\u8a2d\u5b9a\u70ba|set to|=|:|\uff1a)\s*(\S.*)", s, re.I) or re.fullmatch(r"set repo\s*(?:to)?\s*(\S.*)", s, re.I):
            ops.append({"op": "factory.code.repo.set", "repo": m.group(1).strip()})
        elif m := re.fullmatch(r"(?:\u5c0e\u8b80|walkthrough)\s+(f\d+(?:-\d+)*|project)", low):
            ops.append({"op": "factory.walkthrough.request", "scope": m.group(1) if m.group(1) == "project" else m.group(1).upper()})
        elif re.fullmatch(r"(?:release|release pr|release dev to (?:main|master)|\u767c\u5e03|\u4e0a\u7dda)", low):
            ops.append({"op": "factory.release.request"})
        elif m := re.fullmatch(r"(?:prototype|\u539f\u578b|workflow|\u6d41\u7a0b\u5716)\s+(f\d+(?:-\d+)*|project)", low):
            ops.append({"op": "factory.proto.request", "scope": m.group(1) if m.group(1) == "project" else m.group(1).upper()})
        elif re.fullmatch(r"(?:pack(?: the)?(?: codebase| project)?(?: for| to)?(?: on-?prem(?:ises)?)?|handoff|\u6253\u5305(?:\u5230\u5167\u7db2)?)", low):
            ops.append({"op": "factory.pack.request"})
        elif re.fullmatch(r"(?:comparison[ -]test|a/?b[ -]comparison|\u6bd4\u8f03\u6e2c\u8a66)", low):
            ops.append({"op": "factory.comparison.request"})
        elif re.fullmatch(r"(?:code[ -]?map|codegraph|understand[ -]codebase|\u7a0b\u5f0f\u5730\u5716)", low):
            ops.append({"op": "factory.codegraph.request"})
        elif m := re.fullmatch(r"(?:\u7d05\u8ecd|red[ -]?team)\s+(f\d+(?:-\d+)*|project)", low):
            ops.append({"op": "factory.redteam.request", "scope": m.group(1) if m.group(1) == "project" else m.group(1).upper()})
        elif m := re.fullmatch(r"(?:\u65b0\u589e\u9700\u6c42|new requirement)\s*[:\uff1a]\s*(.+)", s, re.I):
            ops.append({"op": "factory.req.add", "title": m.group(1).strip()})
        else:
            bad.append(line)
    return ops, bad


def _read_json(path):
    raw = Path(path).read_text(encoding="utf-8") if path else sys.stdin.read()
    return json.loads(raw)


def _read_text(path):
    with open(path, encoding="utf-8", newline="") as f:                 # keep the text verbatim (no newline translation)
        return f.read()


def _run_ref(a):
    if a.run is not None:
        return {"run": a.run}
    if a.feature:
        return {"feature": a.feature}
    raise SystemExit(json.dumps({"ok": False, "errors": ["give --run N or --feature F"]}))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def P(name, *flags, **kw):
        p = sub.add_parser(name)
        p.add_argument("--actor", default="cli")
        p.add_argument("--dry-run", action="store_true")
        for f in flags:
            if isinstance(f, tuple):
                p.add_argument(f[0], **f[1])
            else:
                p.add_argument(f)
        return p
    REQ, STEP = ("--req", {}), ("--step", {"type": int})
    P("status", REQ, ("--json", {"action": "store_true"}))
    P("context", REQ, ("--step", {"type": int, "required": True}))
    P("req-add", "--title", "--body", "--body-file")
    P("req-set", "--id", "--title", "--status")
    for n in ("start", "reopen", "run"):
        P(n, REQ, ("--step", {"type": int, "required": True}), ("--note", {}))
    P("skills", REQ, ("--step", {"type": int, "required": True}), ("--set", {"required": True}))
    P("save", REQ, ("--step", {"type": int, "required": True}), "--file", "--text", ("--from-spec", {"action": "store_true"}), "--applies")
    P("done", REQ, ("--step", {"type": int, "required": True}), ("--force", {"action": "store_true"}))
    P("ask", REQ, ("--question", {"required": True}), "--options", "--recommend")
    P("answer", REQ, ("--seq", {"type": int, "required": True}), ("--answer", {"required": True}))
    P("skip", REQ, ("--seq", {"type": int, "required": True}))
    P("ac-add", REQ, ("--kind", {"required": True}), ("--text", {"required": True}), "--steps", "--checker", "--rubric", ("--from", {"dest": "src"}), ("--confirmed", {"action": "store_true"}))
    P("ac-set", REQ, ("--id", {"required": True}), "--text", "--kind", "--status", "--steps", "--checker", "--rubric", ("--from", {"dest": "src"}))
    P("ac-confirm", REQ, "--ids")
    P("ac-remove", REQ, ("--id", {"required": True}))
    P("review-add", REQ, "--body", "--severity", "--skill", "--round", ("--clean", {"action": "store_true"}))
    P("review-set", REQ, ("--id", {"type": int, "required": True}), "--status", "--note")
    P("approve", REQ, ("--gate", {"required": True}))
    for n in ("map-set", "arch-set", "jobs-set"):
        P(n, REQ, "--file", ("--replace", {"action": "store_true"}), "--start")
    P("code-repo", ("--repo", {"required": True}), "--expect")
    P("code-start", ("--feature", {"required": True}), "--repo")
    P("code-verify", "--feature", ("--run", {"type": int}), ("--file", {"required": True}))
    P("code-complete", "--feature", ("--run", {"type": int}))
    P("walkthrough-request", ("--scope", {"required": True}), "--repo")
    P("walkthrough-save", ("--scope", {"required": True}), ("--file", {"required": True}), "--repo", "--repo-commit", ("--force", {"action": "store_true"}))
    P("release-request", "--repo")
    P("proto-request", ("--scope", {"required": True}), "--kind")
    P("proto-save", ("--scope", {"required": True}), ("--kind", {"required": True}), ("--title", {"required": True}), ("--file", {"required": True}), "--summary")
    P("pack-request", "--project")
    P("pack-save", ("--name", {"required": True}), ("--package", {"required": True}), ("--expand", {"required": True}), "--meta")
    P("debuglog-request", ("--file", {"required": True}), "--repo", "--title")
    P("debuglog-save", ("--id", {"required": True}), ("--file", {"required": True}), ("--cause", {"required": True}), "--repo", "--repo-commit")
    P("comparison-request", "--repo", "--topic")
    P("comparison-save", "--id", "--title", ("--file", {"required": True}), "--status", "--verdict", "--repo", "--repo-commit")
    P("codegraph-request", "--repo")
    P("codegraph-save", ("--file", {"required": True}), "--repo")
    P("redteam-request", ("--scope", {"required": True}), "--repo")
    P("redteam-save", ("--scope", {"required": True}), ("--file", {"required": True}), ("--results", {"required": True}), "--fail-cases")
    P("redteam-rerun", ("--run", {"required": True}), ("--total", {"type": int, "required": True}), ("--failed", {"type": int, "required": True}))
    P("skilldiag-add", ("--name", {"required": True}), ("--source", {"required": True}), ("--diagnosis", {"required": True}))
    p = P("parse"); p.add_argument("text", nargs="?")
    a = ap.parse_args(argv)
    c = a.cmd
    kw = {"actor": a.actor, "dry_run": a.dry_run}

    if c == "parse":
        text = a.text if a.text is not None else sys.stdin.read()
        ops, bad = parse_text(text)
        cx = common.connect()
        try:
            for o in ops:
                if o.get("req") == "@":
                    o["req"] = default_req(cx, None)
        finally:
            cx.close()
        print(json.dumps({"ops": ops, "unparsed": bad}, ensure_ascii=False, indent=2))
        return 0 if not bad else 1

    cx = common.connect()
    try:
        if c in ("status", "context"):
            if c == "status":
                res = factorycore.status(cx, common.config(), a.req)
                if a.json:
                    print(json.dumps(res, ensure_ascii=False, indent=2))
                else:
                    for r in res:
                        print(f"{r['id']} {r['title']}  progress {r['progress']}  now: Step {r['current_step']} {r['current_title']} ({r['current_status']})")
                        for s in r["steps"]:
                            print(f"  Step {s['n']} {s['title']:<28} {s['status']:<6} {', '.join(s['skills'])}")
                        print(f"  Q&A {r['qa']}  criteria confirmed {r['criteria']}  open findings {r['reviews_open']}  features {r['features']}  diagrams {r['diagrams']}  job cards {r['jobs']}")
                return 0
            try:
                print(factorycore.context_md(cx, default_req(cx, a.req), a.step))
            except ValueError as e:
                print(json.dumps({"ok": False, "errors": [str(e)]}, ensure_ascii=False))
                return 1
            return 0
        rid = a.req if getattr(a, "req", None) else (default_req(cx, None) if hasattr(a, "req") else None)
    finally:
        cx.close()

    o = None
    if c == "req-add":
        body = Path(a.body_file).read_text(encoding="utf-8") if a.body_file else a.body
        o = {"op": "factory.req.add", "title": a.title, **({"body": body} if body else {})}
    elif c == "req-set":
        o = {"op": "factory.req.set", "id": a.id, **{k: v for k, v in (("title", a.title), ("status", a.status)) if v}}
    elif c in ("start", "reopen", "run"):
        o = {"op": f"factory.step.{c}", "req": rid, "step": a.step}
        if c == "run" and a.note:
            o["note"] = a.note
    elif c == "skills":
        o = {"op": "factory.step.skills", "req": rid, "step": a.step, "skills": [x.strip() for x in re.split(r"[,\uff0c]", a.set) if x.strip()]}
    elif c == "save":
        o = {"op": "factory.step.save", "req": rid, "step": a.step}
        if a.from_spec:
            o["from"] = "spec"
        elif a.file:
            o["text"] = Path(a.file).read_text(encoding="utf-8")
        elif a.text is not None:
            o["text"] = a.text
        else:
            o["text"] = sys.stdin.read()
        if a.applies:
            o["applies"] = [int(x) for x in a.applies.split(",") if x.strip()]
    elif c == "done":
        o = {"op": "factory.step.done", "req": rid, "step": a.step, **({"force": True} if a.force else {})}
    elif c == "ask":
        o = {"op": "factory.qa.ask", "req": rid, "question": a.question}
        if a.options:
            o["options"] = [x.strip() for x in re.split(r"[,\uff0c]", a.options) if x.strip()]
        if a.recommend:
            o["recommend"] = a.recommend
    elif c == "answer":
        o = {"op": "factory.qa.answer", "req": rid, "seq": a.seq, "answer": a.answer}
    elif c == "skip":
        o = {"op": "factory.qa.skip", "req": rid, "seq": a.seq}
    elif c == "ac-add":
        o = {"op": "factory.ac.add", "req": rid, "kind": a.kind, "text": a.text, **({"confirmed": True} if a.confirmed else {}),
             **{k: v for k, v in (("steps", a.steps), ("checker", a.checker), ("rubric", a.rubric), ("from", a.src)) if v}}
    elif c == "ac-set":
        o = {"op": "factory.ac.set", "req": rid, "id": a.id, **{k: v for k, v in (("text", a.text), ("kind", a.kind), ("status", a.status), ("steps", a.steps), ("checker", a.checker), ("rubric", a.rubric), ("from", a.src)) if v}}
    elif c == "ac-confirm":
        o = {"op": "factory.ac.confirm", "req": rid, "ids": [x.strip() for x in a.ids.split(",")] if a.ids else "all"}
    elif c == "ac-remove":
        o = {"op": "factory.ac.remove", "req": rid, "id": a.id}
    elif c == "review-add":
        o = {"op": "factory.review.add", "req": rid}
        if a.clean:
            o["clean"] = True
        if a.body:
            o["body"] = a.body
        if a.severity:
            o["severity"] = a.severity
        if a.skill:
            o["skill"] = a.skill
        if a.round:
            o["round"] = a.round if a.round == "new" else int(a.round)
    elif c == "review-set":
        o = {"op": "factory.review.set", "req": rid, "id": a.id, **{k: v for k, v in (("status", a.status), ("note", a.note)) if v}}
    elif c == "approve":
        o = {"op": "factory.approve", "req": rid, "gate": a.gate}
    elif c in ("map-set", "arch-set", "jobs-set"):
        body = _read_json(a.file)
        o = {"op": {"map-set": "factory.map.set", "arch-set": "factory.arch.set", "jobs-set": "factory.jobs.set"}[c], "req": rid}
        if isinstance(body, list):
            body = {{"map-set": "features", "arch-set": "nodes", "jobs-set": "cards"}[c]: body}
        o.update(body)
        if a.replace:
            o["replace"] = True
        if c == "jobs-set" and a.start:
            o["start"] = a.start
    elif c == "code-repo":
        o = {"op": "factory.code.repo.set", "repo": a.repo, **({"expect": {"repo": a.expect}} if a.expect is not None else {})}
    elif c == "code-start":
        o = {"op": "factory.code.start", "feature": a.feature, **({"repo": a.repo} if a.repo else {})}
    elif c == "code-verify":
        o = {"op": "factory.code.verify", **_run_ref(a), **_read_json(a.file)}
    elif c == "code-complete":
        o = {"op": "factory.code.complete", **_run_ref(a)}
    elif c == "walkthrough-request":
        o = {"op": "factory.walkthrough.request", "scope": a.scope, **({"repo": a.repo} if a.repo else {})}
    elif c == "walkthrough-save":
        o = {"op": "factory.walkthrough.save", "scope": a.scope, "text": _read_text(a.file)}
        for k, v in (("repo", a.repo), ("repo_commit", a.repo_commit)):
            if v:
                o[k] = v
        if a.force:
            o["force"] = True
    elif c == "release-request":
        o = {"op": "factory.release.request", **({"repo": a.repo} if a.repo else {})}
    elif c == "proto-request":
        o = {"op": "factory.proto.request", "scope": a.scope, **({"kind": a.kind} if a.kind else {})}
    elif c == "proto-save":
        o = {"op": "factory.proto.save", "scope": a.scope, "kind": a.kind, "title": a.title, **({"summary": a.summary} if a.summary else {})}
        if a.kind == "backend":
            o["workflow"] = _read_json(a.file)
        else:
            o["html"] = _read_text(a.file)
    elif c == "pack-request":
        o = {"op": "factory.pack.request", **({"project": a.project} if a.project else {})}
    elif c == "pack-save":
        meta = _read_json(a.meta) if a.meta else {}
        o = {"op": "factory.pack.save", "name": a.name, "package": _read_text(a.package), "expand": _read_text(a.expand)}
        for k in ("files", "project", "excluded", "db", "steps", "warnings", "skills", "sha256"):
            if meta.get(k) is not None:
                o[k] = meta[k]
        if meta.get("redacted_placeholders") is not None:
            o["redacted"] = meta["redacted_placeholders"]
        if meta.get("deploy_steps") is not None:
            o["steps"] = meta["deploy_steps"]
    elif c == "debuglog-request":
        o = {"op": "factory.debuglog.request", "log": _read_text(a.file), **({"repo": a.repo} if a.repo else {}), **({"title": a.title} if a.title else {})}
    elif c == "debuglog-save":
        o = {"op": "factory.debuglog.save", "id": a.id, "text": _read_text(a.file), "cause": a.cause, **({"repo": a.repo} if a.repo else {}), **({"repo_commit": a.repo_commit} if a.repo_commit else {})}
    elif c == "comparison-request":
        o = {"op": "factory.comparison.request", **({"repo": a.repo} if a.repo else {}), **({"topic": a.topic} if a.topic else {})}
    elif c == "comparison-save":
        o = {"op": "factory.comparison.save", "text": _read_text(a.file)}
        for k in ("id", "title", "status", "verdict", "repo"):
            if getattr(a, k):
                o[k] = getattr(a, k)
        if a.repo_commit:
            o["repo_commit"] = a.repo_commit
    elif c == "codegraph-request":
        o = {"op": "factory.codegraph.request", **({"repo": a.repo} if a.repo else {})}
    elif c == "codegraph-save":
        o = {"op": "factory.codegraph.save", "text": _read_text(a.file), **({"repo": a.repo} if a.repo else {})}
    elif c == "redteam-request":
        o = {"op": "factory.redteam.request", "scope": a.scope, **({"repo": a.repo} if a.repo else {})}
    elif c == "redteam-save":
        o = {"op": "factory.redteam.save", "scope": a.scope, "text": _read_text(a.file), **_read_json(a.results)}
        if a.fail_cases:
            o["fail_cases"] = _read_text(a.fail_cases)
    elif c == "redteam-rerun":
        o = {"op": "factory.redteam.rerun", "run": a.run, "tests": {"total": a.total, "failed": a.failed}}
    elif c == "skilldiag-add":
        o = {"op": "factory.skilldiag.add", "name": a.name, "source": _read_text(a.source), "diagnosis": _read_text(a.diagnosis)}
    return common.cli_op(o, actor=a.actor, dry_run=a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
