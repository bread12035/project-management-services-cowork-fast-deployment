#!/usr/bin/env python3
"""spec.py: spec-file sync and status. sync = the spec.sync op; status is read-only.

  sync [--path specs/openspec/retry/spec.md ...]
  status
  expand SPEC      ask the agent to propose sub-tasks (spec.expand)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import argparse, json
import common


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("sync"); p.add_argument("--path", action="append"); p.add_argument("--actor", default="cli")
    sub.add_parser("status")
    p = sub.add_parser("expand"); p.add_argument("spec"); p.add_argument("--actor", default="cli")
    a = ap.parse_args(argv)
    if a.cmd == "sync":
        o = {"op": "spec.sync"}
        if a.path: o["paths"] = a.path
        return common.cli_op(o, actor=a.actor)
    if a.cmd == "expand":
        return common.cli_op({"op": "spec.expand", "spec": a.spec}, actor=a.actor)
    cx = common.connect(); out = []
    for s in common.fetch(cx, "SELECT * FROM specs ORDER BY id"):
        p = common.abspath(s["path"]); cur = common.file_hash(p) if p.exists() else None
        out.append({"id": s["id"], "kind": s["kind"], "status": s["status"], "version": s["version"], "hash": s["hash"],
                    "file_hash": cur, "in_sync": cur == s["hash"],
                    "tasks": [r[0] for r in cx.execute("SELECT id FROM tasks WHERE spec_id=?", (s["id"],))],
                    "features": [r[0] for r in cx.execute("SELECT id FROM features WHERE spec_id=?", (s["id"],))]})
    print(json.dumps(out, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__":
    sys.exit(main())
