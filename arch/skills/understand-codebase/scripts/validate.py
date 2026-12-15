#!/usr/bin/env python3
"""validate.py: step 5. Merge facts + the LLM's descriptions, check them, write code-graph.json.

Standard library only. Run after the LLM wrote work/semantic/*.json.

  validate.py [--dir .codegraph]

Reads  <dir>/work/facts.json
       <dir>/work/semantic/files-*.json   per-file descriptions (LLM)
       <dir>/work/semantic/global.json    project text, layers, tour (LLM; optional on updates)
       <dir>/code-graph.json              previous graph (used for unchanged files)
Writes <dir>/code-graph.json  only when there are no errors. Exit 1 on errors.
Graph edges come only from facts.json, so they can never point to a missing node.
"""
import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime, timezone

ROLES = {"entry", "core", "data", "util", "config", "test", "glue", "script"}
COMPLEXITY = {"simple", "moderate", "complex"}
LAYER_ID = re.compile(r"^[a-z][a-z0-9-]*$")


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return None
    except ValueError as e:
        raise SystemExit("ERROR: %s is not valid JSON: %s" % (path, e))


def s(v):
    return v.strip() if isinstance(v, str) else ""


def str_list(v, cap):
    return [x.strip() for x in v if isinstance(x, str) and x.strip()][:cap] if isinstance(v, list) else []


def check_file(path, rec, fact, layer_ids, known, errs, warns):
    """Return a clean semantic dict for one file (errors/warnings are appended)."""
    summary = s(rec.get("summary"))
    if len(summary) < 10:
        errs.append("%s: summary missing or too short (<10 chars)" % path)
    elif len(summary) > 400:
        warns.append("%s: summary is long (%d chars); keep it to 1-2 sentences" % (path, len(summary)))
    role = s(rec.get("role"))
    if role not in ROLES:
        errs.append("%s: role '%s' not in %s" % (path, role, sorted(ROLES)))
    layer = s(rec.get("layer"))
    if layer not in layer_ids:
        errs.append("%s: layer '%s' is not defined in global layers %s" % (path, layer, sorted(layer_ids)))
    cx = s(rec.get("complexity"))
    if cx not in COMPLEXITY:
        if cx:  # an empty value silently falls back to the script's hint
            warns.append("%s: complexity '%s' invalid; using hint '%s'" % (path, cx, fact["complexityHint"]))
        cx = fact["complexityHint"]
    h = rec.get("howToRead") if isinstance(rec.get("howToRead"), dict) else {}
    start = s(h.get("startAt"))
    if not start:
        errs.append("%s: howToRead.startAt is required (write 'no need to read' for trivial files)" % path)
    before = []
    for p in str_list(h.get("readBefore"), 6):
        if p == path:
            continue
        if p in known:
            before.append(p)
        else:
            warns.append("%s: readBefore '%s' is not a file in the graph; dropped" % (path, p))
    key = str_list(h.get("keyPoints"), 6)
    if not key and fact["lines"] > 30:
        errs.append("%s: howToRead.keyPoints needs 1-5 items (file has %d lines)" % (path, fact["lines"]))
    return {"role": role, "layer": layer, "complexity": cx, "summary": summary,
            "tags": str_list(rec.get("tags"), 6),
            "howToRead": {"startAt": start, "readBefore": before[:3], "keyPoints": key[:5],
                          "watchOut": str_list(h.get("watchOut"), 3)}}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default=".codegraph")
    a = ap.parse_args(argv)
    work = os.path.join(a.dir, "work")
    facts = load(os.path.join(work, "facts.json"))
    if not facts:
        print("ERROR: %s/facts.json not found. Run scan.py and imports.py first." % work, file=sys.stderr)
        return 1
    prev = load(os.path.join(a.dir, "code-graph.json")) or {}
    prev_nodes = {n["path"]: n for n in prev.get("nodes", []) if "path" in n}
    errs, warns = [], []

    # collect LLM output
    sem, seen_in = {}, {}
    for fp in sorted(glob.glob(os.path.join(work, "semantic", "files-*.json"))):
        data = load(fp) or {}
        for rec in data.get("files", []) if isinstance(data, dict) else []:
            p = s(rec.get("path")) if isinstance(rec, dict) else ""
            if not p:
                errs.append("%s: a record has no path" % os.path.basename(fp))
                continue
            if p in sem:
                warns.append("%s: described twice (%s and %s); last one wins" % (p, seen_in[p], os.path.basename(fp)))
            sem[p] = rec
            seen_in[p] = os.path.basename(fp)
    glob_sem = load(os.path.join(work, "semantic", "global.json")) or {}

    fmap = {f["path"]: f for f in facts["files"]}
    known = set(fmap)
    for p in sem:
        if p not in known:
            errs.append("%s: described but not a file in facts.json (typo or deleted?)" % p)

    # project, layers, tour: new text wins, else keep the previous graph's
    project = dict(prev.get("project", {}))
    gp = glob_sem.get("project") if isinstance(glob_sem.get("project"), dict) else {}
    for k in ("description", "howToStart", "architecture"):
        if s(gp.get(k)):
            project[k] = s(gp[k])
    for k in ("description", "howToStart"):
        if not s(project.get(k)):
            errs.append("global.json: project.%s is required" % k)

    layers_src = glob_sem.get("layers") if isinstance(glob_sem.get("layers"), list) else \
        [{k: l[k] for k in ("id", "name", "description", "order") if k in l} for l in prev.get("layers", [])]
    layers, layer_ids = [], set()
    for l in layers_src:
        lid = s(l.get("id")) if isinstance(l, dict) else ""
        if not LAYER_ID.match(lid):
            errs.append("layers: bad id '%s' (use lowercase letters, digits, '-')" % lid)
            continue
        if lid in layer_ids:
            errs.append("layers: duplicate id '%s'" % lid)
            continue
        if not s(l.get("name")) or not s(l.get("description")):
            errs.append("layers: '%s' needs name and description" % lid)
        order = l.get("order")
        if not isinstance(order, int) or isinstance(order, bool):
            errs.append("layers: '%s' needs an integer order (left-to-right column)" % lid)
            order = 99
        layer_ids.add(lid)
        layers.append({"id": lid, "name": s(l.get("name")), "description": s(l.get("description")), "order": order})
    if not layers:
        errs.append("global.json: layers are required")

    # per-file merge
    nodes, stale_prev = [], []
    for f in facts["files"]:
        p = f["path"]
        old = prev_nodes.get(p)
        if f["needsAnalysis"] or not old:
            if p not in sem:
                errs.append("%s: needs a description (status: %s) but none was written" % (p, f["status"]))
                continue
            clean = check_file(p, sem[p], f, layer_ids, known, errs, warns)
        elif p in sem:  # re-described on purpose
            clean = check_file(p, sem[p], f, layer_ids, known, errs, warns)
        else:
            clean = check_file(p, old, f, layer_ids, known, errs, warns)
            if old.get("layer") not in layer_ids:
                stale_prev.append(p)
        nodes.append({
            "id": "file:" + p, "type": "file", "path": p, "name": p.split("/")[-1],
            "package": f["package"], "module": f["module"], "lines": f["lines"], "hash": f["hash"],
            **clean,
            "symbols": {"classes": [{k: c[k] for k in ("name", "line", "bases", "methods", "doc")}
                                    for c in f["symbols"]["classes"]],
                        "functions": [{k: c[k] for k in ("name", "line", "async", "args", "doc")}
                                      for c in f["symbols"]["functions"]]},
            "entryHints": f["entryHints"], "ioHints": f["ioHints"], "externalModules": f["externalModules"],
            "fanIn": f["fanIn"], "fanOut": f["fanOut"], "level": f["level"], "inCycle": f["inCycle"],
            "parseError": f["parseError"]})
    if stale_prev:
        errs.append("layers changed: %d unchanged file(s) use a layer that no longer exists (e.g. %s). "
                    "Re-describe them or keep the old layer in global.json." % (len(stale_prev), stale_prev[0]))

    # layer membership computed from nodes (can never dangle)
    by_layer = {}
    for n in nodes:
        by_layer.setdefault(n["layer"], []).append(n["id"])
    final_layers = []
    for l in sorted(layers, key=lambda x: (x["order"], x["id"])):
        ids = sorted(by_layer.get(l["id"], []))
        if not ids:
            warns.append("layer '%s' has no files; dropped from the graph" % l["id"])
            continue
        final_layers.append({**l, "nodeIds": ids})

    # tour
    tour_src = glob_sem.get("tour") if isinstance(glob_sem.get("tour"), list) else None
    if tour_src is None:  # keep previous tour (it stores node ids)
        tour_src = [{"order": t.get("order"), "title": t.get("title"), "description": t.get("description"),
                     "nodes": [i[5:] for i in t.get("nodeIds", []) if i.startswith("file:")]}
                    for t in prev.get("tour", [])]
    tour = []
    for t in sorted([t for t in tour_src if isinstance(t, dict)],
                    key=lambda t: t.get("order") if isinstance(t.get("order"), int) else 999):
        ids = []
        for p in str_list(t.get("nodes"), 20):
            if p in known:
                ids.append("file:" + p)
            else:
                warns.append("tour '%s': '%s' is not a file in the graph; dropped" % (s(t.get("title")), p))
        if not ids or not s(t.get("title")) or not s(t.get("description")):
            warns.append("tour step '%s' skipped (needs title, description and at least one valid file)" % s(t.get("title")))
            continue
        tour.append({"order": len(tour) + 1, "title": s(t["title"]), "description": s(t["description"]), "nodeIds": ids})
    if not tour and len(nodes) >= 3:
        errs.append("global.json: tour needs at least one valid step (how to start reading)")

    if errs:
        print("FAILED: %d error(s), %d warning(s). Nothing was written." % (len(errs), len(warns)))
        for e in errs[:40]:
            print("  ERROR " + e)
        if len(errs) > 40:
            print("  ... and %d more" % (len(errs) - 40))
        for w in warns[:10]:
            print("  warn  " + w)
        return 1

    ids = {n["id"] for n in nodes}
    edges = [{"source": "file:" + e["source"], "target": "file:" + e["target"], "type": "imports",
              "names": e["names"], "lines": e["lines"], "lazy": e["lazy"], "typeOnly": e["typeOnly"],
              "resolution": e["resolution"]} for e in facts["edges"]]
    edges = [e for e in edges if e["source"] in ids and e["target"] in ids]
    graph = {
        "format": "code-graph/1",
        "project": {"name": os.path.basename(facts["root"].rstrip("/")) or "project",
                    "language": "python",
                    "analyzedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "gitCommit": facts.get("gitCommit", ""), "fileCount": len(nodes),
                    "importRoots": facts.get("importRoots", []), **project},
        "nodes": nodes, "edges": edges, "layers": final_layers, "tour": tour,
        "external": [{"name": e["name"], "kind": e["kind"],
                      "usedBy": ["file:" + u for u in e["usedBy"] if "file:" + u in ids]}
                     for e in facts["external"]],
        "cycles": [["file:" + p for p in c] for c in facts["cycles"]],
        "entryCandidates": [{"id": "file:" + e["path"], "why": e["why"]} for e in facts["entryCandidates"]],
    }
    out = os.path.join(a.dir, "code-graph.json")
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(graph, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, out)
    roles = {}
    for n in nodes:
        roles[n["role"]] = roles.get(n["role"], 0) + 1
    print("OK: wrote %s | %d files, %d import edges, %d layers, %d tour steps, %d cycle(s)"
          % (out, len(nodes), len(edges), len(final_layers), len(tour), len(graph["cycles"])))
    print("roles: " + ", ".join("%s=%d" % kv for kv in sorted(roles.items())))
    for w in warns[:15]:
        print("  warn  " + w)
    if len(warns) > 15:
        print("  ... and %d more warning(s)" % (len(warns) - 15))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
