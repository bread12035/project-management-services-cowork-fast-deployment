"""Software Factory: Handoff ops. The codebase is packed into ONE md plus expand_deploy.py by the pack-deploy-to-onprem skill.

  factory.pack.request  (R) ask Claude to pack a project folder with the pack-deploy-to-onprem skill (scan, security questions in the chat, pack, verify)
  factory.pack.save     (W) record the result: specs/pack/PK-n/<name>-package.md + expand_deploy.py + meta.json (git-ignored: a package holds the whole codebase)

The skill does the work (and asks the user about secrets and .db files); this op only checks that the two files belong together and stores them.
The page shows both files so the user can copy them. The package may contain secrets the user allowed: never share the artifact that shows it.
"""
import hashlib
import json
import re

import common
import ops_code
import ops_factory
from ops import OpError, chg, need, op

SKILL = "pack-deploy-to-onprem"
PACK_LIMIT = 25 * 1048576                        # bytes of package.md accepted
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}")
BOOT_RE = re.compile(r'<!--EXPAND_DEPLOY:BOOTSTRAP (\{.*?\})-->')


def _next(root):
    base = common.abspath("specs/pack")
    nums = [int(p.name[3:]) for p in base.glob("PK-[0-9]*") if p.is_dir() and p.name[3:].isdigit()] if base.exists() else []
    return f"PK-{max(nums, default=0) + 1}"


@op("factory.pack.request", "R")
def pack_request(cx, o, ctx):
    project = (o.get("project") or "").strip() or None
    item = {"op": "factory.pack", "project": project, "load_skills": [SKILL],
            "how": f"Load {SKILL} and run it with the user in this chat. Follow it in order: confirm the project folder, scan, ask the security questions "
                   "(secrets, keys, .db data) all at once with a recommended default, pack into a clean folder outside the project, and only accept the result when the script prints "
                   "\"verified\": true. Never paste secret values anywhere, never add --allow-sensitive on your own, and do not run --run-steps. "
                   "Then record the two files with factory.pack.save (package = the text of <name>-package.md, expand = the text of expand_deploy.py, name, "
                   "sha256 = the md sha256 from the pack summary, files, excluded, redacted = placeholder ids, db, steps, warnings). The page shows both files for the user to copy."}
    if not project:
        item["ask"] = "No project folder was given. Ask the user which folder to pack (list candidates that hold .py, .db or SKILL.md files); do not guess."
        if ops_code.default_repo(cx):
            item["suggest"] = ops_code.default_repo(cx)
    ctx["agent_todo"].append(item)
    return []


@op("factory.pack.save")
def pack_save(cx, o, ctx):
    need(o, "name", "package", "expand")
    name = str(o["name"]).strip()
    if not NAME_RE.fullmatch(name):
        raise OpError("name may only use letters, digits, dot, dash and underscore")
    pkg, tool = str(o["package"]), str(o["expand"])
    pb, tb = pkg.encode("utf-8"), tool.encode("utf-8")
    if len(pb) > PACK_LIMIT:
        raise OpError(f"the package is {len(pb) // 1048576} MB; the limit is {PACK_LIMIT // 1048576} MB (pack again with --db-mode schema or exclude big files)")
    if "<!--EXPAND_DEPLOY:MANIFEST-->" not in pkg or "<!--EXPAND_DEPLOY:END" not in pkg:
        raise OpError("package is not a pack-deploy-to-onprem md (the MANIFEST or END marker is missing)")
    m = BOOT_RE.search(pkg)
    boot = None
    if m:
        try:
            boot = json.loads(m.group(1).replace("\\u003e", ">")).get("sha256")
        except ValueError:
            boot = None
    if not boot or boot != hashlib.sha256(tb).hexdigest():
        raise OpError("expand_deploy.py does not belong to this package (its sha256 differs from the BOOTSTRAP block); send the two files the skill produced together")
    sha = hashlib.sha256(pb).hexdigest()
    if o.get("sha256") and str(o["sha256"]).strip().lower() != sha:
        raise OpError("the package sha256 differs from the one the pack summary reported; the text was changed on the way")
    pid = _next(cx)
    folder = f"specs/pack/{pid}"
    meta = {"id": pid, "name": name, "package_file": f"{name}-package.md", "tool_file": "expand_deploy.py", "sha256": sha, "tool_sha256": boot, "md_bytes": len(pb),
            "files": o.get("files"), "project": o.get("project"), "excluded": o.get("excluded") or [], "redacted": o.get("redacted") or [], "db": o.get("db"),
            "steps": o.get("steps") or [], "warnings": o.get("warnings") or [], "skills": o.get("skills") or []}
    ops_factory._queue(ctx, f"{folder}/{name}-package.md", pkg)
    ops_factory._queue(ctx, f"{folder}/expand_deploy.py", tool)
    ops_factory._queue(ctx, f"{folder}/meta.json", json.dumps(meta, ensure_ascii=False, indent=1))
    ctx["outputs"].append({"op": "factory.pack.save", "id": pid, "sha256": sha})
    return [chg(f"PK:{pid}", "factory.pack.save", f"packed {name}: {meta['files'] or '?'} files, {len(pb) // 1024} KB, sha256 {sha[:12]}", "sha256", None, sha[:12])]
