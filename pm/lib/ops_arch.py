"""Ops for system architecture (drawn and assessed by the agent), feature assessments and the company infra reference."""
import csv
import json

import common
from ops import OpError, chg, need, op


def _diagram(cx, did):
    row = cx.execute("SELECT * FROM arch_diagrams WHERE id=?", (did,)).fetchone()
    if row is None:
        raise OpError(f"diagram {did} not found")
    return row


def _bump(cx, did):
    cx.execute("UPDATE arch_diagrams SET updated_at=datetime('now','localtime') WHERE id=?", (did,))


@op("arch.node.add")
def node_add(cx, o, ctx):
    need(o, "diagram", "id", "name", "kind")
    _diagram(cx, o["diagram"])
    cx.execute("INSERT INTO arch_nodes(diagram_id, id, name, descr, kind, col, y, infra_id) VALUES (?,?,?,?,?,?,?,?)",
               (o["diagram"], str(o["id"]), o["name"], o.get("descr"), o["kind"], o.get("col", 0), o.get("y", 0), o.get("infra_id")))
    _bump(cx, o["diagram"])
    return [chg(f"{o['diagram']}:{o['id']}", "arch.node.add", f"added node {o['id']} {o['name']}")]


@op("arch.node.set")
def node_set(cx, o, ctx):
    need(o, "diagram", "id")
    row = cx.execute("SELECT * FROM arch_nodes WHERE diagram_id=? AND id=?", (o["diagram"], str(o["id"]))).fetchone()
    if row is None:
        raise OpError(f"node {o['id']} not found")
    sets = {k: o[k] for k in ("name", "descr", "kind", "col", "y", "infra_id") if k in o}
    out = [chg(f"{o['diagram']}:{o['id']}", "arch.node.set", None, k, row[k], v) for k, v in sets.items() if row[k] != v]
    if out:
        cx.execute(f"UPDATE arch_nodes SET {', '.join(k + '=?' for k in sets)} WHERE diagram_id=? AND id=?",
                   (*sets.values(), o["diagram"], str(o["id"])))
        _bump(cx, o["diagram"])
    return out


@op("arch.node.remove")
def node_remove(cx, o, ctx):
    need(o, "diagram", "id")
    cur = cx.execute("DELETE FROM arch_nodes WHERE diagram_id=? AND id=?", (o["diagram"], str(o["id"])))
    if not cur.rowcount:
        raise OpError(f"node {o['id']} not found")
    _bump(cx, o["diagram"])
    return [chg(f"{o['diagram']}:{o['id']}", "arch.node.remove", f"removed node {o['id']} (and its arrows)")]


@op("arch.edge.add")
def edge_add(cx, o, ctx):
    need(o, "diagram", "src", "dst")
    cx.execute("INSERT INTO arch_edges(diagram_id, src, dst, label, style) VALUES (?,?,?,?,?)",
               (o["diagram"], str(o["src"]), str(o["dst"]), o.get("label"), o.get("style", "solid")))
    _bump(cx, o["diagram"])
    return [chg(o["diagram"], "arch.edge.add", f"added arrow {o['src']} -> {o['dst']}")]


@op("arch.edge.remove")
def edge_remove(cx, o, ctx):
    need(o, "diagram", "src", "dst")
    cur = cx.execute("DELETE FROM arch_edges WHERE diagram_id=? AND src=? AND dst=?",
                     (o["diagram"], str(o["src"]), str(o["dst"])))
    if not cur.rowcount:
        return []
    _bump(cx, o["diagram"])
    return [chg(o["diagram"], "arch.edge.remove", f"removed arrow {o['src']} -> {o['dst']}")]


@op("arch.diagram.set")
def diagram_set(cx, o, ctx):
    need(o, "diagram")
    row = _diagram(cx, o["diagram"])
    sets = {k: o[k] for k in ("title", "path", "skill", "hash", "status") if k in o}
    if "path" in o and "hash" not in o and o["path"]:
        p = common.abspath(o["path"])
        if p.exists():
            sets["hash"] = common.file_hash(p)
    if not sets:
        return []
    cx.execute(f"UPDATE arch_diagrams SET {', '.join(k + '=?' for k in sets)}, version=version+1, "
               "updated_at=datetime('now','localtime') WHERE id=?", (*sets.values(), o["diagram"]))
    return [chg(o["diagram"], "arch.diagram.set", f"diagram v{row['version']} -> v{row['version'] + 1} ({', '.join(sets)})")]


@op("arch.assess")
def arch_assess(cx, o, ctx):
    need(o, "feature", "diagram", "verdict", "rationale")
    _diagram(cx, o["diagram"])
    old = cx.execute("SELECT * FROM arch_assessments WHERE feature_id=? AND diagram_id=?", (o["feature"], o["diagram"])).fetchone()
    cx.execute("INSERT INTO arch_assessments(feature_id, diagram_id, verdict, rationale, node_ids, infra_ids, skill, stale) "
               "VALUES (?,?,?,?,?,?,?,0) ON CONFLICT(feature_id, diagram_id) DO UPDATE SET verdict=excluded.verdict, "
               "rationale=excluded.rationale, node_ids=excluded.node_ids, infra_ids=excluded.infra_ids, "
               "skill=excluded.skill, stale=0, assessed_at=datetime('now','localtime')",
               (o["feature"], o["diagram"], o["verdict"], o["rationale"], json.dumps(o.get("nodes") or []),
                json.dumps(o.get("infra") or []), o.get("skill", "plan-system-design")))
    return [chg(o["feature"], "arch.assess", f"assessed {o['feature']}: {o['verdict']}", "verdict",
                old["verdict"] if old else None, o["verdict"])]


@op("arch.reassess", "R")
def arch_reassess(cx, o, ctx):
    feats = o.get("features") or [r[0] for r in cx.execute("SELECT feature_id FROM arch_assessments WHERE stale=1")]
    ctx["agent_todo"].append({"op": "arch.reassess", "features": feats,
                              "how": "re-assess with pm-arch/references/assessment-protocol.md and write back with arch.assess"})
    return []


@op("arch.redraw", "R")
def arch_redraw(cx, o, ctx):
    need(o, "diagram")
    skill = o.get("skill") or selected_skill(cx, "drawing_skill")
    ctx["agent_todo"].append({"op": "arch.redraw", "diagram": o["diagram"], "skill": skill,
                              "how": "arch.py nodes-json -> draw with the selected drawing skill -> register the file with arch.diagram.set (path)"})
    return []


ASSET_KINDS = ("drawing_skill", "design_skill", "reference")
DEFAULT_ASSETS = {"design_skill": "plan-system-design"}


@op("asset.register")
def asset_register(cx, o, ctx):
    need(o, "file", "kind")
    if o["kind"] not in ASSET_KINDS:
        raise OpError(f"asset kind must be one of {', '.join(ASSET_KINDS)}")
    p = common.abspath(o["file"])
    if not p.exists():
        raise OpError(f"file {o['file']} not found")
    relp = common.rel(p)
    h = common.file_hash(p) if p.is_file() else None
    name = (o.get("name") or p.parent.name) if p.name in ("SKILL.md", "skill.md") else (o.get("name") or p.stem)
    row = cx.execute("SELECT * FROM arch_assets WHERE path=?", (relp,)).fetchone()
    if row is None:
        first = not cx.execute("SELECT 1 FROM arch_assets WHERE kind=? AND selected=1", (o["kind"],)).fetchone()
        sel = 1 if (o.get("selected") or (first and o["kind"] != "reference")) else 0
        cx.execute("INSERT INTO arch_assets(kind, name, path, hash, selected, note) VALUES (?,?,?,?,?,?)",
                   (o["kind"], name, relp, h, sel, o.get("note")))
        return [chg(relp, "asset.register", f"registered {o['kind']} {name}" + (" (selected)" if sel else ""))]
    if row["hash"] != h:
        cx.execute("UPDATE arch_assets SET hash=? WHERE id=?", (h, row["id"]))
        return [chg(relp, "asset.register", f"{name} content updated", "hash", row["hash"], h)]
    return []


@op("asset.select")
def asset_select(cx, o, ctx):
    """Choose the drawing skill or the system-design skill (one selected per kind). References are toggled instead."""
    need(o, "id")
    row = cx.execute("SELECT * FROM arch_assets WHERE id=?", (o["id"],)).fetchone()
    if row is None:
        raise OpError(f"asset #{o['id']} not found")
    want = 0 if o.get("selected") is False else 1
    if row["kind"] == "reference":
        if row["selected"] == want:
            return []
        cx.execute("UPDATE arch_assets SET selected=? WHERE id=?", (want, row["id"]))
        return [chg(f"asset:{row['id']}", "asset.select", f"reference {row['name']} {'on' if want else 'off'}", "selected", row["selected"], want)]
    if row["selected"] == 1 and want == 1:
        return []
    out = []
    if want:
        for other in cx.execute("SELECT * FROM arch_assets WHERE kind=? AND selected=1 AND id<>?", (row["kind"], row["id"])).fetchall():
            cx.execute("UPDATE arch_assets SET selected=0 WHERE id=?", (other["id"],))
            out.append(chg(f"asset:{other['id']}", "asset.select", f"{other['name']} deselected", "selected", 1, 0))
    cx.execute("UPDATE arch_assets SET selected=? WHERE id=?", (want, row["id"]))
    out.append(chg(f"asset:{row['id']}", "asset.select", f"{row['kind']} {row['name']} {'selected' if want else 'deselected'}", "selected", row["selected"], want))
    return out


@op("asset.set")
def asset_set(cx, o, ctx):
    need(o, "id")
    row = cx.execute("SELECT * FROM arch_assets WHERE id=?", (o["id"],)).fetchone()
    if row is None:
        raise OpError(f"asset #{o['id']} not found")
    sets = {k: o[k] for k in ("note",) if k in o}
    out = [chg(f"asset:{o['id']}", "asset.set", None, k, row[k], v) for k, v in sets.items() if row[k] != v]
    if out:
        cx.execute(f"UPDATE arch_assets SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), o["id"]))
    return out


def selected_skill(cx, kind):
    r = cx.execute("SELECT name FROM arch_assets WHERE kind=? AND selected=1 ORDER BY id LIMIT 1", (kind,)).fetchone()
    return r[0] if r else DEFAULT_ASSETS.get(kind)


@op("arch.design", "R")
def arch_design(cx, o, ctx):
    """Ask the agent to design (or revise) the system architecture with the selected system-design skill."""
    skill = o.get("skill") or selected_skill(cx, "design_skill")
    draw = o.get("draw_skill") or selected_skill(cx, "drawing_skill")
    ctx["agent_todo"].append({"op": "arch.design", "diagram": o.get("diagram"), "request": o.get("request"), "skill": skill, "draw_skill": draw,
                              "how": f"load /{skill}; design from the approved spec(s) and the infra reference; write nodes and arrows with "
                                     f"arch.node.add / arch.edge.add; then draw the file with {draw or 'the selected drawing skill'} and register it with arch.diagram.set"})
    return []


def read_catalog(path):
    p = common.abspath(path)
    if not p.exists():
        raise OpError(f"infra catalog {path} not found")
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".csv":
        rows = list(csv.DictReader(text.splitlines()))
    else:
        try:
            rows = json.loads(text)
        except ValueError as e:
            raise OpError(f"infra catalog is not valid JSON: {e}") from None
    for r in rows:
        if not r.get("id") or not r.get("version"):
            raise OpError(f"every infra catalog row needs id and version: {r}")
    return rows


@op("infra.sync")
def infra_sync(cx, o, ctx):
    need(o, "file")
    rows = read_catalog(o["file"])
    out, new_n, upd_n = [], 0, 0
    for r in rows:
        cur = cx.execute("SELECT * FROM infra_components WHERE id=?", (r["id"],)).fetchone()
        if cur is None:
            cx.execute("INSERT INTO infra_components(id, name, provider, version, updated_on, synced_at) "
                       "VALUES (?,?,?,?,?,datetime('now','localtime'))",
                       (r["id"], r.get("name") or r["id"], r.get("provider"), r["version"], r.get("updated_on")))
            out.append(chg(r["id"], "infra.sync", f"new component {r.get('name') or r['id']} {r['version']}"))
            new_n += 1
        elif cur["version"] != r["version"]:
            dup = cx.execute("SELECT 1 FROM infra_updates WHERE component_id=? AND new_version=? AND status='pending'",
                             (r["id"], r["version"])).fetchone()
            if not dup:
                cx.execute("INSERT INTO infra_updates(component_id, new_version, new_updated_on, change_note) VALUES (?,?,?,?)",
                           (r["id"], r["version"], r.get("updated_on"), r.get("change_note")))
                out.append(chg(r["id"], "infra.sync", f"{cur['name']} {cur['version']} -> {r['version']} (pending)"))
                upd_n += 1
        else:
            cx.execute("UPDATE infra_components SET synced_at=datetime('now','localtime') WHERE id=?", (r["id"],))
    cx.execute("INSERT INTO infra_syncs(source, summary) VALUES (?,?)", (o["file"], f"{new_n} new components, {upd_n} updates pending"))
    out.append(chg("infra", "infra.sync", f"synced {o['file']}: {new_n} new, {upd_n} pending"))
    return out


def _pending(cx, ids):
    sql = "SELECT u.*, c.name FROM infra_updates u JOIN infra_components c ON c.id=u.component_id WHERE u.status='pending'"
    rows = cx.execute(sql + " ORDER BY u.id").fetchall()
    return [r for r in rows if not ids or r["id"] in ids]


@op("infra.apply")
def infra_apply(cx, o, ctx):
    out = []
    for u in _pending(cx, o.get("ids")):
        cx.execute("UPDATE infra_components SET version=?, updated_on=COALESCE(?, updated_on), "
                   "synced_at=datetime('now','localtime') WHERE id=?", (u["new_version"], u["new_updated_on"], u["component_id"]))
        cx.execute("UPDATE infra_updates SET status='applied', applied_at=datetime('now','localtime') WHERE id=?", (u["id"],))
        out.append(chg(u["component_id"], "infra.apply", f"{u['name']} -> {u['new_version']}"))
        for a in cx.execute("SELECT id, infra_ids, feature_id FROM arch_assessments").fetchall():
            if u["component_id"] in json.loads(a["infra_ids"]) and not cx.execute(
                    "SELECT stale FROM arch_assessments WHERE id=?", (a["id"],)).fetchone()[0]:
                cx.execute("UPDATE arch_assessments SET stale=1 WHERE id=?", (a["id"],))
                out.append(chg(a["feature_id"], "infra.apply", f"assessment of {a['feature_id']} marked stale ({u['name']} changed)"))
    if out:
        ctx["agent_todo"].append({"op": "arch.reassess", "how": "some assessments are stale; re-assess the affected features"})
    return out


@op("infra.dismiss")
def infra_dismiss(cx, o, ctx):
    out = []
    for u in _pending(cx, o.get("ids")):
        cx.execute("UPDATE infra_updates SET status='dismissed' WHERE id=?", (u["id"],))
        out.append(chg(u["component_id"], "infra.dismiss", f"dismissed {u['name']} {u['new_version']}"))
    return out
