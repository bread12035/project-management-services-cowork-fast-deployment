#!/usr/bin/env python3
"""request.py: Request & Design (intake -> Grill-me clarification -> spec.md -> doc review). Writes = a batch of one op.
This is what the Cowork agent runs after the user pastes a URD or a conversation in the chat box.

  list | show REQ-1 [--json]
  start --title T [--feature F1-3] [--runner cowork|code]
  add-source REQ-1 --kind urd|conversation --title T [--file F | stdin]   paste a URD / conversation (backed up as a file)
  ask REQ-1 --question Q [--option O ...]        one Grill-me question at a time
  answer REQ-1 SEQ --text A      skip REQ-1 SEQ
  item REQ-1 --kind goal|decision|open --text T [--from-seq N]
  skill REQ-1 --role clarify|design|review --skill NAME
  write-spec REQ-1 [--file F | stdin]            the agent-written spec body (Requirements + Design + Acceptance criteria);
                                                 the script appends the traceability block and writes specs/requests/REQ-1/spec.md
  design REQ-1 [--skill S]                       ask for a design pass (default plan-system-design)
  review REQ-1 [--skill S]                       ask for a doc review (default elephant-goldfish-doc-reviewer)
  review-add REQ-1 --file REVIEW.json            write the review result (verdict, summary, report, findings[])
  finding ID --status open|accepted|rejected|fixed
  propose REQ-1 --temp-id F1-3-1 --title T [--parent F1-3] [--needs F1-1,F1-2] [--summary S]
  proposal REQ-1 TEMP_ID accept|reject
  finish REQ-1                                   write accepted proposals into the Feature Map, mark the request done
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import argparse
import json

import common
import viewdata


def _text(a):
    return Path(a.file).read_text(encoding="utf-8") if getattr(a, "file", None) else sys.stdin.read()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--actor", default="cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    p = sub.add_parser("show"); p.add_argument("id"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("start"); p.add_argument("--title", required=True); p.add_argument("--feature"); p.add_argument("--runner")
    p = sub.add_parser("add-source"); p.add_argument("id"); p.add_argument("--kind", required=True, choices=["urd", "conversation"]); p.add_argument("--title", required=True); p.add_argument("--file")
    p = sub.add_parser("ask"); p.add_argument("id"); p.add_argument("--question", required=True); p.add_argument("--option", action="append"); p.add_argument("--skill")
    p = sub.add_parser("answer"); p.add_argument("id"); p.add_argument("seq", type=int); p.add_argument("--text", required=True)
    p = sub.add_parser("skip"); p.add_argument("id"); p.add_argument("seq", type=int)
    p = sub.add_parser("item"); p.add_argument("id"); p.add_argument("--kind", required=True, choices=["goal", "decision", "open"]); p.add_argument("--text", required=True); p.add_argument("--from-seq", dest="from_seq", type=int)
    p = sub.add_parser("skill"); p.add_argument("id"); p.add_argument("--role", required=True, choices=["clarify", "design", "review"]); p.add_argument("--skill", required=True)
    p = sub.add_parser("write-spec"); p.add_argument("id"); p.add_argument("--file")
    p = sub.add_parser("design"); p.add_argument("id"); p.add_argument("--skill")
    p = sub.add_parser("review"); p.add_argument("id"); p.add_argument("--skill")
    p = sub.add_parser("review-add"); p.add_argument("id"); p.add_argument("--file")
    p = sub.add_parser("finding"); p.add_argument("fid", type=int); p.add_argument("--status", required=True, choices=["open", "accepted", "rejected", "fixed"])
    p = sub.add_parser("propose"); p.add_argument("id"); p.add_argument("--temp-id", dest="temp_id", required=True); p.add_argument("--title", required=True)
    p.add_argument("--parent"); p.add_argument("--needs"); p.add_argument("--summary")
    p = sub.add_parser("proposal"); p.add_argument("id"); p.add_argument("temp_id"); p.add_argument("decision", choices=["accept", "reject"])
    p = sub.add_parser("finish"); p.add_argument("id")
    a = ap.parse_args(argv)
    if a.cmd in ("list", "show"):
        cx = common.connect()
        data = viewdata._requests(cx, viewdata._features(cx, viewdata.core(cx)["tasks"]))
        cx.close()
        if a.cmd == "list":
            for r in data["list"]:
                print(f"{r['id']}  {r['status']:<10} {r['title']}  (sources {r['n_sources']}, Q {r['n_answered']}/{r['n_questions']}, "
                      f"open items {r['n_open_items']}, unfixed findings {r['open_findings']}, spec {'yes' if r['has_spec'] else 'no'})")
            return 0
        d = data["detail"].get(a.id)
        if d is None:
            print(json.dumps({"ok": False, "errors": [f"request {a.id} not found"]}))
            return 1
        print(json.dumps(d, ensure_ascii=False, indent=2))
        return 0
    if a.cmd == "start":
        o = {"op": "request.start", "title": a.title}
        if a.feature: o["feature"] = a.feature
        if a.runner: o["runner"] = a.runner
    elif a.cmd == "add-source":
        o = {"op": "request.source.add", "request": a.id, "kind": a.kind, "title": a.title, "text": _text(a)}
    elif a.cmd == "ask":
        o = {"op": "request.ask", "request": a.id, "question": a.question}
        if a.option: o["options"] = a.option
        if a.skill: o["skill"] = a.skill
    elif a.cmd == "answer":
        o = {"op": "request.answer", "request": a.id, "seq": a.seq, "answer": a.text}
    elif a.cmd == "skip":
        o = {"op": "request.skip", "request": a.id, "seq": a.seq}
    elif a.cmd == "item":
        o = {"op": "request.item", "request": a.id, "kind": a.kind, "text": a.text}
        if a.from_seq: o["from_seq"] = a.from_seq
    elif a.cmd == "skill":
        o = {"op": "request.skill", "request": a.id, "role": a.role, "skill": a.skill}
    elif a.cmd == "write-spec":
        o = {"op": "request.spec.set", "request": a.id, "body": _text(a)}
    elif a.cmd in ("design", "review"):
        o = {"op": "request.design" if a.cmd == "design" else "request.review", "request": a.id}
        if a.skill: o["skill"] = a.skill
    elif a.cmd == "review-add":
        o = {"op": "request.review.add", "request": a.id, **json.loads(_text(a))}
    elif a.cmd == "finding":
        o = {"op": "finding.set", "id": a.fid, "status": a.status}
    elif a.cmd == "propose":
        o = {"op": "request.propose", "request": a.id, "temp_id": a.temp_id, "title": a.title}
        if a.parent: o["parent"] = a.parent
        if a.needs: o["depends"] = a.needs.split(",")
        if a.summary: o["summary"] = a.summary
    elif a.cmd == "proposal":
        o = {"op": "request.proposal", "request": a.id, "temp_id": a.temp_id, "decision": a.decision}
    else:
        o = {"op": "request.finish", "request": a.id}
    return common.cli_op(o, actor=a.actor)


if __name__ == "__main__":
    sys.exit(main())
