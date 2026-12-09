#!/usr/bin/env python3
"""factory.py：Coding Factory 流程（需求 → … → Job Card）。每個寫入命令都是「一個 op 的批次」，經 ops.apply_batch 寫進 .db。

  status [--req R-1]                         進度總覽（唯讀）
  context --req R-1 --step 4                 這一步要用的素材（Markdown，唯讀）
  req-add --title T [--body-file F | --body TEXT]      req-set --id R-1 [--title T] [--status active|done|archived]
  start|reopen|run --req R-1 --step N        開始／重新開啟／請 Claude 做這一步（只回 agent_todo）
  skills --req R-1 --step N --set a,b        設定這一步用的技能
  save --req R-1 --step 1|4|6 [--file F | --text T | stdin | --from-spec] [--applies 1,2]
  done --req R-1 --step N [--force]
  ask --req R-1 --question Q [--options a,b] [--recommend R]    answer --req R-1 --seq N --answer A    skip --req R-1 --seq N
  ac-add --req R-1 --kind functional|system --text T [--confirmed]    ac-set --req R-1 --id AC-1 [--text T] [--kind K] [--status S]
  ac-confirm --req R-1 [--ids AC-1,AC-2]     ac-remove --req R-1 --id AC-1
  review-add --req R-1 --body B [--severity must|should|nit] [--skill S] [--round new|N] | --clean     review-set --req R-1 --id N --status adopted|dismissed
  approve --req R-1 --gate spec|design
  map-set|arch-set|jobs-set --req R-1 --file F.json [--replace] [--start YYYY-MM-DD]
  parse "開始 Step 2"                         文字捷徑 → ops JSON（只解析，不寫入）
--req 省略時：只有一個進行中的需求就用它。退出碼：0 成功、1 驗證失敗、2 系統錯誤。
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
    if not rows:                                   # 都做完了：只有一個需求就用它
        rows = [r[0] for r in cx.execute(f"SELECT id FROM cf_requirements {order}")]
    if len(rows) == 1:
        return rows[0]
    raise SystemExit(json.dumps({"ok": False, "errors": ["有 %d 個候選需求，請用 --req 指定：%s" % (len(rows), "、".join(rows) or "（沒有）")]}, ensure_ascii=False))


STEP_WORD = r"(?:step|步驟|第)\s*(\d)\s*(?:步)?"


def parse_text(text):
    """文字捷徑。一行一個；解析不了的列在 unparsed。需求 id 省略時用 req="@"，由呼叫端換成預設需求。"""
    ops, bad = [], []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        req = "@"
        m = re.match(r"(R-\d+)\s*[:：,，]?\s*(.*)", s)
        if m:
            req, s = m.group(1), m.group(2)
        low = s.lower()
        if m := re.fullmatch(r"(?:開始|start)\s*" + STEP_WORD, low):
            ops.append({"op": "factory.step.start", "req": req, "step": int(m.group(1))})
        elif m := re.fullmatch(r"(?:重新開啟|重開|reopen)\s*" + STEP_WORD, low):
            ops.append({"op": "factory.step.reopen", "req": req, "step": int(m.group(1))})
        elif m := re.fullmatch(STEP_WORD + r"\s*(?:完成|done)", low):
            ops.append({"op": "factory.step.done", "req": req, "step": int(m.group(1))})
        elif m := re.fullmatch(STEP_WORD + r"\s*(?:技能|skills?)\s*[:：]?\s*(.*)", low):
            raw = re.fullmatch(r".*?(?:技能|[sS]kills?)\s*[:：]?\s*(.*)", s).group(1)
            ops.append({"op": "factory.step.skills", "req": req, "step": int(m.group(1)),
                        "skills": [x.strip() for x in re.split(r"[,，、]", raw) if x.strip()]})
        elif m := re.fullmatch(r"(ac-\d+)\s*(確認|丟棄|待確認)", low):
            ops.append({"op": "factory.ac.set", "req": req, "id": m.group(1).upper(), "status": {"確認": "confirmed", "丟棄": "dropped", "待確認": "proposed"}[m.group(2)]})
        elif re.fullmatch(r"(?:確認全部驗收標準|確認所有驗收標準|confirm all)", low):
            ops.append({"op": "factory.ac.confirm", "req": req, "ids": "all"})
        elif m := re.fullmatch(r"(?:建議|review)\s*#?(\d+)\s*(採納|略過|待處理)", low):
            ops.append({"op": "factory.review.set", "req": req, "id": int(m.group(1)), "status": {"採納": "adopted", "略過": "dismissed", "待處理": "open"}[m.group(2)]})
        elif m := re.fullmatch(r"(?:跳過|略過)\s*q(\d+)", low):
            ops.append({"op": "factory.qa.skip", "req": req, "seq": int(m.group(1))})
        elif m := re.fullmatch(r"q(\d+)\s*(?:答|回答)\s*[:：]\s*(.+)", s, re.I):
            ops.append({"op": "factory.qa.answer", "req": req, "seq": int(m.group(1)), "answer": m.group(2).strip()})
        elif re.fullmatch(r"(?:approve|核准)\s*(?:final\s*)?(?:spec|規格)", low):
            ops.append({"op": "factory.approve", "req": req, "gate": "spec"})
        elif re.fullmatch(r"(?:approve|核准)\s*(?:design|設計|architecture|架構|feature\s*map)", low):
            ops.append({"op": "factory.approve", "req": req, "gate": "design"})
        elif m := re.fullmatch(r"新增需求\s*[:：]\s*(.+)", s):
            ops.append({"op": "factory.req.add", "title": m.group(1).strip()})
        else:
            bad.append(line)
    return ops, bad


def _read_json(path):
    raw = Path(path).read_text(encoding="utf-8") if path else sys.stdin.read()
    return json.loads(raw)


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
    P("ac-add", REQ, ("--kind", {"required": True}), ("--text", {"required": True}), ("--confirmed", {"action": "store_true"}))
    P("ac-set", REQ, ("--id", {"required": True}), "--text", "--kind", "--status")
    P("ac-confirm", REQ, "--ids")
    P("ac-remove", REQ, ("--id", {"required": True}))
    P("review-add", REQ, "--body", "--severity", "--skill", "--round", ("--clean", {"action": "store_true"}))
    P("review-set", REQ, ("--id", {"type": int, "required": True}), "--status", "--note")
    P("approve", REQ, ("--gate", {"required": True}))
    for n in ("map-set", "arch-set", "jobs-set"):
        P(n, REQ, "--file", ("--replace", {"action": "store_true"}), "--start")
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
                        print(f"{r['id']} {r['title']}　進度 {r['progress']}　目前：Step {r['current_step']} {r['current_title']}（{r['current_status']}）")
                        for s in r["steps"]:
                            print(f"  Step {s['n']} {s['title']:<28} {s['status']:<6} {'、'.join(s['skills'])}")
                        print(f"  問答 {r['qa']}　驗收標準已確認 {r['criteria']}　待處理 review {r['reviews_open']}　features {r['features']}　圖 {r['diagrams']}　job cards {r['jobs']}")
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
        o = {"op": "factory.step.skills", "req": rid, "step": a.step, "skills": [x.strip() for x in re.split(r"[,，]", a.set) if x.strip()]}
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
            o["options"] = [x.strip() for x in re.split(r"[,，]", a.options) if x.strip()]
        if a.recommend:
            o["recommend"] = a.recommend
    elif c == "answer":
        o = {"op": "factory.qa.answer", "req": rid, "seq": a.seq, "answer": a.answer}
    elif c == "skip":
        o = {"op": "factory.qa.skip", "req": rid, "seq": a.seq}
    elif c == "ac-add":
        o = {"op": "factory.ac.add", "req": rid, "kind": a.kind, "text": a.text, **({"confirmed": True} if a.confirmed else {})}
    elif c == "ac-set":
        o = {"op": "factory.ac.set", "req": rid, "id": a.id, **{k: v for k, v in (("text", a.text), ("kind", a.kind), ("status", a.status)) if v}}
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
    return common.cli_op(o, actor=a.actor, dry_run=a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
