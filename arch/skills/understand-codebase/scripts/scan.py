#!/usr/bin/env python3
"""scan.py: step 1 + 3. List .py files, hash them, find changed files, cut into batches.

Standard library only. Run from the project root (or pass --root).

  scan.py [--root .] [--dir .codegraph] [--full] [--exclude a,b]
          [--no-default-excludes] [--batch-lines 1500] [--batch-files 12]
          [--max-bytes 1000000]

Writes <dir>/work/scan.json. Clears <dir>/work/batches and <dir>/work/semantic
(one run = one fresh LLM pass; the durable result is <dir>/code-graph.json).
Hashes are SHA-256 (12 hex) of the bytes with CRLF turned into LF. They are only
used to detect changed source files here; they are not PM document hashes.
"""
import argparse
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone

DEFAULT_EXCLUDES = [
    ".git", "__pycache__", ".venv", "venv", "node_modules", "site-packages",
    "build", "dist", ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    ".eggs", "*.egg-info", ".codegraph",
]


def excluded(rel, patterns):
    parts = rel.split("/")
    for pat in patterns:
        if "/" in pat:
            if fnmatch.fnmatch(rel, pat) or rel.startswith(pat.rstrip("/") + "/"):
                return True
        elif any(fnmatch.fnmatch(p, pat) for p in parts):
            return True
    return False


def git_files(root):
    try:
        out = subprocess.run(
            ["git", "-C", root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True, check=True, timeout=60).stdout
    except Exception:
        return None
    return [p for p in out.decode("utf-8", "replace").split("\0") if p]


def walk_files(root, patterns):
    found = []
    for cur, dirs, files in os.walk(root):
        rel_dir = os.path.relpath(cur, root).replace(os.sep, "/")
        rel_dir = "" if rel_dir == "." else rel_dir
        dirs[:] = sorted(d for d in dirs
                         if not excluded((rel_dir + "/" + d).lstrip("/"), patterns))
        for f in sorted(files):
            found.append((rel_dir + "/" + f).lstrip("/"))
    return found


def git_commit(root):
    try:
        return subprocess.run(["git", "-C", root, "rev-parse", "--short", "HEAD"],
                              capture_output=True, check=True, timeout=20
                              ).stdout.decode().strip()
    except Exception:
        return ""


def file_hash(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()[:12]


def count_lines(data):
    n = data.count(b"\n")
    return n + (1 if data and not data.endswith(b"\n") else 0)


def load_prev(path):
    try:
        with open(path, encoding="utf-8") as f:
            g = json.load(f)
        return {n["path"]: n.get("hash") for n in g.get("nodes", []) if "path" in n}
    except Exception:
        return {}


def make_batches(items, max_lines, max_files):
    batches, cur, cur_lines = [], [], 0
    for path, lines in items:
        if cur and (cur_lines + lines > max_lines or len(cur) >= max_files):
            batches.append(cur)
            cur, cur_lines = [], 0
        cur.append(path)
        cur_lines += lines
    if cur:
        batches.append(cur)
    return batches


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--dir", default=".codegraph")
    ap.add_argument("--full", action="store_true", help="re-analyse every file")
    ap.add_argument("--exclude", default="", help="comma-separated extra globs")
    ap.add_argument("--no-default-excludes", action="store_true")
    ap.add_argument("--batch-lines", type=int, default=1500)
    ap.add_argument("--batch-files", type=int, default=12)
    ap.add_argument("--max-bytes", type=int, default=1000000)
    a = ap.parse_args(argv)

    root = os.path.abspath(a.root)
    if not os.path.isdir(root):
        print("ERROR: root is not a directory: " + root, file=sys.stderr)
        return 1
    out_dir = a.dir if os.path.isabs(a.dir) else os.path.join(root, a.dir)
    work = os.path.join(out_dir, "work")
    patterns = ([] if a.no_default_excludes else list(DEFAULT_EXCLUDES))
    patterns += [p.strip() for p in a.exclude.split(",") if p.strip()]

    listed = git_files(root)
    used_git = listed is not None
    if listed is None:
        listed = walk_files(root, patterns)
    rels = sorted(set(p.replace(os.sep, "/") for p in listed
                      if p.endswith(".py") and not excluded(p.replace(os.sep, "/"), patterns)
                      and os.path.isfile(os.path.join(root, p))))
    if not rels:
        print("ERROR: no .py files found under " + root, file=sys.stderr)
        return 1

    prev = load_prev(os.path.join(out_dir, "code-graph.json"))
    files, skipped = [], []
    for rel in rels:
        full = os.path.join(root, rel)
        try:
            size = os.path.getsize(full)
            if size > a.max_bytes:
                skipped.append({"path": rel, "reason": "larger than --max-bytes"})
                continue
            with open(full, "rb") as f:
                data = f.read()
        except OSError as e:
            skipped.append({"path": rel, "reason": "unreadable: %s" % e})
            continue
        h = file_hash(data)
        if rel not in prev:
            status = "new"
        elif prev[rel] != h:
            status = "changed"
        else:
            status = "unchanged"
        files.append({"path": rel, "lines": count_lines(data), "size": size, "hash": h,
                      "status": status, "needsAnalysis": a.full or status != "unchanged"})
    present = set(f["path"] for f in files)
    deleted = sorted(p for p in prev if p not in present)

    todo = [(f["path"], f["lines"]) for f in files if f["needsAnalysis"]]
    batches = make_batches(todo, a.batch_lines, a.batch_files)

    for sub in ("batches", "semantic"):
        shutil.rmtree(os.path.join(work, sub), ignore_errors=True)
    os.makedirs(os.path.join(work, "semantic"), exist_ok=True)
    os.makedirs(os.path.join(work, "batches"), exist_ok=True)

    count = lambda s: sum(1 for f in files if f["status"] == s)
    scan = {
        "format": "codegraph-scan/1",
        "root": root,
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "gitCommit": git_commit(root),
        "listedBy": "git" if used_git else "walk",
        "full": a.full,
        "files": files,
        "deleted": deleted,
        "skipped": skipped,
        "batches": batches,
        "stats": {"total": len(files), "new": count("new"), "changed": count("changed"),
                  "unchanged": count("unchanged"), "deleted": len(deleted),
                  "toAnalyse": len(todo), "batches": len(batches),
                  "lines": sum(f["lines"] for f in files)},
    }
    os.makedirs(work, exist_ok=True)
    with open(os.path.join(work, "scan.json"), "w", encoding="utf-8") as f:
        json.dump(scan, f, ensure_ascii=False, indent=1)
    s = scan["stats"]
    print("scan ok: %d files, %d lines | new %d, changed %d, unchanged %d, deleted %d | "
          "to analyse %d in %d batch(es)" % (s["total"], s["lines"], s["new"], s["changed"],
                                             s["unchanged"], s["deleted"], s["toAnalyse"],
                                             s["batches"]))
    if skipped:
        print("skipped %d file(s): %s" % (len(skipped), ", ".join(x["path"] for x in skipped[:5])))
    print("wrote " + os.path.join(work, "scan.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
