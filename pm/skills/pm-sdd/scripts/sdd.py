#!/usr/bin/env python3
"""sdd.py：SDD Session（grill-me）。寫入命令＝一個 op 的批次。

  status [--session ID]    preview [--session ID]    render-plan
  start --feature F1-3 [--task T-106] [--q-total 9]
  ask --session ID --question "…" [--options a,b]
  answer --session ID --seq 4 --answer "…"     skip --session ID --seq 4
  item --session ID --kind decision|open|goal --text "…" [--from-seq 4]
  propose --session ID --temp-id F1-3-1 --title "…" --parents F1-3 [--summary "…"]
  proposal --session ID --temp-id F1-3-1 --decision accept|reject
  stage --session ID --stage design     finish --session ID
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import argparse, json
import common

import ops_sdd, viewdata


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--actor", default="cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("render-plan")
    for n in ("status", "preview"):
        p = sub.add_parser(n); p.add_argument("--session")
    p = sub.add_parser("start"); p.add_argument("--feature", required=True); p.add_argument("--task"); p.add_argument("--q-total", type=int)
    p = sub.add_parser("ask"); p.add_argument("--session", required=True); p.add_argument("--question", required=True); p.add_argument("--options")
    p = sub.add_parser("answer"); p.add_argument("--session", required=True); p.add_argument("--seq", type=int, required=True); p.add_argument("--answer", required=True)
    p = sub.add_parser("skip"); p.add_argument("--session", required=True); p.add_argument("--seq", type=int, required=True)
    p = sub.add_parser("item"); p.add_argument("--session", required=True); p.add_argument("--kind", required=True, choices=["goal", "decision", "open"]); p.add_argument("--text", required=True); p.add_argument("--from-seq", type=int)
    p = sub.add_parser("propose"); p.add_argument("--session", required=True); p.add_argument("--temp-id", required=True); p.add_argument("--title", required=True); p.add_argument("--parents", required=True); p.add_argument("--summary")
    p = sub.add_parser("proposal"); p.add_argument("--session", required=True); p.add_argument("--temp-id", required=True); p.add_argument("--decision", required=True, choices=["accept", "reject"])
    p = sub.add_parser("stage"); p.add_argument("--session", required=True); p.add_argument("--stage", required=True)
    p = sub.add_parser("finish"); p.add_argument("--session", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "render-plan":
        print(json.dumps({"ok": True, "wrote": common.rel(ops_sdd.write_plan())}, ensure_ascii=False)); return 0
    if a.cmd in ("status", "preview"):
        cx = common.connect(); cur = viewdata._sdd(cx, viewdata._dag(cx, viewdata.core(cx)["tasks"]))["current"]; cx.close()
        if cur is None: print("沒有 session"); return 1
        out = {"session": cur["id"], "stage": cur["stage"], "answered": cur["answered"], "q_total": cur["q_total"]} if a.cmd == "status" else cur["preview"]
        if a.cmd == "status":
            out["decided"] = [i["text"] for i in cur["items"] if i["kind"] == "decision"]; out["open"] = [i["text"] for i in cur["items"] if i["kind"] == "open"]
        print(json.dumps(out, ensure_ascii=False, indent=2)); return 0
    o = {"start": lambda: {"op": "sdd.start", "feature": a.feature, "task": a.task, "q_total": a.q_total},
         "ask": lambda: {"op": "sdd.ask", "session": a.session, "question": a.question, "options": a.options.split(",") if a.options else None},
         "answer": lambda: {"op": "sdd.answer", "session": a.session, "seq": a.seq, "answer": a.answer},
         "skip": lambda: {"op": "sdd.skip", "session": a.session, "seq": a.seq},
         "item": lambda: {"op": "sdd.item", "session": a.session, "kind": a.kind, "text": a.text, "from_seq": a.from_seq},
         "propose": lambda: {"op": "sdd.propose", "session": a.session, "temp_id": a.temp_id, "title": a.title, "summary": a.summary, "parents": a.parents.split(",")},
         "proposal": lambda: {"op": "sdd.proposal", "session": a.session, "temp_id": a.temp_id, "decision": a.decision},
         "stage": lambda: {"op": "sdd.stage", "session": a.session, "stage": a.stage},
         "finish": lambda: {"op": "sdd.finish", "session": a.session}}[a.cmd]()
    return common.cli_op({k: v for k, v in o.items() if v is not None}, actor=a.actor)


if __name__ == "__main__":
    sys.exit(main())
