#!/usr/bin/env python3
"""dream.py：Dreaming。寫入命令＝一個 op 的批次。

  status   compile-domain NAME   schedule-info
  run-start D1|D2   run-finish ID --status success|failed [--stats JSON]
  sync   note-add FILE --source-kind K [--source-ref R] [--counts JSON]
  review-add --page wiki/x.md --kind new|update --proposed FILE --confidence high|mid|low [--conflict] --notes 1,2
  approve ID [--resolution keep_new|keep_old|merged_manually]   reject ID [--reason …]
  draft-domain NAME --path domain/x.md [--covers JSON]   approve-domain ID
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
    sub.add_parser("status"); sub.add_parser("schedule-info"); sub.add_parser("sync")
    p = sub.add_parser("compile-domain"); p.add_argument("name")
    p = sub.add_parser("run-start"); p.add_argument("job", choices=["D1", "D2"])
    p = sub.add_parser("run-finish"); p.add_argument("run", type=int); p.add_argument("--status", required=True, choices=["success", "failed"]); p.add_argument("--stats"); p.add_argument("--note")
    p = sub.add_parser("note-add"); p.add_argument("file"); p.add_argument("--title"); p.add_argument("--source-kind", required=True); p.add_argument("--source-ref"); p.add_argument("--counts")
    p = sub.add_parser("review-add"); p.add_argument("--page", required=True); p.add_argument("--kind", required=True); p.add_argument("--proposed", required=True)
    p.add_argument("--confidence", required=True); p.add_argument("--conflict", action="store_true"); p.add_argument("--notes", default=""); p.add_argument("--summary")
    p = sub.add_parser("approve"); p.add_argument("id", type=int); p.add_argument("--resolution")
    p = sub.add_parser("reject"); p.add_argument("id", type=int); p.add_argument("--reason")
    p = sub.add_parser("draft-domain"); p.add_argument("name"); p.add_argument("--path", required=True); p.add_argument("--covers")
    p = sub.add_parser("approve-domain"); p.add_argument("id", type=int)
    a = ap.parse_args(argv)
    ops = {"run-start": lambda: {"op": "dream.run.start", "job": a.job},
           "run-finish": lambda: {"op": "dream.run.finish", "run": a.run, "status": a.status, "stats": json.loads(a.stats) if a.stats else None, "note": a.note},
           "sync": lambda: {"op": "dream.sync"},
           "note-add": lambda: {"op": "note.add", "path": common.rel(common.abspath(a.file)), "title": a.title or Path(a.file).stem, "source_kind": a.source_kind, "source_ref": a.source_ref, "counts": json.loads(a.counts) if a.counts else None},
           "review-add": lambda: {"op": "review.add", "page": a.page, "kind": a.kind, "proposed": a.proposed, "confidence": a.confidence, "conflict": a.conflict, "notes": [int(x) for x in a.notes.split(",") if x], "summary": a.summary},
           "approve": lambda: {"op": "review.approve", "id": a.id, "resolution": a.resolution},
           "reject": lambda: {"op": "review.reject", "id": a.id, "reason": a.reason},
           "draft-domain": lambda: {"op": "domain.draft", "name": a.name, "path": a.path, "covers": json.loads(a.covers) if a.covers else None},
           "approve-domain": lambda: {"op": "domain.approve", "id": a.id}}
    if a.cmd in ops:
        return common.cli_op({k: v for k, v in ops[a.cmd]().items() if v is not None and v != []}, actor=a.actor)
    cx = common.connect(); dr = viewdata._dream(cx, common.today())
    if a.cmd == "status":
        out = {"jobs": [{"id": j["id"], "name": j["name"], "cron": j["cron"], "next": j["next"], "last": j["last"] and {"at": j["last"]["started_at"], "status": j["last"]["status"], "stats": j["last"]["stats"]}} for j in dr["jobs"]],
               "pending_reviews": dr["pending_reviews"], "pending_notes": sum(1 for n in dr["notes"] if n["status"] == "pending"),
               "domain": dr["domain"] and {"name": dr["domain"]["name"], "version": dr["domain"]["version"]}}
    elif a.cmd == "compile-domain":
        pages = [{"path": p["path"], "text": (common.root() / "dreaming" / p["path"]).read_text(encoding="utf-8")} for p in dr["wiki_pages"] if p["status"] == "approved" and (common.root() / "dreaming" / p["path"]).exists()]
        out = {"name": a.name, "pages": pages, "how": "請 agent 把這些頁濃縮成 domain/%s.md 草稿，再用 draft-domain 登記" % a.name}
    else:
        out = [{"job": j["id"], "cron": j["cron"], "prompt": f"請執行 pm-dream 的 {j['id']} 流程（讀 pm/skills/pm-dream/SKILL.md），完成後用 dream.py run-finish 登記結果。", "next": j["next"]} for j in dr["jobs"]]
    print(json.dumps(out, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__":
    sys.exit(main())
