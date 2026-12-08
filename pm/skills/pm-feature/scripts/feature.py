#!/usr/bin/env python3
"""feature.py: the Feature Map (feature-first: hierarchy + dependencies). Writes = a batch of one op; show/order are read-only.

  show [--json]                          the map as an outline with progress and blockers
  order                                  build order (layers of the dependency graph)
  add --title T [--parent F1] [--summary S] [--status todo] [--needs F1-1,F1-2] [--request REQ-1] [--tasks T-101,T-102]
  set ID [--title T] [--summary S] [--status S] [--parent P|none] [--spec-id S]
  remove ID --confirm
  needs ID AFTER | unneeds ID AFTER      add / remove a dependency (cycles are rejected)
  tasks ID [--add T-1,T-2] [--remove T-3]
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import argparse
import json

import common
import viewdata


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--actor", default="cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show"); p.add_argument("--json", action="store_true")
    sub.add_parser("order")
    p = sub.add_parser("add"); p.add_argument("--title", required=True); p.add_argument("--parent"); p.add_argument("--summary"); p.add_argument("--status")
    p.add_argument("--needs"); p.add_argument("--request"); p.add_argument("--tasks"); p.add_argument("--id")
    p = sub.add_parser("set"); p.add_argument("id"); p.add_argument("--title"); p.add_argument("--summary"); p.add_argument("--status"); p.add_argument("--parent"); p.add_argument("--spec-id", dest="spec_id")
    p = sub.add_parser("remove"); p.add_argument("id"); p.add_argument("--confirm", action="store_true")
    for n in ("needs", "unneeds"):
        p = sub.add_parser(n); p.add_argument("id"); p.add_argument("after")
    p = sub.add_parser("tasks"); p.add_argument("id"); p.add_argument("--add"); p.add_argument("--remove")
    a = ap.parse_args(argv)
    if a.cmd in ("show", "order"):
        cx = common.connect()
        feats = viewdata._features(cx, viewdata.core(cx)["tasks"])
        cx.close()
        if a.cmd == "order":
            print(json.dumps({"layers": feats["layers"]}, ensure_ascii=False, indent=2))
            return 0
        if a.json:
            print(json.dumps(feats, ensure_ascii=False, indent=2))
            return 0
        by = {n["id"]: n for n in feats["nodes"]}
        for fid in feats["order"]:
            n = by[fid]
            blk = f"  BLOCKED by {','.join(n['blocked_by'])}" if n["blocked_by"] and n["status"] != "done" else ""
            print(f"{'  ' * n['depth']}{n['id']} {n['title']}  [{n['status']}] {n['progress']}% ({n['n_done']}/{n['n_tasks']} tasks){blk}")
        return 0
    if a.cmd == "add":
        o = {"op": "feature.add", "title": a.title}
        for k in ("parent", "summary", "status", "request", "id"):
            if getattr(a, k):
                o[k] = getattr(a, k)
        if a.needs:
            o["depends"] = a.needs.split(",")
        if a.tasks:
            o["tasks"] = a.tasks.split(",")
    elif a.cmd == "set":
        o = {"op": "feature.set", "id": a.id}
        for k in ("title", "summary", "status", "spec_id"):
            if getattr(a, k) is not None:
                o[k] = getattr(a, k)
        if a.parent is not None:
            o["parent_id"] = None if a.parent == "none" else a.parent
    elif a.cmd == "remove":
        o = {"op": "feature.remove", "id": a.id, "confirm": bool(a.confirm)}
    elif a.cmd in ("needs", "unneeds"):
        o = {"op": "feature.dep.add" if a.cmd == "needs" else "feature.dep.remove", "feature": a.id, "after": a.after}
    else:
        o = {"op": "feature.tasks", "id": a.id, "add": a.add.split(",") if a.add else [], "remove": a.remove.split(",") if a.remove else []}
    return common.cli_op(o, actor=a.actor)


if __name__ == "__main__":
    sys.exit(main())
