#!/usr/bin/env python3
"""arch.py：系統架構、infra reference。寫入命令＝一個 op 的批次（infra-sync、register-asset）。

  show [--diagram D]   infra-diff [--component ID]   stale   nodes-json --diagram D
  infra-sync FILE      register-asset FILE --kind skill|reference [--name N] [--note N]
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
    p = sub.add_parser("register-asset"); p.add_argument("file"); p.add_argument("--kind", required=True, choices=["skill", "reference"]); p.add_argument("--name"); p.add_argument("--note")
    a = ap.parse_args(argv)
    if a.cmd == "infra-sync":
        return common.cli_op({"op": "infra.sync", "file": a.file}, actor=a.actor)
    if a.cmd == "register-asset":
        o = {"op": "asset.register", "file": a.file, "kind": a.kind}
        if a.name: o["name"] = a.name
        if a.note: o["note"] = a.note
        return common.cli_op(o, actor=a.actor)
    cx = common.connect(); ar = viewdata._arch(cx)
    if a.cmd == "infra-diff":
        out = [{"component": u["component_id"], "name": u["name"], "from": next((c["version"] for c in ar["infra"] if c["id"] == u["component_id"]), None),
                "to": u["new_version"], "note": u["change_note"]} for u in ar["infra_updates"] if not a.component or u["component_id"] == a.component]
    elif a.cmd == "stale":
        pend = {u["component_id"] for u in ar["infra_updates"]}
        out = [{"feature": s["feature_id"], "verdict": s["verdict"], "why": "已標 stale" if s["stale"] else "依賴的 infra 有待套用更新：" + ",".join(sorted(pend & set(s["infra_ids"])))}
               for d in ar["diagrams"] for s in d["assessments"] if s["stale"] or pend & set(s["infra_ids"])]
    elif a.cmd == "nodes-json":
        d = next((d for d in ar["diagrams"] if d["id"] == a.diagram), None)
        if not d: print(json.dumps({"ok": False, "errors": [f"找不到圖 {a.diagram}"]}, ensure_ascii=False)); return 1
        out = {"diagram": d["id"], "title": d["title"], "nodes": d["nodes"], "edges": d["edges"]}
    else:
        out = [{k: d[k] for k in ("id", "title", "skill", "version", "status")} | {"nodes": len(d["nodes"]), "edges": len(d["edges"]), "assessments": [(s["feature_id"], s["verdict"], s["stale"]) for s in d["assessments"]]}
               for d in ar["diagrams"] if not a.diagram or d["id"] == a.diagram]
    print(json.dumps(out, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__":
    sys.exit(main())
