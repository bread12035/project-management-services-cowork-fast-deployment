"""Read-only helpers for the Software Factory flow: view data (viewdata) and what factory.py status / context share. Never writes the database."""
import json
from datetime import datetime
import sqlite3

import common
import ops_factory as F

DOC_LIMIT = 30_000
PACK_EMBED_LIMIT = 6 * 1048576               # bytes of package.md the view embeds (only for the newest package)


def _skill_catalog(cfg):
    return (cfg.get("factory") or {}).get("skill_catalog") or []


def meta(cfg):
    fc = cfg.get("factory") or {}
    defaults = fc.get("step_skills") or {}
    return {"header_prefix": fc.get("header_prefix", "Software Factory"), "phase": fc.get("phase", "spec"),
            "max_criteria": int(fc.get("max_criteria", 20)), "skill_catalog": _skill_catalog(cfg),
            "steps": [{"n": n, "key": k, "title": t, "default_skills": defaults.get(str(n), []), "how": F.HOW[n],
                       "edit": n in F.EDITABLE} for n, (k, t) in F.STEPS.items()]}


def _current(steps):
    for s in steps:
        if s["status"] == "doing":
            return s["n"]
    for s in steps:
        if s["status"] != "done":
            return s["n"]
    return 8


def _doc(path):
    if not path:
        return ""
    p = common.abspath(path)
    if not p.exists():
        return ""
    t = p.read_text(encoding="utf-8")
    return t if len(t) <= DOC_LIMIT else t[:DOC_LIMIT] + "\n... (too long, cut; read the file for the full text)"


def _text_file(rel, name=None):
    """(text, exists) of a file under the project root; the text is cut like the step documents."""
    p = common.abspath(rel + (name or ""))
    if not p.is_file():
        return "", False
    t = p.read_text(encoding="utf-8")
    return (t if len(t) <= DOC_LIMIT else t[:DOC_LIMIT] + "\n... (too long, cut; read the file for the full text)"), True


def codegraph():
    """The saved code map (specs/codegraph/code-graph.json, output of the understand-codebase skill), trimmed for the view. None when absent or unreadable."""
    import ops_code
    f = common.abspath(ops_code.CODEGRAPH_PATH)
    if not f.is_file():
        return None
    try:
        g = json.loads(f.read_text(encoding="utf-8"))
    except ValueError:
        return None
    if not isinstance(g, dict) or g.get("format") != "code-graph/1":
        return None
    nodes = []
    for n in g.get("nodes", []):
        sy = n.get("symbols") or {}
        d = {k: n.get(k) for k in ("id", "path", "name", "package", "lines", "role", "layer", "complexity", "summary", "tags", "howToRead",
                                   "entryHints", "ioHints", "externalModules", "fanIn", "fanOut", "level", "inCycle", "parseError")}
        d["classes"] = [c.get("name") for c in sy.get("classes", [])]
        d["functions"] = [x.get("name") for x in sy.get("functions", [])][:40]
        nodes.append(d)
    return {"project": g.get("project") or {}, "nodes": nodes, "edges": g.get("edges", []), "layers": g.get("layers", []), "tour": g.get("tour", []),
            "external": g.get("external", []), "cycles": g.get("cycles", []), "entry": [e.get("id") for e in g.get("entryCandidates", [])]}


def pack_runs():
    """Packages made by the pack-deploy-to-onprem skill (specs/pack/PK-n/). Only the newest one carries the file texts."""
    base = common.abspath("specs/pack")
    runs = []
    for d in sorted((p for p in base.glob("PK-[0-9]*") if p.is_dir() and p.name[3:].isdigit()), key=lambda p: -int(p.name[3:])) if base.exists() else []:
        try:
            meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        meta["created_at"] = datetime.fromtimestamp((d / "meta.json").stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        meta["package"] = meta["expand"] = None
        if not runs:                                                        # newest only
            pkg, tool = d / meta["package_file"], d / meta["tool_file"]
            meta["too_big"] = pkg.is_file() and pkg.stat().st_size > PACK_EMBED_LIMIT
            if pkg.is_file() and not meta["too_big"]:
                meta["package"] = pkg.read_text(encoding="utf-8", newline="")
            if tool.is_file():
                meta["expand"] = tool.read_text(encoding="utf-8", newline="")
        runs.append(meta)
    return runs


def proto_items():
    """Prototypes (front end) and workflows (back end) saved under specs/prototypes/<scope>/<kind>/. The files are embedded so the view stays one file."""
    base = common.abspath("specs/prototypes")
    items = []
    for mp in sorted(base.glob("*/*/meta.json")) if base.exists() else []:
        try:
            meta = json.loads(mp.read_text(encoding="utf-8"))
            body = (mp.parent / meta["file"]).read_text(encoding="utf-8", newline="")
        except (OSError, ValueError, KeyError):
            continue
        if meta.get("kind") == "backend":
            try:
                meta["workflow"] = json.loads(body)
            except ValueError:
                continue
        else:
            meta["html"] = body
        items.append(meta)
    items.sort(key=lambda m: (m.get("scope") != "project", common.natural(str(m.get("scope"))), m.get("kind")))
    return items


def code_data(cx, feats_view=None, tasks=None):
    """Code, Code Review with Eng. and Skills Diagnosis pages (read-only). Empty when the database has no such tables."""
    import ops_code
    out = {"default_repo": None, "min_coverage": ops_code.MIN_COVERAGE, "features": [], "runs": [], "walkthroughs": [], "diagnoses": [], "redteam": [], "debuglogs": [], "comparisons": [], "codegraph": None, "proto": [], "git": {"integration": "dev", "release": "main"}, "pack": {"runs": [], "embed_limit": PACK_EMBED_LIMIT}}
    out["codegraph"] = codegraph()
    out["pack"]["runs"] = pack_runs()
    out["proto"] = proto_items()
    out["git"] = ops_code.git_flow()
    try:
        out["default_repo"] = ops_code.default_repo(cx)
        nodes = (feats_view or {}).get("nodes", [])
        fmap = {n["id"]: n for n in nodes}
        tmap = {t["id"]: t for t in tasks or []}
        parents = {n.get("parent_id") for n in nodes if n.get("parent_id")}
        runs = common.fetch(cx, "SELECT * FROM cf_code_runs ORDER BY id DESC")
        for r in runs:
            r["results"] = common.jload(r["results"], None)
        out["runs"] = runs
        steps = {}
        for rid, n, st in cx.execute("SELECT req_id, step, status FROM cf_steps"):
            steps.setdefault(rid, {})[n] = st
        for n in nodes:
            fid = n["id"]
            row = cx.execute("SELECT req_id, meta FROM cf_links WHERE kind='feature' AND ref=? ORDER BY rowid LIMIT 1", (fid,)).fetchone()
            rid = row[0] if row else None
            ac = common.jload(row[1], {}).get("ac", []) if row else []
            sts = steps.get(rid, {})
            pending = next((k for k in sorted(sts) if sts[k] != "done"), None)
            deps = [{"id": d, "done": (fmap.get(d) or {}).get("status") == "done"} for d in n.get("deps", [])]
            leaf = fid not in parents
            lock = None
            if rid is None:
                lock = "Not part of a requirement's Feature Map"
            elif pending:
                lock = f"{rid} Step {pending} is not done yet"
            elif leaf and any(not d["done"] for d in deps):
                lock = "Needs " + ", ".join(d["id"] for d in deps if not d["done"]) + " first"
            mine = [r for r in runs if r["feature_id"] == fid]
            out["features"].append({
                "id": fid, "title": n["title"], "status": n["status"], "parent": n.get("parent_id"), "leaf": leaf, "req": rid, "ac": ac, "deps": deps, "lock": lock,
                "tasks": [{"id": t, "title": (tmap.get(t) or {}).get("title", ""), "status": (tmap.get(t) or {}).get("status", "")} for t in n.get("task_ids", [])],
                "run": mine[0] if mine else None,
                "upstream_changed": n["status"] == "done" and any(sts.get(k) == "stale" for k in (3, 6))})
        for w in common.fetch(cx, "SELECT * FROM cf_walkthroughs ORDER BY scope"):
            text, exists = _text_file(w["path"])
            w["text"], w["exists"] = text, exists
            w["modified"] = bool(exists and w["hash"] and common.file_hash(w["path"]) != w["hash"])
            last = cx.execute("SELECT MAX(finished_at) FROM cf_code_runs WHERE feature_id=? AND status='passed'", (w["scope"],)).fetchone()[0] if w["scope"] != "project" else None
            w["stale"] = bool(last and last > w["updated_at"])
            out["walkthroughs"].append(w)
        try:
            red = common.fetch(cx, "SELECT * FROM cf_red_team ORDER BY CAST(substr(id,4) AS INTEGER) DESC")
        except sqlite3.OperationalError:                                   # a v4 database without the table yet
            red = []
        for r in red:
            r["failure_types"] = common.jload(r["failure_types"], [])
            r["reruns"] = common.jload(r["reruns"], [])
            r["report"], r["exists"] = _text_file(r["report_path"])
            r["cases"] = _text_file(r["cases_path"])[0] if r["cases_path"] else ""
            out["redteam"].append(r)
        for key, sql in (("debuglogs", "SELECT * FROM cf_debug_logs ORDER BY CAST(substr(id,4) AS INTEGER) DESC"),
                         ("comparisons", "SELECT * FROM cf_comparisons ORDER BY CAST(substr(id,4) AS INTEGER) DESC")):
            try:
                rows = common.fetch(cx, sql)
            except sqlite3.OperationalError:                               # a v5 database without the table yet
                rows = []
            for r in rows:
                if key == "debuglogs":
                    r["log"], _ = _text_file(r["log_path"])
                    r["log"] = r["log"][:20000]
                    r["analysis"], r["exists"] = _text_file(r["analysis_path"]) if r["analysis_path"] else ("", False)
                else:
                    r["report"], r["exists"] = _text_file(r["report_path"])
                out[key].append(r)
        for d in common.fetch(cx, "SELECT * FROM cf_skill_diagnoses ORDER BY CAST(substr(id,4) AS INTEGER) DESC"):
            d["source"], _ = _text_file(d["path"], "source.md")
            d["diagnosis"], _ = _text_file(d["path"], "diagnosis.md")
            out["diagnoses"].append(d)
    except sqlite3.OperationalError:
        pass
    return out


def build(cx, cfg, feats_view=None, tasks=None):
    """Data for the view. An older database without the cf_* tables gets an empty result so the view still opens."""
    out = {"meta": meta(cfg), "requirements": [], "code": code_data(cx, feats_view, tasks)}
    try:
        reqs = common.fetch(cx, "SELECT * FROM cf_requirements ORDER BY CAST(substr(id,3) AS INTEGER)")
    except sqlite3.OperationalError:
        return out
    fmap = {f["id"]: f for f in (feats_view or {}).get("nodes", [])}
    tmap = {t["id"]: t for t in tasks or []}
    for r in reqs:
        rid = r["id"]
        steps = common.fetch(cx, "SELECT * FROM cf_steps WHERE req_id=? ORDER BY step", (rid,))
        for s in steps:
            s["n"] = s.pop("step")
            s["skills"] = common.jload(s["skills"], [])
            s["key"], s["title"] = F.STEPS[s["n"]]
        qa = common.fetch(cx, "SELECT * FROM cf_qa WHERE req_id=? ORDER BY seq", (rid,))
        for q in qa:
            q["options"] = common.jload(q["options"], [])
        crit = common.fetch(cx, "SELECT * FROM cf_criteria WHERE req_id=? ORDER BY kind, CAST(substr(id, length(rtrim(id,'0123456789'))+1) AS INTEGER)", (rid,))
        revs = common.fetch(cx, "SELECT * FROM cf_reviews WHERE req_id=? ORDER BY round, id", (rid,))
        links = {}
        for k, ref, m in cx.execute("SELECT kind, ref, meta FROM cf_links WHERE req_id=? ORDER BY rowid", (rid,)):
            links.setdefault(k, []).append({"ref": ref, "meta": common.jload(m, {})})
        feats = []
        for l in links.get("feature", []):
            f = fmap.get(l["ref"])
            if f:
                feats.append({"id": f["id"], "title": f["title"], "summary": f.get("summary"), "status": f["status"], "up": f["deps"], "down": f["needed_by"], "parent": f.get("parent_id"),
                              "key": l["meta"].get("key"), "ac": l["meta"].get("ac", []), "tasks": f["task_ids"]})
        diagrams = []
        for l in links.get("diagram", []):
            d = cx.execute("SELECT id, title, skill, version FROM arch_diagrams WHERE id=?", (l["ref"],)).fetchone()
            if d:
                diagrams.append({**dict(d), "nodes": cx.execute("SELECT COUNT(*) FROM arch_nodes WHERE diagram_id=?", (l["ref"],)).fetchone()[0],
                                 "edges": cx.execute("SELECT COUNT(*) FROM arch_edges WHERE diagram_id=?", (l["ref"],)).fetchone()[0]})
        jobs = []
        for l in links.get("task", []):
            t = tmap.get(l["ref"])
            if t:
                jobs.append({"id": t["id"], "title": t["title"], "stage": t["stage"], "status": t["status"], "owner": t["owner"], "skill": t["skill"],
                             "start_date": t["start_date"], "end_date": t["end_date"], "deps": t["deps"], "key": l["meta"].get("key"),
                             "ac": l["meta"].get("ac", []), "workdays": l["meta"].get("workdays")})
        out["requirements"].append({
            **r, "steps": steps, "current": _current(steps), "done_n": sum(1 for s in steps if s["status"] == "done"),
            "docs": {str(s["n"]): _doc(s["path"]) for s in steps if s["path"]},
            "qa": qa, "criteria": crit, "reviews": revs, "features": feats, "diagrams": diagrams, "jobs": jobs,
            "spec": next(iter(links.get("spec", [])), None), "round": max([x["round"] for x in revs], default=0)})
    return out


# ---------- context: the material Claude needs for each step (Markdown) ----------
def _section(title, body):
    return f"## {title}\n\n{body.strip() or '(empty)'}\n"


def context_md(cx, rid, step):
    r = cx.execute("SELECT * FROM cf_requirements WHERE id=?", (rid,)).fetchone()
    if r is None:
        raise ValueError(f"requirement {rid} not found")
    step = int(step)
    if step not in F.STEPS:
        raise ValueError("step must be 1 to 8")
    srow = {s["step"]: dict(s) for s in cx.execute("SELECT * FROM cf_steps WHERE req_id=?", (rid,))}
    skills = common.jload(srow[step]["skills"], [])

    def doc(n):
        return F.doc_text(rid, n, cx)

    qa = cx.execute("SELECT * FROM cf_qa WHERE req_id=? ORDER BY seq", (rid,)).fetchall()
    crit = cx.execute("SELECT * FROM cf_criteria WHERE req_id=? AND status<>'dropped' ORDER BY kind, CAST(substr(id, length(rtrim(id,'0123456789'))+1) AS INTEGER)", (rid,)).fetchall()
    qa_txt = "\n".join(f"- Q{q['seq']} {q['question']}\n  Answer: {q['answer'] if q['status'] == 'answered' else '(' + ('skipped' if q['status'] == 'skipped' else 'not answered yet') + ')'}" for q in qa)
    ac_txt = "\n".join(f"- {c['id']} [{F.KIND_LABEL[c['kind']]} / {'confirmed' if c['status'] == 'confirmed' else 'to confirm'}] {c['text']}" for c in crit)
    out = [f"# {rid} {r['title']} — Step {step} {F.STEPS[step][1]}", "",
           f"Selected skills: {', '.join(skills) or '(none)'}", f"How: {F.HOW[step]}", ""]
    if step >= 2:
        out.append(_section("Requirement (Step 1)", doc(1)))
    if step in (3, 4):
        out.append(_section("Grill-me Q&A (Step 2)", qa_txt))
    if step == 4:
        out.append(_section("Acceptance criteria (Step 3, the feature list)", ac_txt))
        out.append(_section("Spec template (write the spec with these sections, in this order)", F.spec_template(common.config())))
        out.append("Requirement: every acceptance criterion gets its own section under the acceptance criteria heading; copy the grill result into the decision log and do not change what it decided; "
                   "put what is undecided under the last section (To clarify).\n")
    if step == 5:
        out.append(_section(f"Current spec (v{srow[4]['version']})", doc(4)))
        out.append(_section("Acceptance criteria", ac_txt))
        out.append(_section("Earlier Doc Review (Step 5)", doc(5)))
    if step == 6:
        out.append(_section(f"Final version of the spec (v{srow[4]['version']})", doc(4)))
        out.append(_section("Doc Review record", doc(5)))
        out.append(_section("Spec template (the Final Spec keeps these section names, in this order)", F.spec_template(common.config())))
    if step == 7:
        out.append(_section("Final Spec (Step 6)", doc(6)))
        out.append(_section("Acceptance criteria", ac_txt))
        feats = [(l[0], json.loads(l[1] or "{}")) for l in cx.execute("SELECT ref, meta FROM cf_links WHERE req_id=? AND kind='feature'", (rid,))]
        out.append(_section("Current Feature Map", "\n".join(f"- {fid} [{m.get('key')}] AC: {', '.join(m.get('ac', []))}" for fid, m in feats)))
    if step == 8:
        feats = cx.execute("SELECT f.id, f.title, f.summary, l.meta FROM cf_links l JOIN features f ON f.id=l.ref WHERE l.req_id=? AND l.kind='feature' ORDER BY l.rowid", (rid,)).fetchall()
        out.append(_section("Feature Map (Step 7)", "\n".join(f"- {f['id']} [{json.loads(f['meta']).get('key')}] {f['title']}: {f['summary'] or ''} (AC: {', '.join(json.loads(f['meta']).get('ac', []))})" for f in feats)))
        for l in cx.execute("SELECT ref FROM cf_links WHERE req_id=? AND kind='diagram'", (rid,)):
            nodes = cx.execute("SELECT id, name, descr, kind FROM arch_nodes WHERE diagram_id=? ORDER BY CAST(id AS INTEGER)", (l[0],)).fetchall()
            edges = cx.execute("SELECT src, dst, label FROM arch_edges WHERE diagram_id=?", (l[0],)).fetchall()
            out.append(_section(f"Architecture {l[0]}", "\n".join(f"- {n['id']} {n['name']} ({n['kind']}) {n['descr'] or ''}" for n in nodes) + "\n" +
                                "\n".join(f"- {e['src']} -> {e['dst']} {e['label'] or ''}" for e in edges)))
        out.append(_section("Acceptance criteria", ac_txt))
        out.append("Expansion rule: every card has title, stage, skill, workdays, after (prerequisites), features and ac; every AC lands on at least one card; "
                   "test and verify cards come after the build cards.\n")
    return "\n".join(out)


def status(cx, cfg, rid=None):
    data = build(cx, cfg)
    rows = data["requirements"]

    def n_links(rid, kind):
        return cx.execute("SELECT COUNT(*) FROM cf_links WHERE req_id=? AND kind=?", (rid, kind)).fetchone()[0]
    if rid:
        rows = [r for r in rows if r["id"] == rid]
    res = []
    for r in rows:
        cur = next(s for s in r["steps"] if s["n"] == r["current"])
        res.append({"id": r["id"], "title": r["title"], "status": r["status"], "progress": f"{r['done_n']}/8", "current_step": r["current"],
                    "current_title": cur["title"], "current_status": cur["status"],
                    "steps": [{"n": s["n"], "title": s["title"], "status": s["status"], "skills": s["skills"], "version": s["version"]} for s in r["steps"]],
                    "qa": f"{sum(1 for q in r['qa'] if q['status'] == 'answered')}/{len(r['qa'])}",
                    "criteria": f"{sum(1 for c in r['criteria'] if c['status'] == 'confirmed')}/{sum(1 for c in r['criteria'] if c['status'] != 'dropped')}",
                    "reviews_open": sum(1 for x in r["reviews"] if x["status"] in ("open", "adopted")),
                    "features": n_links(r["id"], "feature"), "diagrams": n_links(r["id"], "diagram"), "jobs": n_links(r["id"], "task")})
    return res
