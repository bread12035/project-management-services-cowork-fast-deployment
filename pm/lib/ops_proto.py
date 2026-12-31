"""Software Factory: Prototype & Workflow (top of the Feature Map page).

  factory.proto.request  (R) ask Claude to make the prototype (front end) or the business-process flowchart (back end) of one feature or of the whole project
  factory.proto.save     (W) record the result under specs/prototypes/<scope>/<kind>/ (committed: it is part of the spec)

kind = frontend: ONE self-contained interactive HTML file with several pages (sections marked data-page, links marked data-go).
kind = backend : a business-process flowchart as JSON `workflow/1` (swim lanes, steps, decisions, edges); the page draws it.
The op only checks that the file is well formed and safe to show; whether it is a good prototype is for the user to judge.
"""
import hashlib
import json
import re

import common
import ops_factory
from ops import OpError, chg, need, op

SCOPE_RE = re.compile(r"F\d+(?:-\d+)*")


def _feature(cx, fid):
    row = cx.execute("SELECT * FROM features WHERE id=?", (fid,)).fetchone()
    if row is None:
        raise OpError(f"feature {fid} not found")
    return row


def _req_of(cx, fid):
    row = cx.execute("SELECT req_id FROM cf_links WHERE kind='feature' AND ref=? ORDER BY rowid LIMIT 1", (fid,)).fetchone()
    return row[0] if row else None


KINDS = ("frontend", "backend")
HTML_LIMIT = 600_000                              # bytes of one prototype
ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")
STEP_TYPES = ("start", "step", "decision", "store", "external", "end")
EXTERNAL_RE = re.compile(r"""(?:\b(?:src|href|action|poster|data)\s*=\s*["']?\s*(?:https?:|//|ftp:|file:)|url\(\s*["']?\s*(?:https?:|//)|@import|<iframe|<object|<embed|<link\b|<base\b|"""
                          r"""http-equiv\s*=\s*["']?refresh|\bfetch\s*\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|\bimport\s*\(|window\.(?:top|parent)|\bparent\.|\btop\.location)""", re.I)
PAGE_RE = re.compile(r"""\bdata-page\s*=\s*["']([^"']+)["']""")
GO_RE = re.compile(r"""\bdata-go\s*=\s*["']([^"']+)["']""")


def _scope(cx, scope):
    scope = str(scope).strip()
    if scope == "project":
        return scope
    if not SCOPE_RE.fullmatch(scope):
        raise OpError("scope must be a feature id such as F1-2, or project")
    _feature(cx, scope)
    return scope


def _kind(kind):
    kind = str(kind).strip().lower()
    if kind not in KINDS:
        raise OpError("kind must be frontend or backend")
    return kind


def folder(scope, kind):
    return f"specs/prototypes/{scope}/{kind}"


def _check_html(html):
    if not isinstance(html, str) or not html.strip():
        raise OpError("html is empty")
    if len(html.encode("utf-8")) > HTML_LIMIT:
        raise OpError(f"the prototype is over {HTML_LIMIT // 1000} KB; keep it to a few screens with plain CSS and a little script")
    if "<html" not in html.lower() and "<!doctype" not in html.lower():
        raise OpError("html must be a full document (<!DOCTYPE html> ... </html>)")
    bad = EXTERNAL_RE.search(html)
    if bad:
        raise OpError(f"the prototype must be self-contained and offline: remove `{bad.group(0).strip()[:40]}` (no external files, frames, network calls or access to the parent page)")
    pages = PAGE_RE.findall(html)
    if len(pages) != len(set(pages)):
        raise OpError("two pages share the same data-page id")
    if len(pages) < 2:
        raise OpError("a prototype needs at least 2 pages: mark every screen with data-page=\"id\" and every link or button that opens one with data-go=\"id\"")
    missing = sorted({g for g in GO_RE.findall(html) if g not in pages})
    if missing:
        raise OpError("data-go points to a page that does not exist: " + ", ".join(missing))
    if not GO_RE.search(html):
        raise OpError("no navigation: add data-go=\"page-id\" to the links or buttons that move between pages")
    if "<script" not in html.lower():
        raise OpError("a prototype must be interactive: add a small inline <script> that shows one data-page at a time and follows data-go")
    return pages


def _check_workflow(wf):
    if not isinstance(wf, dict):
        raise OpError("workflow must be an object {lanes, steps, edges}")
    lanes, steps, edges = wf.get("lanes"), wf.get("steps"), wf.get("edges")
    if not isinstance(lanes, list) or not 1 <= len(lanes) <= 8:
        raise OpError("workflow.lanes: 1 to 8 lanes (who or which system does the step), e.g. [{\"id\": \"user\", \"name\": \"Customer\"}]")
    if not isinstance(steps, list) or not 2 <= len(steps) <= 40:
        raise OpError("workflow.steps: 2 to 40 steps")
    if not isinstance(edges, list) or not edges:
        raise OpError("workflow.edges: at least one edge")
    lane_ids = set()
    for ln in lanes:
        if not isinstance(ln, dict) or not ID_RE.fullmatch(str(ln.get("id", ""))) or not str(ln.get("name", "")).strip():
            raise OpError("each lane needs an id (letters, digits, - _) and a name")
        if ln["id"] in lane_ids:
            raise OpError(f"lane {ln['id']} is listed twice")
        lane_ids.add(ln["id"])
    ids, types = set(), {}
    for s in steps:
        if not isinstance(s, dict) or not ID_RE.fullmatch(str(s.get("id", ""))):
            raise OpError("each step needs an id (letters, digits, - _; starts with a letter)")
        if s["id"] in ids:
            raise OpError(f"step {s['id']} is listed twice")
        if s.get("lane") not in lane_ids:
            raise OpError(f"step {s['id']}: lane {s.get('lane')!r} is not in workflow.lanes")
        if s.get("type", "step") not in STEP_TYPES:
            raise OpError(f"step {s['id']}: type must be one of {', '.join(STEP_TYPES)}")
        label = str(s.get("label", "")).strip()
        if not label or len(label) > 60:
            raise OpError(f"step {s['id']}: label is required and at most 60 characters")
        ids.add(s["id"])
        types[s["id"]] = s.get("type", "step")
    out, starts = {}, [i for i, t in types.items() if t == "start"]
    for e in edges:
        if not isinstance(e, dict) or e.get("from") not in ids or e.get("to") not in ids:
            raise OpError(f"every edge needs from and to naming existing steps: {e!r}"[:200])
        if len(str(e.get("label", ""))) > 40:
            raise OpError("an edge label is at most 40 characters")
        out.setdefault(e["from"], []).append(e)
    if not starts or "end" not in types.values():
        raise OpError("the flow needs at least one step of type start and one of type end")
    for i, t in types.items():
        if t == "decision":
            es = out.get(i, [])
            if len(es) < 2 or any(not str(e.get("label", "")).strip() for e in es):
                raise OpError(f"decision {i} needs at least 2 outgoing edges and every one of them needs a label (the condition)")
        if t == "end" and out.get(i):
            raise OpError(f"end step {i} must not have outgoing edges")
        if t != "end" and not out.get(i):
            raise OpError(f"step {i} has no way out: connect it, or make it an end step")
    seen, todo = set(starts), list(starts)
    while todo:
        for e in out.get(todo.pop(), []):
            if e["to"] not in seen:
                seen.add(e["to"])
                todo.append(e["to"])
    if seen != ids:
        raise OpError("these steps cannot be reached from a start step: " + ", ".join(sorted(ids - seen)))
    return {"lanes": [{"id": l["id"], "name": str(l["name"]).strip()} for l in lanes],
            "steps": [{"id": s["id"], "lane": s["lane"], "type": s.get("type", "step"), "label": str(s["label"]).strip(), **({"note": str(s["note"]).strip()} if s.get("note") else {})} for s in steps],
            "edges": [{"from": e["from"], "to": e["to"], **({"label": str(e["label"]).strip()} if str(e.get("label", "")).strip() else {})} for e in edges]}


@op("factory.proto.request", "R")
def proto_request(cx, o, ctx):
    need(o, "scope")
    scope = _scope(cx, o["scope"])
    kind = _kind(o["kind"]) if o.get("kind") else None
    feat = None if scope == "project" else _feature(cx, scope)
    rid = None if scope == "project" else _req_of(cx, scope)
    paths = {n: p for n, p in cx.execute("SELECT step, path FROM cf_steps WHERE req_id=?", (rid,)) if p} if rid else {}
    todo = {"op": "factory.proto", "scope": scope, "kind": kind, "feature": None if feat is None else {"id": feat["id"], "title": feat["title"]},
            "inputs": {"final_spec": paths.get(6), "acceptance": paths.get(3)},
            "path": f"specs/prototypes/{scope}/<kind>/",
            "how": "Read the Final Spec and the acceptance criteria for this feature (the whole product for scope project). Decide the kind: a feature the user touches on a screen is "
                   "frontend; a service, API, job or data rule is backend; when it is both, save both. If you cannot tell, ask the user. "
                   "FRONTEND: write ONE self-contained, offline HTML file (inline CSS and a small inline script, no external files, no network calls, no frames, fake data only) with "
                   "several pages: mark every screen <section data-page=\"id\">, every link or button that opens another page data-go=\"id\", show one page at a time, and make the "
                   "main path of each acceptance criterion clickable (forms that validate, lists that filter, empty and error states). Save: factory.proto.save (scope, kind=frontend, title, summary, html). "
                   "BACKEND: write the business-process flowchart as workflow/1 JSON: lanes (who or which system), steps (start, step, decision, store, external, end; labels of at most 60 "
                   "characters) and edges (every decision edge carries its condition as the label); draw the happy path first, then the failure and retry paths the criteria mention; at most 40 steps. "
                   "Save: factory.proto.save (scope, kind=backend, title, summary, workflow). Saving the same scope and kind again makes a new version. This is a design aid: do not run tests or change the repo."}
    if kind:
        todo["path"] = folder(scope, kind) + "/"
    ctx["agent_todo"].append(todo)
    return []


@op("factory.proto.save")
def proto_save(cx, o, ctx):
    need(o, "scope", "kind", "title")
    scope, kind = _scope(cx, o["scope"]), _kind(o["kind"])
    title = str(o["title"]).strip()
    if not title or len(title) > 120:
        raise OpError("title is required and at most 120 characters")
    summary = str(o.get("summary") or "").strip()
    if len(summary) > 600:
        raise OpError("summary is at most 600 characters")
    if kind == "frontend":
        need(o, "html")
        body = o["html"]
        pages = _check_html(body)
        fname, extra = "prototype.html", {"pages": pages}
    else:
        need(o, "workflow")
        wf = o["workflow"]
        if isinstance(wf, str):
            try:
                wf = json.loads(wf)
            except ValueError:
                raise OpError("workflow is not valid JSON")
        wf = _check_workflow(wf)
        body = json.dumps({"format": "workflow/1", **wf}, ensure_ascii=False, indent=1) + "\n"
        fname, extra = "workflow.json", {"steps": len(wf["steps"]), "lanes": len(wf["lanes"])}
    h = hashlib.sha256(body.encode("utf-8")).hexdigest()
    rel = folder(scope, kind)
    old = None
    mp = common.abspath(f"{rel}/meta.json")
    if mp.is_file():
        try:
            old = json.loads(mp.read_text(encoding="utf-8"))
        except ValueError:
            old = None
    if old and old.get("sha256") == h and old.get("title") == title and (old.get("summary") or "") == summary:
        return []
    version = (old or {}).get("version", 0) + 1
    meta = {"scope": scope, "kind": kind, "title": title, "summary": summary, "file": fname, "sha256": h, "version": version,
            "saved_at": common.today(), **extra}
    ops_factory._queue(ctx, f"{rel}/{fname}", body)
    ops_factory._queue(ctx, f"{rel}/meta.json", json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
    ctx["outputs"].append({"op": "factory.proto.save", "scope": scope, "kind": kind, "version": version})
    return [chg(f"PW:{scope}:{kind}", "factory.proto.save", f"{kind} {'prototype' if kind == 'frontend' else 'workflow'} for {scope}: {title} (v{version})", "version", (old or {}).get("version"), version)]
