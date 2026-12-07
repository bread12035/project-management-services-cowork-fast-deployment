#!/usr/bin/env python3
"""handoff.py：git 式的交接封包（handoff/2）。自成一體：只用標準函式庫，不碰 .db、不 import pm/lib，
所以可以原樣貼到 Claude Code 環境（見 bundle）。

  status                         本地 head、遠端 head／acked、ahead／behind
  commit --items FILE --to code --message "..." [--stack]   由 crud.py export-items 的輸出產生封包
  show   [FILE|stdin]            轉成人讀 Markdown（report 會附建議套用的 pm-changes JSON）
  verify [FILE|stdin]            只驗證，不寫入
  apply  [FILE|stdin]            通過驗證才寫入並記 log；report 會更新 acked
  make-report --reply-to HO-0007 --status applied [--progress T-106=100:review] [--notes ...]
  head --item spec:notify-retry  本地項目的 hash、version
  log                            已記錄的封包
  bundle                         輸出可貼到 Claude Code 的套件文字
共用選項：--root DIR（預設環境變數 PM_ROOT，否則目前資料夾）、--me NAME（預設取 handoff/config.json 的 side）
"""
import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

BEGIN, END = "-----BEGIN HANDOFF-----", "-----END HANDOFF-----"
VERSIONED = ("spec", "dag", "arch", "infra_ref", "wiki", "domain")


# ---------- hash（與 hash.py 同一份演算法）----------
def norm_text(s):
    s = unicodedata.normalize("NFC", s.lstrip("﻿"))
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = "\n".join(line.rstrip(" \t") for line in s.split("\n")).rstrip("\n")
    return s + "\n" if s else ""


def short_hash(text):
    return hashlib.sha256(norm_text(text).encode("utf-8")).hexdigest()[:8]


def body_hash(packet):
    body = {k: v for k, v in packet.items() if k != "body_hash"}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]


# ---------- 純函式（可測）----------
def commit(packet, parent):
    """寄件端：補上 stream.parent 與 body_hash；commit id = body_hash。"""
    packet = {**packet, "stream": {**packet["stream"], "parent": parent}}
    packet.pop("body_hash", None)
    packet["body_hash"] = body_hash(packet)
    return packet


def verify(packet, *, me, log, local_hash):
    """收件端：回傳 (ok, code, detail)。log＝已套用封包 [{commit,...}]；local_hash(kind,id) 回傳本地內容 hash，沒有則 None。"""
    if packet.get("protocol") != "handoff/2":
        return False, "bad_protocol", packet.get("protocol")
    if packet.get("to") != me:
        return False, "wrong_recipient", packet.get("to")
    if packet.get("body_hash") != body_hash(packet):
        return False, "bad_body_hash", None
    head = log[-1]["commit"] if log else None
    if any(e["commit"] == packet["body_hash"] for e in log):
        return True, "already_applied", None
    if packet["stream"]["parent"] != head:
        return False, "missing_parent", {"need_from": head}
    for it in packet.get("items", []):
        h = it.get("hash")
        if isinstance(h, dict) and it["kind"] in VERSIONED and local_hash(it["kind"], it["id"]) != h.get("base"):
            return False, "base_mismatch", {"item": f'{it["kind"]}:{it["id"]}'}
    return True, "ok", None


# ---------- 檔案與狀態 ----------
class Ctx:
    def __init__(self, root, me=None):
        self.root = Path(root).resolve()
        self.h = self.root / "handoff"
        for d in ("inbox", "outbox", "archive", "state"):
            (self.h / d).mkdir(parents=True, exist_ok=True)
        self.cfg = self._json(self.h / "config.json", {})
        self.me = me or self.cfg.get("side", "cowork")
        self.stream = self.cfg.get("stream", "default")
        self.spec_dir = self.cfg.get("spec_dir", "specs/openspec")

    @staticmethod
    def _json(p, default):
        try:
            return json.loads(Path(p).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return default

    def remotes(self):
        return self._json(self.h / "remotes.json", {})

    def save_remotes(self, r):
        (self.h / "remotes.json").write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def log(self):
        p = self.h / "log.jsonl"
        if not p.exists():
            return []
        return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]

    def add_log(self, entry):
        with open(self.h / "log.jsonl", "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")

    def inbound(self, sender, stream):
        return [e for e in self.log() if e.get("dir") == "in" and e.get("from") == sender and e.get("stream") == stream]

    def outbound(self, to, stream):
        return [e for e in self.log() if e.get("dir") == "out" and e.get("to") == to and e.get("stream") == stream]

    def state_file(self, kind, iid):
        return self.h / "state" / (re.sub(r"[^\w.\-+]", "_", f"{kind}-{iid}") + ".json")

    def local_hash(self, kind, iid):
        if kind == "spec":
            p = self.root / self.spec_dir / iid / "spec.md"
            return short_hash(p.read_text(encoding="utf-8")) if p.exists() else None
        d = self._json(self.state_file(kind, iid), None)
        return d.get("hash") if d else None

    def next_id(self):
        n = 0
        for d in ("outbox", "archive", "inbox"):
            for f in (self.h / d).glob("HO-*.txt"):
                m = re.match(r"HO-(\d+)", f.name)
                n = max(n, int(m.group(1)) if m else 0)
        return f"HO-{n + 1:04d}"


def read_input(arg):
    text = Path(arg).read_text(encoding="utf-8") if arg and arg != "-" else sys.stdin.read()
    return text


def parse_packet(text):
    t = text
    if BEGIN in t and END in t:
        t = t.split(BEGIN, 1)[1].split(END, 1)[0]
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < i:
        raise ValueError("找不到封包 JSON（可能被截斷）")
    return json.loads(t[i:j + 1])


def wrap(packet):
    return f"{BEGIN}\n```json\n{json.dumps(packet, ensure_ascii=False, indent=2)}\n```\n{END}\n"


def hnew(item):
    """項目的新 hash（回條的 spec_seen 直接放字串，其餘是 {base,new}）。"""
    h = item.get("hash")
    return h.get("new") if isinstance(h, dict) else h


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


# ---------- 命令 ----------
def cmd_commit(c, a):
    r = c.remotes()
    to = a.to
    rem = r.setdefault(to, {"head": None, "acked": None, "seq": 0, "chain": [], "hashes": {}, "versions": {}})
    ahead = len(rem["chain"])
    if ahead and not a.stack:
        out({"ok": False, "error": "ahead_unacked", "ahead": ahead, "hint": f"還有 {ahead} 個封包未被確認；要連續送出請加 --stack（對方須依序貼上）"})
        return 1
    data = json.loads(Path(a.items).read_text(encoding="utf-8"))
    items = data["items"] if isinstance(data, dict) else data
    if not items:
        out({"ok": False, "error": "沒有項目可交接"})
        return 1
    new_hashes, new_versions = {}, {}
    for it in items:
        key = f"{it['kind']}:{it['id']}"
        if it["kind"] == "spec" and it.get("content") is not None:
            it.setdefault("hash", {})["new"] = short_hash(it["content"])
        if it.get("hash"):
            it["hash"]["base"] = rem["hashes"].get(key)
            new_hashes[key] = it["hash"]["new"]
        if it.get("version"):
            it["version"]["base"] = rem["versions"].get(key)
            new_versions[key] = it["version"]["new"]
        if it["kind"] == "spec" and len(it.get("content", "").encode("utf-8")) > 50_000:
            print(f"⚠ {key} 超過 50KB，建議拆檔", file=sys.stderr)
    pid = c.next_id()
    pkt = {"protocol": "handoff/2", "id": pid, "type": "sync" if a.sync else "push", "from": c.me, "to": to,
           "created_at": now_iso(), "scope": a.scope, "stream": {"name": c.stream, "seq": rem["seq"] + 1, "parent": None},
           "message": a.message, "items": items, "report_requested": ["測試結果", "偏離規格之處"]}
    parent = None if a.sync else rem["head"]
    pkt = commit(pkt, parent)
    text = wrap(pkt)
    (c.h / "outbox" / f"{pid}.txt").write_text(text, encoding="utf-8")
    rem["head"], rem["seq"] = pkt["body_hash"], rem["seq"] + 1
    rem["chain"].append(pkt["body_hash"])
    rem["hashes"].update(new_hashes)
    rem["versions"].update(new_versions)
    c.save_remotes(r)
    c.add_log({"commit": pkt["body_hash"], "id": pid, "at": pkt["created_at"], "dir": "out", "to": to, "from": c.me,
               "stream": c.stream, "type": pkt["type"], "message": a.message,
               "items": [{"kind": i["kind"], "id": i["id"], "hash": hnew(i)} for i in items]})
    print(text)
    print(f"# 已存到 handoff/outbox/{pid}.txt；ahead={len(rem['chain'])}。把上面整段貼到對方（含 BEGIN/END 兩行）。", file=sys.stderr)
    return 0


def cmd_status(c, a):
    r = c.remotes()
    rows = {}
    for to, rem in r.items():
        changed = []
        for key, h in rem.get("hashes", {}).items():
            kind, _, iid = key.partition(":")
            if kind == "spec":
                now = c.local_hash("spec", iid)
                changed.append({"item": key, "state": "有變更" if now != h else "無變更"})
        rows[to] = {"head": rem.get("head"), "acked": rem.get("acked"), "ahead": len(rem.get("chain", [])), "behind": 0, "items": changed}
    inb = [e for e in c.log() if e.get("dir") == "in"]
    out({"me": c.me, "stream": c.stream, "remotes": rows, "last_in": inb[-1]["commit"] if inb else None,
         "log_entries": len(c.log())})
    return 0


def read_packet_or_fail(a):
    try:
        return parse_packet(read_input(a.file)), None
    except (ValueError, OSError) as e:
        out({"ok": False, "status": "blocked", "code": "unparsable", "detail": str(e)})
        return None, 1


def cmd_verify(c, a, apply=False):
    pkt, rc = read_packet_or_fail(a)
    if rc:
        return rc
    log = c.inbound(pkt.get("from"), pkt.get("stream", {}).get("name"))
    ok, code, detail = verify(pkt, me=c.me, log=log, local_hash=c.local_hash)
    res = {"ok": ok, "status": "ok" if ok else "blocked", "code": code, "detail": detail, "packet": pkt.get("id"), "commit": pkt.get("body_hash")}
    if not ok or code == "already_applied" or not apply:
        out(res)
        return 0 if ok else 1
    written = []
    for it in pkt["items"]:
        h = it.get("hash") if isinstance(it.get("hash"), dict) else {}
        if it["kind"] == "spec":
            if short_hash(it.get("content", "")) != h.get("new"):
                out({**res, "ok": False, "status": "blocked", "code": "hash_new_mismatch", "detail": {"item": f"spec:{it['id']}"}})
                return 1
    for it in pkt["items"]:               # 全部檢查通過才寫
        h = it.get("hash") if isinstance(it.get("hash"), dict) else {}
        if it["kind"] == "spec":
            p = c.root / c.spec_dir / it["id"] / "spec.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(it["content"], encoding="utf-8")
        elif pkt["type"] != "report":
            c.state_file(it["kind"], it["id"]).write_text(json.dumps({"hash": h.get("new"), "data": it}, ensure_ascii=False, indent=2), encoding="utf-8")
        written.append(f"{it['kind']}:{it['id']}")
    c.add_log({"commit": pkt["body_hash"], "id": pkt["id"], "at": now_iso(), "dir": "in", "from": pkt["from"], "to": c.me,
               "stream": pkt["stream"]["name"], "type": pkt["type"], "items": [{"kind": i["kind"], "id": i["id"], "hash": hnew(i)} for i in pkt["items"]]})
    (c.h / "archive" / f"{pkt['id']}.txt").write_text(wrap(pkt), encoding="utf-8")
    extra = {}
    if pkt["type"] == "report":
        r = c.remotes()
        rem = r.get(pkt["from"])
        if rem and pkt.get("accepted") in rem.get("chain", []):
            idx = rem["chain"].index(pkt["accepted"])
            rem["chain"] = rem["chain"][idx + 1:]
            rem["acked"] = pkt["accepted"]
            c.save_remotes(r)
            extra["acked"] = rem["acked"]
            extra["ahead"] = len(rem["chain"])
        extra["suggested_changes"] = suggest_changes(pkt)
        extra["spec_change_requests"] = pkt.get("spec_change_requests", [])
        extra["dag_change_requests"] = pkt.get("dag_change_requests", [])
    out({**res, "status": "applied", "written": written, **extra})
    return 0


def suggest_changes(pkt):
    ops = []
    for p in pkt.get("progress", []):
        o = {"op": "task.set", "id": p["task"]}
        if "status" in p:
            o["status"] = p["status"]
        if "pct" in p:
            o["pct"] = p["pct"]
        ops.append(o)
    if not ops:
        return None
    return {"format": "pm-changes/1", "batch_id": f"B-{datetime.now():%Y%m%d-%H%M%S}-{pkt['body_hash'][:4]}", "note": f"回條 {pkt['id']}", "ops": ops}


def cmd_show(c, a):
    pkt, rc = read_packet_or_fail(a)
    if rc:
        return rc
    L = [f"## 封包 {pkt.get('id')}（{pkt.get('type')}）{pkt.get('from')} → {pkt.get('to')}", "",
         f"- 時間：{pkt.get('created_at')}　範圍：{pkt.get('scope')}", f"- stream：{pkt['stream']['name']} #{pkt['stream']['seq']}（parent {pkt['stream']['parent']}）",
         f"- commit：{pkt.get('body_hash')}"]
    if pkt.get("message"):
        L.append(f"- 說明：{pkt['message']}")
    L += ["", "### 項目"]
    for it in pkt.get("items", []):
        h = it.get("hash")
        L.append(f"- {it['kind']}:{it['id']}" + (f"　hash {h.get('base')} → {h.get('new')}" if isinstance(h, dict) else (f"　hash {h}" if h else "")))
    if pkt["type"] == "report":
        L += ["", f"### 回條　狀態：{pkt.get('status')}　對應 {pkt.get('reply_to')}"]
        L += [f"- 進度 {p['task']}：{p.get('status')} {p.get('pct')}%" for p in pkt.get("progress", [])]
        L += [f"- 備註：{pkt['notes']}"] if pkt.get("notes") else []
        sc = suggest_changes(pkt)
        if sc:
            L += ["", "### 建議套用的 pm-changes", "```json", json.dumps(sc, ensure_ascii=False, indent=2), "```"]
    print("\n".join(L))
    return 0


def cmd_make_report(c, a):
    arch = c.h / "archive" / f"{a.reply_to}.txt"
    if not arch.exists():
        arch = c.h / "inbox" / f"{a.reply_to}.txt"
    if not arch.exists():
        out({"ok": False, "error": f"找不到要回覆的封包 {a.reply_to}（先 apply 才會存到 archive）"})
        return 1
    orig = parse_packet(arch.read_text(encoding="utf-8"))
    to = orig["from"]
    prev = c.outbound(to, orig["stream"]["name"])
    pid = c.next_id()
    prog = []
    for spec in a.progress or []:
        m = re.fullmatch(r"(T-\d+)=(\d+)(?::(\w+))?", spec)
        if not m:
            out({"ok": False, "error": f"--progress 格式：T-106=100:review，收到 {spec}"})
            return 1
        prog.append({"task": m.group(1), "pct": int(m.group(2)), **({"status": m.group(3)} if m.group(3) else {})})
    pkt = {"protocol": "handoff/2", "id": pid, "type": "report", "from": c.me, "to": to, "created_at": now_iso(), "scope": orig.get("scope", "internal"),
           "stream": {"name": orig["stream"]["name"], "seq": len(prev) + 1, "parent": None}, "reply_to": a.reply_to, "accepted": orig["body_hash"],
           "status": a.status, "items": [{"kind": "spec_seen", "id": it["id"], "hash": c.local_hash("spec", it["id"])} for it in orig["items"] if it["kind"] == "spec"],
           "progress": prog, "deviations": [], "spec_change_requests": [], "dag_change_requests": [], "notes": a.notes or ""}
    if a.status == "blocked":
        pkt["reason"], pkt["need_from"] = a.reason or "", a.need_from or ""
    pkt = commit(pkt, prev[-1]["commit"] if prev else None)
    (c.h / "outbox" / f"{pid}.txt").write_text(wrap(pkt), encoding="utf-8")
    c.add_log({"commit": pkt["body_hash"], "id": pid, "at": pkt["created_at"], "dir": "out", "to": to, "from": c.me, "stream": pkt["stream"]["name"], "type": "report", "items": []})
    print(wrap(pkt))
    return 0


def cmd_head(c, a):
    kind, _, iid = a.item.partition(":")
    h = c.local_hash(kind, iid)
    out({"item": a.item, "hash": h, "exists": h is not None})
    return 0 if h else 1


def cmd_log(c, a):
    for e in c.log():
        print(json.dumps(e, ensure_ascii=False))
    return 0


def cmd_bundle(c, a):
    here = Path(__file__).resolve().parent
    skill = here.parent
    files = [("pm/skills/pm-handoff/scripts/hash.py", here / "hash.py"), ("pm/skills/pm-handoff/scripts/handoff.py", here / "handoff.py"),
             ("pm/skills/pm-handoff/SKILL.md", skill / "SKILL.md"), ("pm/skills/pm-handoff/references/code-side-guide.md", skill / "references" / "code-side-guide.md"),
             ("handoff/config.json", None)]
    print("# 請依下列 `=== FILE: 路徑 ===` 分隔線把檔案還原到專案資料夾；handoff/config.json 的 side 必須是 code。先讀 code-side-guide.md。")
    for rel, src in files:
        body = json.dumps({"side": "code", "stream": c.stream, "spec_dir": c.spec_dir}, ensure_ascii=False, indent=2) + "\n" if src is None else src.read_text(encoding="utf-8")
        print(f"=== FILE: {rel} ===")
        print(body.rstrip("\n"))
        print(f"=== END FILE: {rel} ===")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=os.environ.get("PM_ROOT") or os.getcwd())
    ap.add_argument("--me")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status"); sub.add_parser("log"); sub.add_parser("bundle")
    p = sub.add_parser("commit"); p.add_argument("--items", required=True); p.add_argument("--to", required=True); p.add_argument("--message", default="")
    p.add_argument("--stack", action="store_true"); p.add_argument("--sync", action="store_true"); p.add_argument("--scope", default="internal", choices=["internal", "external-safe"])
    for n in ("show", "verify", "apply"):
        p = sub.add_parser(n); p.add_argument("file", nargs="?")
    p = sub.add_parser("make-report"); p.add_argument("--reply-to", required=True); p.add_argument("--status", default="applied", choices=["applied", "partial", "blocked"])
    p.add_argument("--progress", action="append"); p.add_argument("--notes"); p.add_argument("--reason"); p.add_argument("--need-from", dest="need_from")
    p = sub.add_parser("head"); p.add_argument("--item", required=True)
    a = ap.parse_args(argv)
    c = Ctx(a.root, a.me)
    fn = {"status": cmd_status, "log": cmd_log, "bundle": cmd_bundle, "commit": cmd_commit, "show": cmd_show,
          "verify": lambda c, a: cmd_verify(c, a, False), "apply": lambda c, a: cmd_verify(c, a, True),
          "make-report": cmd_make_report, "head": cmd_head}[a.cmd]
    return fn(c, a)


if __name__ == "__main__":
    sys.exit(main())
