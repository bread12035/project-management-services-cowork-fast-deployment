#!/usr/bin/env python3
"""project.py: one folder per project under projects/. project.sql (committed) is the data; project.db is rebuilt from it.

  python pm/project.py list
  python pm/project.py new <id> --name "Name"
  python pm/project.py run <id> <crud|factory|feature|arch|spec|report|init> [args...]   rebuild the db, run, save project.sql
  python pm/project.py build [--out F]                                                   one view.html with a project dropdown
"""
import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

PM = Path(__file__).resolve().parent
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
SCRIPTS = {"crud": "pm-crud/scripts/crud.py", "factory": "pm-factory/scripts/factory.py", "feature": "pm-feature/scripts/feature.py",
           "arch": "pm-arch/scripts/arch.py", "spec": "pm-spec/scripts/spec.py", "report": "pm-report/scripts/report.py",
           "init": "pm-db/scripts/init_db.py", "view": "pm-view/scripts/build_html.py"}


def base():
    """Folder that holds all projects. PM_PROJECTS overrides it (tests)."""
    return Path(os.environ.get("PM_PROJECTS") or PM.parent / "projects").resolve()


def ids():
    return sorted(p.parent.name for p in base().glob("*/project.json"))


def folder(pid):
    if pid not in ids():
        raise SystemExit(f"unknown project {pid!r}; projects: {', '.join(ids()) or '(none)'}")
    return base() / pid


def load(d):
    """Rebuild project.db from project.sql."""
    db = d / "project.db"
    db.unlink(missing_ok=True)
    cx = sqlite3.connect(db)
    try:
        cx.executescript((d / "project.sql").read_text(encoding="utf-8"))
    finally:
        cx.close()


def save(d):
    """Write project.db back to project.sql. Stable order, so an unchanged db gives an unchanged file."""
    cx = sqlite3.connect(d / "project.db")
    try:
        text = "\n".join(cx.iterdump()) + "\n"
    finally:
        cx.close()
    (d / "project.sql").write_text(text, encoding="utf-8", newline="\n")


def call(d, script, args, capture=False):
    env = dict(os.environ, PM_ROOT=str(d), PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, str(PM / "skills" / SCRIPTS[script]), *args], env=env, capture_output=capture, text=True)


def new(pid, name):
    if not ID_RE.fullmatch(pid):
        raise SystemExit("id must be lower-case letters, digits and '-'")
    d = base() / pid
    if d.exists():
        raise SystemExit(f"{d} already exists")
    (d / "docs").mkdir(parents=True)
    (d / "docs" / ".gitkeep").write_text("")
    ref = PM.parent / "arch" / "reference"
    shutil.copytree(ref, d / "arch" / "reference")
    (d / "project.json").write_text(json.dumps({"project_name": name}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p = call(d, "init", [], capture=True)
    if p.returncode:
        shutil.rmtree(d)
        raise SystemExit(p.stdout + p.stderr)
    save(d)
    print(json.dumps({"ok": True, "project": pid, "name": name}, ensure_ascii=False))


def build(out):
    sys.path.insert(0, str(PM / "skills" / "pm-view" / "scripts"))
    import build_html
    data = {"order": ids(), "projects": {}}
    for pid in data["order"]:
        d = folder(pid)
        load(d)
        p = call(d, "view", ["--data"], capture=True)
        if p.returncode:
            raise SystemExit(p.stdout + p.stderr)
        data["projects"][pid] = json.loads(p.stdout)
    html = build_html.build_all(data)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(out), "projects": data["order"], "bytes": len(html.encode("utf-8"))}))


def main():
    a = sys.argv[1:]
    if a[:1] == ["list"]:
        print(json.dumps([{"id": i, "name": json.loads((base() / i / "project.json").read_text(encoding="utf-8"))["project_name"]} for i in ids()], ensure_ascii=False))
    elif a[:1] == ["new"] and len(a) == 4 and a[2] == "--name":
        new(a[1], a[3])
    elif a[:1] == ["run"] and len(a) >= 3 and a[2] in SCRIPTS:
        d = folder(a[1])
        load(d)
        code = call(d, a[2], a[3:]).returncode
        save(d)
        return code
    elif a[:1] == ["build"]:
        ap = argparse.ArgumentParser()
        ap.add_argument("--out", default=str(PM.parent / "dist" / "view.html"))
        build(Path(ap.parse_args(a[1:]).out))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
