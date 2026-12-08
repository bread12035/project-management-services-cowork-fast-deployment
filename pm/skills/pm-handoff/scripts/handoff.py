#!/usr/bin/env python3
"""handoff.py: git-style handoff packets (handoff/3). Self-contained: standard library only, never touches the .db
and never imports pm/lib, so it can be pasted unchanged into a Claude Code environment (see bundle).

  status                         local head, remote head / acked, ahead / behind
  commit --items FILE --to code --message "..." [--stack]   build a packet from the output of crud.py export-items
  show   [FILE|stdin]            render as human-readable Markdown (a report adds a suggested pm-changes JSON)
  verify [FILE|stdin]            verify only, write nothing
  apply  [FILE|stdin]            write and log only if verification passes; a report updates acked
  make-report --reply-to HO-0007 --status applied [--progress T-106=100:review] [--notes ...]
  head --item spec:REQ-1         hash and version of a local item
  log                            packets recorded so far
  bundle                         print the bundle text to paste into Claude Code
Common options: --root DIR (default: env PM_ROOT, else the current folder), --me NAME (default: side in handoff/config.json)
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
VERSIONED = ("spec", "features", "arch", "infra_ref", "review")


# ---------- hash (same algorithm as hash.py) ----------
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


# ---------- pure functions (testable) ----------
def commit(packet, parent):
    """Sender side: add stream.parent and body_hash; commit id = body_hash."""
    packet = {**packet, "stream": {**packet["stream"], "parent": parent}}
    packet.pop("body_hash", None)
    packet["body_hash"] = body_hash(packet)
    return packet


def verify(packet, *, me, log, local_hash):
    """Receiver side: returns (ok, code, detail). log = applied packets [{commit,...}]; local_hash(kind,id) returns the local content hash, or None."""
    if packet.get("protocol") != "handoff/3":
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


# ---------- files and state ----------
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
            for base in (self.spec_dir, "specs/requests"):          # OpenSpec folders, then Request & Design folders
                p = self.root / base / iid / "spec.md"
                if p.exists():
                    return short_hash(p.read_text(encoding="utf-8"))
            return None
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
        raise ValueError("packet JSON not found (it may have been truncated)")
    return json.loads(t[i:j + 1])


def wrap(packet):
    return f"{BEGIN}\n```json\n{json.dumps(packet, ensure_ascii=False, indent=2)}\n```\n{END}\n"


def hnew(item):
    """New hash of an item (a report puts spec_seen as a plain string; everything else is {base,new})."""
    h = item.get("hash")
    return h.get("new") if isinstance(h, dict) else h


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


# ---------- commands ----------
def cmd_commit(c, a):
    r = c.remotes()
    to = a.to
    rem = r.setdefault(to, {"head": None, "acked": None, "seq": 0, "chain": [], "hashes": {}, "versions": {}})
    ahead = len(rem["chain"])
    if ahead and not a.stack:
        out({"ok": False, "error": "ahead_unacked", "ahead": ahead, "hint": f"{ahead} packets are still unacknowledged; add --stack to send several in a row (the receiver must paste them in order)"})
        return 1
    data = json.loads(Path(a.items).read_text(encoding="utf-8"))
    items = data["items"] if isinstance(data, dict) else data
    if not items:
        out({"ok": False, "error": "no items to hand over"})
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
            print(f"warning: {key} is over 50KB; consider splitting it", file=sys.stderr)
    pid = c.next_id()
    pkt = {"protocol": "handoff/3", "id": pid, "type": "sync" if a.sync else "push", "from": c.me, "to": to,
           "created_at": now_iso(), "scope": a.scope, "stream": {"name": c.stream, "seq": rem["seq"] + 1, "parent": None},
           "message": a.message, "items": items, "report_requested": ["test results", "deviations from the spec"]}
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
    print(f"# Saved to handoff/outbox/{pid}.txt; ahead={len(rem['chain'])}. Paste the whole block above to the receiver (including the BEGIN/END lines).", file=sys.stderr)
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
                changed.append({"item": key, "state": "changed" if now != h else "unchanged"})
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
    for it in pkt["items"]:               # write only after every check passes
        h = it.get("hash") if isinstance(it.get("hash"), dict) else {}
        if it["kind"] == "spec":
            base = "specs/requests" if re.fullmatch(r"REQ-\d+", it["id"]) else c.spec_dir
            p = c.root / base / it["id"] / "spec.md"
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
        extra["feature_change_requests"] = pkt.get("feature_change_requests", [])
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
    return {"format": "pm-changes/1", "batch_id": f"B-{datetime.now():%Y%m%d-%H%M%S}-{pkt['body_hash'][:4]}", "note": f"report {pkt['id']}", "ops": ops}


def cmd_show(c, a):
    pkt, rc = read_packet_or_fail(a)
    if rc:
        return rc
    L = [f"## Packet {pkt.get('id')} ({pkt.get('type')}) {pkt.get('from')} -> {pkt.get('to')}", "",
         f"- Time: {pkt.get('created_at')}  Scope: {pkt.get('scope')}", f"- Stream: {pkt['stream']['name']} #{pkt['stream']['seq']} (parent {pkt['stream']['parent']})",
         f"- Commit: {pkt.get('body_hash')}"]
    if pkt.get("message"):
        L.append(f"- Message: {pkt['message']}")
    L += ["", "### Items"]
    for it in pkt.get("items", []):
        h = it.get("hash")
        L.append(f"- {it['kind']}:{it['id']}" + (f"  hash {h.get('base')} -> {h.get('new')}" if isinstance(h, dict) else (f"  hash {h}" if h else "")))
    if pkt["type"] == "report":
        L += ["", f"### Report  Status: {pkt.get('status')}  Reply to: {pkt.get('reply_to')}"]
        L += [f"- Progress {p['task']}: {p.get('status')} {p.get('pct')}%" for p in pkt.get("progress", [])]
        L += [f"- Notes: {pkt['notes']}"] if pkt.get("notes") else []
        sc = suggest_changes(pkt)
        if sc:
            L += ["", "### Suggested pm-changes", "```json", json.dumps(sc, ensure_ascii=False, indent=2), "```"]
    print("\n".join(L))
    return 0


def cmd_make_report(c, a):
    arch = c.h / "archive" / f"{a.reply_to}.txt"
    if not arch.exists():
        arch = c.h / "inbox" / f"{a.reply_to}.txt"
    if not arch.exists():
        out({"ok": False, "error": f"packet {a.reply_to} to reply to was not found (it is only archived after apply)"})
        return 1
    orig = parse_packet(arch.read_text(encoding="utf-8"))
    to = orig["from"]
    prev = c.outbound(to, orig["stream"]["name"])
    pid = c.next_id()
    prog = []
    for spec in a.progress or []:
        m = re.fullmatch(r"(T-\d+)=(\d+)(?::(\w+))?", spec)
        if not m:
            out({"ok": False, "error": f"--progress format: T-106=100:review, got {spec}"})
            return 1
        prog.append({"task": m.group(1), "pct": int(m.group(2)), **({"status": m.group(3)} if m.group(3) else {})})
    pkt = {"protocol": "handoff/3", "id": pid, "type": "report", "from": c.me, "to": to, "created_at": now_iso(), "scope": orig.get("scope", "internal"),
           "stream": {"name": orig["stream"]["name"], "seq": len(prev) + 1, "parent": None}, "reply_to": a.reply_to, "accepted": orig["body_hash"],
           "status": a.status, "items": [{"kind": "spec_seen", "id": it["id"], "hash": c.local_hash("spec", it["id"])} for it in orig["items"] if it["kind"] == "spec"],
           "progress": prog, "deviations": [], "spec_change_requests": [], "feature_change_requests": [], "notes": a.notes or ""}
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
    print("# Restore the files into the project folder using the `=== FILE: path ===` separators below; side in handoff/config.json must be code. Read code-side-guide.md first.")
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
