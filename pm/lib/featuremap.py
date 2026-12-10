"""Feature Map core: hierarchy (parent_id), dependencies (feature_deps), roll-ups and build order.
Pure functions, standard library only."""
import common


def children_map(features):
    kids = {}
    for f in features:
        kids.setdefault(f.get("parent_id"), []).append(f["id"])
    for k in kids.values():
        k.sort(key=common.natural)
    return kids


def subtree(features, fid):
    """fid plus all descendants."""
    kids = children_map(features)
    out, stack = [], [fid]
    while stack:
        u = stack.pop()
        out.append(u)
        stack += kids.get(u, [])
    return out


def depth(features):
    by = {f["id"]: f for f in features}
    d = {}
    for fid in by:
        n, cur, seen = 0, by[fid].get("parent_id"), {fid}
        while cur and cur in by and cur not in seen:
            seen.add(cur)
            n += 1
            cur = by[cur].get("parent_id")
        d[fid] = n
    return d


def parent_cycle(features, fid, new_parent):
    """Would giving fid the parent new_parent create a hierarchy loop?"""
    if not new_parent:
        return False
    by = {f["id"]: f for f in features}
    cur, seen = new_parent, set()
    while cur and cur not in seen:
        if cur == fid:
            return True
        seen.add(cur)
        cur = (by.get(cur) or {}).get("parent_id")
    return False


def find_cycle(deps):
    """deps: iterable of (feature, depends_on). Returns a list of ids forming a cycle, or None."""
    graph = {}
    for f, d in deps:
        graph.setdefault(f, []).append(d)
        graph.setdefault(d, [])
    color, stack = {}, []

    def visit(u):
        color[u] = 1
        stack.append(u)
        for v in sorted(graph[u]):
            if color.get(v) == 1:
                return stack[stack.index(v):] + [v]
            if color.get(v) is None:
                r = visit(v)
                if r:
                    return r
        stack.pop()
        color[u] = 2
        return None

    for u in sorted(graph):
        if color.get(u) is None:
            r = visit(u)
            if r:
                return r
    return None


def build_order(ids, deps):
    """Layers for the 'Build order' view: layer 0 has no unfinished prerequisites inside the set."""
    ids = set(ids)
    pre = {i: set() for i in ids}
    for f, d in deps:
        if f in ids and d in ids:
            pre[f].add(d)
    layer, remaining, out = {}, set(ids), []
    n = 0
    while remaining:
        cur = sorted([i for i in remaining if not (pre[i] & remaining)], key=common.natural)
        if not cur:                                    # cycle guard (should not happen: ops reject cycles)
            cur = sorted(remaining, key=common.natural)
        for i in cur:
            layer[i] = n
        remaining -= set(cur)
        out.append(cur)
        n += 1
    return layer, out


def rollup(features, feature_tasks, tasks_by_id):
    """Per feature: own tasks, subtree tasks, progress (average pct of subtree tasks), counts."""
    res = {}
    for f in features:
        sub = subtree(features, f["id"])
        tids = sorted({t for s in sub for t in feature_tasks.get(s, []) if t in tasks_by_id}, key=common.natural)
        ts = [tasks_by_id[t] for t in tids]
        res[f["id"]] = {
            "own_tasks": [t for t in feature_tasks.get(f["id"], []) if t in tasks_by_id],
            "task_ids": tids,
            "progress": int(sum(t["pct"] for t in ts) / len(ts) + 0.5) if ts else (100 if f["status"] == "done" else 0),
            "n_tasks": len(ts),
            "n_done": sum(1 for t in ts if t["status"] == "done"),
            "n_doing": sum(1 for t in ts if t["status"] == "doing"),
        }
    return res


def slice_for(features, deps, focus):
    """Focus features + their descendants + everything that depends on them + their direct prerequisites + their parents."""
    core = set()
    for f in focus:
        core |= set(subtree(features, f))
    keep = set(core)
    down = {}
    for f, d in deps:
        down.setdefault(d, []).append(f)
    stack = list(keep)
    while stack:
        for c in down.get(stack.pop(), []):
            if c not in keep:
                keep.add(c)
                stack.append(c)
    keep |= {d for f, d in deps if f in core}
    by = {f["id"]: f for f in features}
    keep |= {by[f].get("parent_id") for f in focus if f in by and by[f].get("parent_id")}
    return keep
