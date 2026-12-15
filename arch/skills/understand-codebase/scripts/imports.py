#!/usr/bin/env python3
"""imports.py: step 2. Read every .py with the standard `ast` module and write facts.

Standard library only. Run after scan.py.

  imports.py [--dir .codegraph] [--import-roots ".,src"] [--no-suffix]

Reads  <dir>/work/scan.json
Writes <dir>/work/facts.json      all files: symbols, imports, edges, levels, cycles
       <dir>/work/overview.json   small summary for the global step
       <dir>/work/batches/batch-N.json   slim facts for each batch the LLM must describe

Import resolution order: relative -> absolute from import roots -> sibling
directory (script style) -> unique suffix match (a guess, marked "suffix").
Edges that are type-only (TYPE_CHECKING) or lazy (inside a function) are kept but
marked, and are NOT used for cycles or levels (only import-time edges are).
"""
import argparse
import ast
import json
import os
import sys
from collections import defaultdict

STDLIB = set(getattr(sys, "stdlib_module_names", ()))
DB_MODS = {"sqlite3", "psycopg2", "psycopg", "pymysql", "mysql", "sqlalchemy", "pymongo",
           "redis", "duckdb", "peewee", "cx_Oracle", "oracledb", "pyodbc"}
NET_MODS = {"requests", "httpx", "urllib", "urllib3", "aiohttp", "socket", "http", "smtplib",
            "websockets", "grpc", "ftplib"}
CLI_MODS = {"argparse", "click", "typer", "fire", "optparse"}
FRAMEWORKS = {"flask", "fastapi", "django", "starlette", "tornado", "sanic", "bottle",
              "streamlit", "gradio"}
ROUTE_ATTRS = {"route", "get", "post", "put", "delete", "patch", "websocket"}
BRANCH_NODES = tuple(getattr(ast, n) for n in (
    "If", "For", "AsyncFor", "While", "Try", "TryStar", "ExceptHandler", "IfExp", "BoolOp",
    "comprehension", "match_case") if hasattr(ast, n))
CONF = {"relative": 3, "absolute": 3, "sibling": 2, "suffix": 1}


def dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def first_line(doc, n=120):
    for line in (doc or "").strip().splitlines():
        line = line.strip()
        if line:
            return line[:n]
    return ""


def is_type_checking(test):
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or \
           (isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING")


def is_main_guard(test):
    if not isinstance(test, ast.Compare) or len(test.comparators) != 1:
        return False
    sides = [test.left, test.comparators[0]]
    names = [s.id for s in sides if isinstance(s, ast.Name)]
    consts = [s.value for s in sides if isinstance(s, ast.Constant)]
    return "__name__" in names and "__main__" in consts


class Collector(ast.NodeVisitor):
    """Collects import statements with 'lazy' and 'typeOnly' flags."""

    def __init__(self):
        self.items = []
        self.func_depth = 0
        self.type_only = 0

    def _add(self, level, module, names, node):
        self.items.append({"level": level, "module": module, "names": names,
                           "line": node.lineno, "lazy": self.func_depth > 0,
                           "typeOnly": self.type_only > 0})

    def visit_Import(self, node):
        for a in node.names:
            self._add(0, a.name, [], node)

    def visit_ImportFrom(self, node):
        self._add(node.level or 0, node.module or "", [a.name for a in node.names], node)

    def _func(self, node):
        self.func_depth += 1
        self.generic_visit(node)
        self.func_depth -= 1

    visit_FunctionDef = visit_AsyncFunctionDef = _func

    def visit_If(self, node):
        if is_type_checking(node.test):
            self.type_only += 1
            for n in node.body:
                self.visit(n)
            self.type_only -= 1
            for n in node.orelse:
                self.visit(n)
        else:
            self.generic_visit(node)


def decorator_names(node):
    out = []
    for d in node.decorator_list:
        d = d.func if isinstance(d, ast.Call) else d
        n = dotted(d)
        if n:
            out.append(n)
    return out[:4]


def extract_symbols(tree):
    classes, funcs, all_names = [], [], None
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [m.name for m in node.body
                       if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            classes.append({"name": node.name, "line": node.lineno,
                            "bases": [dotted(b) or "?" for b in node.bases][:4],
                            "methods": methods[:15], "doc": first_line(ast.get_docstring(node))})
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.append({"name": node.name, "line": node.lineno,
                          "async": isinstance(node, ast.AsyncFunctionDef),
                          "args": [a.arg for a in node.args.args][:6],
                          "decorators": decorator_names(node),
                          "doc": first_line(ast.get_docstring(node))})
        elif isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets) \
                    and isinstance(node.value, (ast.List, ast.Tuple)):
                all_names = [e.value for e in node.value.elts
                             if isinstance(e, ast.Constant) and isinstance(e.value, str)][:30]
    return classes, funcs, all_names


def analyse_file(path, data):
    rec = {"path": path, "docstring": "", "hasMain": False, "usesArgv": False,
           "usesOpen": False, "branches": 0, "classes": [], "functions": [], "all": None,
           "rawImports": [], "parseError": None}
    try:
        tree = ast.parse(data, filename=path)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
        rec["parseError"] = "%s: %s" % (type(e).__name__, str(e)[:100])
        return rec
    doc = ast.get_docstring(tree) or ""
    rec["docstring"] = " ".join(doc.split())[:300]
    rec["hasMain"] = any(isinstance(n, ast.If) and is_main_guard(n.test) for n in tree.body)
    for n in ast.walk(tree):
        if isinstance(n, BRANCH_NODES):
            rec["branches"] += 1
        elif isinstance(n, ast.Attribute) and n.attr == "argv" \
                and isinstance(n.value, ast.Name) and n.value.id == "sys":
            rec["usesArgv"] = True
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
            rec["usesOpen"] = True
    rec["classes"], rec["functions"], rec["all"] = extract_symbols(tree)
    col = Collector()
    col.visit(tree)
    rec["rawImports"] = col.items
    return rec


def module_parts(path):
    parts = path[:-3].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return parts


class Resolver:
    def __init__(self, paths, roots, use_suffix):
        self.files = set(paths)
        self.roots = roots
        self.use_suffix = use_suffix
        self.suffix = defaultdict(set)
        self.local_tops = set()
        for p in paths:
            parts = module_parts(p)
            for r in roots:
                if r and parts[:len(r)] == r:
                    self.local_tops.add(parts[len(r)] if len(parts) > len(r) else "")
            if parts:
                self.local_tops.add(parts[0])
            for i in range(len(parts)):
                self.suffix[tuple(parts[i:])].add(p)
        self.local_tops.discard("")

    def find(self, base, parts):
        cand = "/".join(list(base) + list(parts))
        if not cand:
            return None
        for p in (cand + "/__init__.py", cand + ".py"):
            if p in self.files:
                return p
        return None

    def absolute(self, parts, importer):
        sibling = importer.split("/")[:-1]
        bases = [("absolute", r) for r in self.roots] + [("sibling", sibling)]
        for k in range(len(parts), 0, -1):
            sub = parts[:k]
            for label, base in bases:
                p = self.find(base, sub)
                if p:
                    return p, k, label
            if self.use_suffix:
                c = self.suffix.get(tuple(sub))
                if c and len(c) == 1 and (len(sub) >= 2 or sub[0] not in STDLIB):
                    return next(iter(c)), k, "suffix"
        return None

    def relative(self, level, parts, importer):
        d = importer.split("/")[:-1]
        if level - 1 > len(d):
            return None
        base = d[:len(d) - (level - 1)]
        for k in range(len(parts), 0, -1):
            p = self.find(base, parts[:k])
            if p:
                return p, k, "relative"
        if not parts:
            p = self.find(base, [])
            init = "/".join(base + ["__init__.py"]) if base else "__init__.py"
            return (init, 0, "relative") if init in self.files else None
        return None


def classify_external(top, local_tops):
    if top in STDLIB:
        return "stdlib"
    if top in local_tops:
        return "unresolved-local"
    return "third_party"


def resolve_imports(rec, rs, edges, externals):
    path = rec["path"]
    resolved = []
    for it in rec["rawImports"]:
        mparts = [p for p in it["module"].split(".") if p]
        targets = []  # (path, names, resolution)
        ext = None
        if it["level"] > 0:
            if it["names"]:
                for n in it["names"]:
                    sub = rs.relative(it["level"], mparts + [n], path) if n != "*" else None
                    if sub and sub[1] == len(mparts) + 1:
                        targets.append((sub[0], [], "relative"))
                        continue
                    mod = rs.relative(it["level"], mparts, path)
                    if mod and mod[1] == len(mparts):
                        targets.append((mod[0], [n], "relative"))
            else:
                mod = rs.relative(it["level"], mparts, path)
                if mod:
                    targets.append((mod[0], [], "relative"))
            if not targets:
                ext = ("." * it["level"] + it["module"], "unresolved-relative")
        else:
            if it["names"]:
                mod = rs.absolute(mparts, path) if mparts else None
                if mod and mod[1] != len(mparts):  # "from a.missing import x": no partial match
                    mod = None
                for n in it["names"]:
                    sub = rs.absolute(mparts + [n], path) if n != "*" else None
                    if sub and sub[1] == len(mparts) + 1:
                        targets.append((sub[0], [], sub[2]))
                    elif mod:
                        targets.append((mod[0], [n], mod[2]))
            else:
                mod = rs.absolute(mparts, path)
                if mod:
                    targets.append((mod[0], [], mod[2]))
            if not targets and mparts:
                ext = (mparts[0], classify_external(mparts[0], rs.local_tops))
        if ext:
            resolved.append({"target": None, "module": it["module"], "names": it["names"],
                             "kind": ext[1], "line": it["line"], "lazy": it["lazy"],
                             "typeOnly": it["typeOnly"], "resolution": None})
            externals[(ext[0], ext[1])].add(path)
        for tpath, names, label in targets:
            resolved.append({"target": tpath, "module": it["module"], "names": names,
                             "kind": "internal", "line": it["line"], "lazy": it["lazy"],
                             "typeOnly": it["typeOnly"], "resolution": label})
            if tpath == path:
                continue
            e = edges.setdefault((path, tpath), {"names": set(), "lines": [], "lazy": True,
                                                "typeOnly": True, "resolution": label})
            e["names"].update(names)
            if len(e["lines"]) < 8:
                e["lines"].append(it["line"])
            e["lazy"] = e["lazy"] and it["lazy"]
            e["typeOnly"] = e["typeOnly"] and it["typeOnly"]
            if CONF[label] < CONF[e["resolution"]]:
                e["resolution"] = label
    return resolved


def tarjan(nodes, adj):
    index, low, onstack, stack, sccs, idx = {}, {}, set(), [], [], 0
    for v0 in nodes:
        if v0 in index:
            continue
        index[v0] = low[v0] = idx
        idx += 1
        stack.append(v0)
        onstack.add(v0)
        work = [(v0, iter(adj[v0]))]
        while work:
            v, it = work[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = idx
                    idx += 1
                    stack.append(w)
                    onstack.add(w)
                    work.append((w, iter(adj[w])))
                    advanced = True
                    break
                if w in onstack:
                    low[v] = min(low[v], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                u = work[-1][0]
                low[u] = min(low[u], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    onstack.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                sccs.append(sorted(comp))
    return sccs


def is_test_path(path):
    parts = path.split("/")
    base = parts[-1]
    return any(p in ("tests", "test") for p in parts[:-1]) or base.startswith("test_") \
        or base.endswith("_test.py") or base == "conftest.py"


def complexity_hint(lines, branches):
    if lines > 400 or branches > 60:
        return "complex"
    if lines < 80 and branches < 10:
        return "simple"
    return "moderate"


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default=".codegraph")
    ap.add_argument("--import-roots", default="",
                    help='comma-separated import roots, e.g. ".,src" (default: "." and "src" if present)')
    ap.add_argument("--no-suffix", action="store_true", help="turn off the suffix-match guess")
    a = ap.parse_args(argv)

    work = os.path.join(a.dir, "work")
    try:
        with open(os.path.join(work, "scan.json"), encoding="utf-8") as f:
            scan = json.load(f)
    except OSError:
        print("ERROR: %s/scan.json not found. Run scan.py first." % work, file=sys.stderr)
        return 1
    root = scan["root"]
    finfo = {f["path"]: f for f in scan["files"]}
    paths = sorted(finfo)

    if a.import_roots:
        roots = [[] if r.strip() in ("", ".") else r.strip().strip("/").split("/")
                 for r in a.import_roots.split(",")]
    else:
        roots = [[]]
        if any(p.startswith("src/") for p in paths):
            roots.append(["src"])

    recs = {}
    for p in paths:
        with open(os.path.join(root, p), "rb") as f:
            recs[p] = analyse_file(p, f.read())

    rs = Resolver(paths, roots, not a.no_suffix)
    edges, externals = {}, defaultdict(set)
    for p in paths:
        recs[p]["imports"] = resolve_imports(recs[p], rs, edges, externals)

    # graph measures on import-time edges only
    hard = defaultdict(list)
    for (s, t), e in edges.items():
        if not e["typeOnly"] and not e["lazy"]:
            hard[s].append(t)
    adj = {p: sorted(set(hard[p])) for p in paths}
    sccs = tarjan(paths, adj)
    comp_of, level_of_comp = {}, {}
    for i, comp in enumerate(sccs):
        for v in comp:
            comp_of[v] = i
    for i, comp in enumerate(sccs):  # Tarjan emits dependencies first
        deps = {comp_of[w] for v in comp for w in adj[v] if comp_of[w] != i}
        level_of_comp[i] = 1 + max(level_of_comp[d] for d in deps) if deps else 0
    cycles = [c for c in sccs if len(c) > 1]
    in_cycle = {v for c in cycles for v in c}

    fan_in, fan_out = defaultdict(int), defaultdict(int)
    imported_by = defaultdict(list)
    for (s, t) in edges:
        fan_out[s] += 1
        fan_in[t] += 1
        imported_by[t].append(s)

    files_out = []
    for p in paths:
        r = recs[p]
        ext_tops = sorted({i["module"].split(".")[0] for i in r["imports"]
                           if i["kind"] in ("stdlib", "third_party") and i["module"]})
        raw_tops = {i["module"].split(".")[0] for i in r["rawImports"] if i["module"]}
        hints = []
        if r["hasMain"]:
            hints.append("main-guard")
        for m in sorted(raw_tops & CLI_MODS):
            hints.append("cli:" + m)
        for m in sorted(raw_tops & FRAMEWORKS):
            hints.append("framework:" + m)
        if r["usesArgv"]:
            hints.append("uses-sys-argv")
        if any(d.split(".")[-1] in ROUTE_ATTRS and "." in d
               for fn in r["functions"] for d in fn["decorators"]):
            hints.append("http-route")
        if is_test_path(p):
            hints.append("test")
        if p.endswith("__init__.py"):
            hints.append("package-init")
        io = []
        if raw_tops & DB_MODS:
            io.append("db")
        if raw_tops & NET_MODS:
            io.append("network")
        if "subprocess" in raw_tops:
            io.append("subprocess")
        if r["usesOpen"]:
            io.append("file-io")
        lines = finfo[p]["lines"]
        files_out.append({
            "path": p, "module": ".".join(module_parts(p)),
            "package": "/".join(p.split("/")[:-1]) or ".",
            "lines": lines, "hash": finfo[p]["hash"], "status": finfo[p]["status"],
            "needsAnalysis": finfo[p]["needsAnalysis"],
            "docstring": r["docstring"], "entryHints": hints, "ioHints": io,
            "branches": r["branches"], "complexityHint": complexity_hint(lines, r["branches"]),
            "symbols": {"classes": r["classes"], "functions": r["functions"], "all": r["all"]},
            "imports": r["imports"], "externalModules": ext_tops,
            "importedBy": sorted(imported_by[p]),
            "fanIn": fan_in[p], "fanOut": fan_out[p],
            "level": level_of_comp[comp_of[p]], "inCycle": p in in_cycle,
            "parseError": r["parseError"],
        })
    by_path = {f["path"]: f for f in files_out}

    edges_out = [{"source": s, "target": t, "type": "imports", "names": sorted(e["names"]),
                  "lines": e["lines"], "lazy": e["lazy"], "typeOnly": e["typeOnly"],
                  "resolution": e["resolution"]}
                 for (s, t), e in sorted(edges.items())]
    ext_out = [{"name": n, "kind": k, "usedBy": sorted(u)}
               for (n, k), u in sorted(externals.items())]

    cands = []
    for f in files_out:
        if "test" in f["entryHints"]:
            continue
        why = [h for h in f["entryHints"] if h not in ("package-init", "uses-sys-argv")]
        score = 3 * ("main-guard" in why) + 2 * any(h.startswith(("cli:", "framework:")) or
                                                   h == "http-route" for h in why)
        if f["fanIn"] == 0 and f["fanOut"] > 0 and "package-init" not in f["entryHints"]:
            score += 1
            why.append("not-imported-by-others")
        if score:
            cands.append((-score, -f["fanOut"], f["path"], why))
    cands.sort()
    entry = [{"path": p, "why": w} for _, _, p, w in cands[:15]]

    facts = {"format": "codegraph-facts/1", "root": root, "gitCommit": scan.get("gitCommit", ""),
             "generatedAt": scan["generatedAt"], "importRoots": ["/".join(r) or "." for r in roots],
             "files": files_out, "edges": edges_out, "external": ext_out,
             "cycles": cycles, "entryCandidates": entry, "deleted": scan.get("deleted", [])}
    with open(os.path.join(work, "facts.json"), "w", encoding="utf-8") as f:
        json.dump(facts, f, ensure_ascii=False, indent=1)

    pk = defaultdict(lambda: [0, 0])
    for f in files_out:
        pk[f["package"]][0] += 1
        pk[f["package"]][1] += f["lines"]
    res_count = defaultdict(int)
    for e in edges_out:
        res_count[e["resolution"]] += 1
    overview = {
        "format": "codegraph-overview/1",
        "stats": {"files": len(files_out), "lines": sum(f["lines"] for f in files_out),
                  "internalEdges": len(edges_out), "cycles": len(cycles),
                  "maxLevel": max([f["level"] for f in files_out] or [0]),
                  "parseErrors": [f["path"] for f in files_out if f["parseError"]],
                  "guessedEdges": res_count.get("suffix", 0) + res_count.get("sibling", 0)},
        "packages": [{"package": k, "files": v[0], "lines": v[1]} for k, v in sorted(pk.items())],
        "entryCandidates": entry, "cycles": cycles,
        "externalTop": sorted(({"name": e["name"], "kind": e["kind"], "usedByCount": len(e["usedBy"])}
                               for e in ext_out if e["kind"] != "stdlib"),
                              key=lambda x: -x["usedByCount"])[:20],
        "levels": {str(l): [f["path"] for f in files_out if f["level"] == l][:40]
                   for l in sorted({f["level"] for f in files_out})[:6]},
        "unresolvedLocal": [e for e in ext_out if e["kind"] in ("unresolved-local", "unresolved-relative")],
    }
    with open(os.path.join(work, "overview.json"), "w", encoding="utf-8") as f:
        json.dump(overview, f, ensure_ascii=False, indent=1)

    os.makedirs(os.path.join(work, "batches"), exist_ok=True)
    for n, batch in enumerate(scan["batches"], 1):
        slim = []
        for p in batch:
            f = by_path[p]
            slim.append({
                "path": p, "lines": f["lines"], "status": f["status"], "docstring": f["docstring"],
                "entryHints": f["entryHints"], "ioHints": f["ioHints"],
                "complexityHint": f["complexityHint"], "parseError": f["parseError"],
                "classes": [{"name": c["name"], "line": c["line"], "bases": c["bases"],
                             "methods": c["methods"], "doc": c["doc"]} for c in f["symbols"]["classes"]],
                "functions": [{"name": c["name"], "line": c["line"], "doc": c["doc"]}
                              for c in f["symbols"]["functions"]],
                "importsInternal": sorted({(i["target"]) for i in f["imports"] if i["kind"] == "internal"}),
                "importsExternal": f["externalModules"],
                "importedBy": f["importedBy"][:10],
                "fanIn": f["fanIn"], "fanOut": f["fanOut"], "level": f["level"], "inCycle": f["inCycle"]})
        with open(os.path.join(work, "batches", "batch-%d.json" % n), "w", encoding="utf-8") as fh:
            json.dump({"batch": n, "writeTo": os.path.join(work, "semantic", "files-%d.json" % n),
                       "files": slim}, fh, ensure_ascii=False, indent=1)

    s = overview["stats"]
    print("imports ok: %d files, %d internal edges, %d cycle(s), max level %d, %d batch file(s)"
          % (s["files"], s["internalEdges"], s["cycles"], s["maxLevel"], len(scan["batches"])))
    if s["parseErrors"]:
        print("parse errors: " + ", ".join(s["parseErrors"][:5]))
    if s["guessedEdges"]:
        print("note: %d edge(s) resolved by sibling/suffix guess (marked in facts.json)" % s["guessedEdges"])
    print("wrote %s/facts.json, overview.json, batches/" % work)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
