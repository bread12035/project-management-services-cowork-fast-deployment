#!/usr/bin/env python3
"""dag.py：需求 DAG 與線性歷史。寫入命令＝一個 op 的批次（commit／tag／restore）；其餘唯讀。

  show [--json]  layout  critical-path  blocked  validate  log  versions  diff A B
  commit -m "…" [--tag v0.4]   tag NAME [COMMIT]   restore TAG|COMMIT
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import argparse, json
import common

import dagcore, ops_dag, viewdata


def load():
    cx = common.connect()
    data = viewdata.build_data(cx)
    return cx, data


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("show", "layout", "critical-path", "blocked", "validate", "log", "versions"):
        p = sub.add_parser(n); p.add_argument("--json", action="store_true")
    p = sub.add_parser("diff"); p.add_argument("a"); p.add_argument("b")
    p = sub.add_parser("commit"); p.add_argument("-m", "--message", required=True); p.add_argument("--tag"); p.add_argument("--actor", default="cli")
    p = sub.add_parser("tag"); p.add_argument("name"); p.add_argument("commit", nargs="?"); p.add_argument("--actor", default="cli")
    p = sub.add_parser("restore"); p.add_argument("to"); p.add_argument("--actor", default="cli")
    a = ap.parse_args(argv)
    if a.cmd == "commit":
        o = {"op": "dag.commit", "title": a.message}
        if a.tag: o["tag"] = a.tag
        return common.cli_op(o, actor=a.actor)
    if a.cmd == "tag":
        o = {"op": "dag.tag", "name": a.name}
        if a.commit: o["commit"] = a.commit
        return common.cli_op(o, actor=a.actor)
    if a.cmd == "restore":
        return common.cli_op({"op": "dag.restore", "to": a.to}, actor=a.actor)
    cx, d = load()
    dag = d["dag"]
    if a.cmd == "diff":
        def snap(ref):
            r = cx.execute("SELECT snapshot FROM dag_commits WHERE tag=? OR id=?", (ref, ref)).fetchone()
            if not r: raise SystemExit(f"找不到版本 {ref}")
            return json.loads(r[0])
        out = dagcore.diff(snap(a.a), snap(a.b))
    elif a.cmd == "show":
        out = {"features": [{k: f[k] for k in ("id", "title", "status", "up", "down", "tasks")} for f in dag["features"]], "edges": dag["edges"], "head": dag["head"], "dirty": dag["dirty"]}
    elif a.cmd == "layout":
        out = {f["id"]: f["layout"] for f in dag["features"]}
    elif a.cmd == "critical-path":
        out = dag["critical_path"]
    elif a.cmd == "blocked":
        out = [{"id": f["id"], "blocked_by": f["blocked_by"]} for f in dag["features"] if f["blocked_by"]]
    elif a.cmd == "log":
        out = [{k: c[k] for k in ("id", "at", "title", "who", "tag", "stat")} for c in dag["commits"]]
    elif a.cmd == "versions":
        out = dag["versions"]
    else:   # validate
        warns = []
        ids = {f["id"] for f in dag["features"]}
        cyc = dagcore.find_cycle([tuple(e) for e in dag["edges"]])
        if cyc: warns.append("有環：" + " → ".join(cyc))
        linked = {x for e in dag["edges"] for x in e}
        for f in dag["features"]:
            if f["id"] not in linked and len(ids) > 1: warns.append(f"{f['id']} 是孤立節點")
            if not f["spec_id"] and f["status"] not in ("todo",): warns.append(f"{f['id']} 沒有 spec")
            if f["open_n"] and f["status"] == "doing": warns.append(f"{f['id']} 進行中但有 {f['open_n']} 個未決問題")
        if dag["dirty"]: warns.append("工作樹有未 commit 的修改")
        out = {"ok": not cyc, "warnings": warns}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
