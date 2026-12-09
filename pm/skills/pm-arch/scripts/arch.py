#!/usr/bin/env python3
"""arch.py: system architecture and the infra reference. Write commands = a batch of one op
(infra-sync, register-asset, select-asset, design, redraw).

  show [--diagram D]   infra-diff [--component ID]   stale   nodes-json --diagram D   assets
  infra-sync FILE      register-asset FILE --kind drawing_skill|design_skill|reference [--name N] [--note N] [--selected]
  select-asset ID      choose the drawing skill / system-design skill (one per kind)
  design [--diagram D] [--request REQ-1] [--skill S] [--draw-skill S]   ask the agent to design the architecture
  redraw --diagram D [--skill S]                                       ask the agent to redraw with a drawing skill
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import argparse, json
import common

import viewdata


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--actor", default="cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show"); p.add_argument("--diagram"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("infra-diff"); p.add_argument("--component")
    sub.add_parser("stale")
    p = sub.add_parser("nodes-json"); p.add_argument("--diagram", required=True)
    p = sub.add_parser("infra-sync"); p.add_argument("file")
    p = sub.add_parser("register-asset"); p.add_argument("file"); p.add_argument("--kind", required=True, choices=["drawing_skill", "design_skill", "reference"]); p.add_argument("--name"); p.add_argument("--note"); p.add_argument("--selected", action="store_true")
    sub.add_parser("assets")
    p = sub.add_parser("select-asset"); p.add_argument("id", type=int)
    p = sub.add_parser("design"); p.add_argument("--diagram"); p.add_argument("--request"); p.add_argument("--skill"); p.add_argument("--draw-skill", dest="draw_skill")
    p = sub.add_parser("redraw"); p.add_argument("--diagram", required=True); p.add_argument("--skill")
    a = ap.parse_args(argv)
    if a.cmd == "infra-sync":
        return common.cli_op({"op": "infra.sync", "file": a.file}, actor=a.actor)
    if a.cmd == "register-asset":
        o = {"op": "asset.register", "file": a.file, "kind": a.kind}
        if a.name: o["name"] = a.name
        if a.note: o["note"] = a.note
        if a.selected: o["selected"] = True
        return common.cli_op(o, actor=a.actor)
    if a.cmd == "select-asset":
        return common.cli_op({"op": "asset.select", "id": a.id}, actor=a.actor)
    if a.cmd == "design":
        o = {"op": "arch.design"}
        for k in ("diagram", "request", "skill", "draw_skill"):
            if getattr(a, k): o[k] = getattr(a, k)
        return common.cli_op(o, actor=a.actor)
    if a.cmd == "redraw":
        o = {"op": "arch.redraw", "diagram": a.diagram}
        if a.skill: o["skill"] = a.skill
        return common.cli_op(o, actor=a.actor)
    cx = common.connect(); ar = viewdata._arch(cx)
    if a.cmd == "infra-diff":
        out = [{"component": u["component_id"], "name": u["name"], "from": next((c["version"] for c in ar["infra"] if c["id"] == u["component_id"]), None),
                "to": u["new_version"], "note": u["change_note"]} for u in ar["infra_updates"] if not a.component or u["component_id"] == a.component]
    elif a.cmd == "stale":
        pend = {u["component_id"] for u in ar["infra_updates"]}
        out = [{"feature": s["feature_id"], "verdict": s["verdict"], "why": "marked stale" if s["stale"] else "depends on infra with pending updates: " + ",".join(sorted(pend & set(s["infra_ids"])))}
               for d in ar["diagrams"] for s in d["assessments"] if s["stale"] or pend & set(s["infra_ids"])]
    elif a.cmd == "assets":
        out = [{k: x[k] for k in ("id", "kind", "name", "selected", "path")} for x in ar["assets"]]
    elif a.cmd == "nodes-json":
        d = next((d for d in ar["diagrams"] if d["id"] == a.diagram), None)
        if not d: print(json.dumps({"ok": False, "errors": [f"diagram {a.diagram} not found"]}, ensure_ascii=False)); return 1
        out = {"diagram": d["id"], "title": d["title"], "nodes": d["nodes"], "edges": d["edges"]}
    else:
        out = [{k: d[k] for k in ("id", "title", "skill", "version", "status")} | {"nodes": len(d["nodes"]), "edges": len(d["edges"]), "assessments": [(s["feature_id"], s["verdict"], s["stale"]) for s in d["assessments"]]}
               for d in ar["diagrams"] if not a.diagram or d["id"] == a.diagram]
    print(json.dumps(out, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__":
    sys.exit(main())
