"""DAG 純函式：環檢查、層級、版面、關鍵路徑、快照正規化、diff。不碰資料庫。"""
import hashlib
import json
from collections import defaultdict


def has_cycle(edges):
    g = defaultdict(list)
    for s, d in edges:
        g[s].append(d)
    state = {}

    def dfs(u):
        state[u] = 1
        for v in list(g[u]):
            if state.get(v) == 1 or (v not in state and dfs(v)):
                return True
        state[u] = 2
        return False
    return any(n not in state and dfs(n) for n in list(g))


def find_cycle(edges):
    """回傳環上的節點列（找不到回 []）。"""
    g = defaultdict(list)
    for s, d in edges:
        g[s].append(d)
    state, stack = {}, []

    def dfs(u):
        state[u] = 1
        stack.append(u)
        for v in g[u]:
            if state.get(v) == 1:
                return stack[stack.index(v):] + [v]
            if v not in state:
                r = dfs(v)
                if r:
                    return r
        state[u] = 2
        stack.pop()
        return None
    for n in list(g):
        if n not in state:
            r = dfs(n)
            if r:
                return r
    return []


def layers(nodes, edges):
    """每個節點的層 = 從任一根節點走過來的最長距離。"""
    parents = defaultdict(list)
    for s, d in edges:
        parents[d].append(s)
    memo = {}

    def depth(n):
        if n not in memo:
            memo[n] = 0 if not parents[n] else 1 + max(depth(p) for p in parents[n])
        return memo[n]
    return {n: depth(n) for n in nodes}


def _nat(s):
    import re
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]


def layout(nodes, edges, x0=32, dx=296, y0=90, gap_first=130, min_gap=84):
    """確定性版面：x = 32 + 296×層；同層依上游 y 的重心排序，再以 id 自然排序，最小間距 min_gap。"""
    lay = layers(nodes, edges)
    parents = defaultdict(list)
    for s, d in edges:
        parents[d].append(s)
    ys, out = {}, {}
    for L in range(max(lay.values(), default=0) + 1):
        ids = [n for n in nodes if lay[n] == L]
        if L == 0:
            ids.sort(key=_nat)
            for i, n in enumerate(ids):
                ys[n] = y0 + gap_first * i
        else:
            want = {n: sum(ys[p] for p in parents[n]) / len(parents[n]) for n in ids}
            ids.sort(key=lambda n: (want[n], _nat(n)))
            last = None
            for n in ids:
                y = want[n]
                if last is not None and y < last + min_gap:
                    y = last + min_gap
                ys[n] = round(y)
                last = ys[n]
    for n in nodes:
        out[n] = {"layer": lay[n], "x": x0 + dx * lay[n], "y": ys[n]}
    return out


def pick(cands):
    """候選 (總權重, 路徑)：權重大者優先；同分取節點少者；再取字典序小者。"""
    return max(sorted(cands, key=lambda t: t[1]), key=lambda t: (t[0], -len(t[1])))


def critical_path(nodes, edges, weight):
    children = defaultdict(list)
    has_parent = set()
    for s, d in edges:
        children[s].append(d)
        has_parent.add(d)
    best = {}

    def walk(n):
        if n not in best:
            tails = [walk(c) for c in children[n]]
            tail = pick(tails) if tails else (0, [])
            best[n] = (weight.get(n, 0) + tail[0], [n] + tail[1])
        return best[n]
    roots = [n for n in nodes if n not in has_parent]
    return pick([walk(n) for n in roots]) if roots else (0, [])


def canonical(snapshot):                      # snapshot = {"features":[...], "edges":[[s,d],...]}
    keep = ("id", "title", "status", "spec_id")
    feats = sorted(({k: f.get(k) for k in keep} for f in snapshot["features"]), key=lambda f: f["id"])
    edges = sorted([list(e) for e in snapshot["edges"]])
    return json.dumps({"features": feats, "edges": edges}, sort_keys=True,
                      separators=(",", ":"), ensure_ascii=False)


def snapshot_hash(snapshot):
    return hashlib.sha256(canonical(snapshot).encode("utf-8")).hexdigest()[:8]


def diff(a, b):
    fa = {f["id"]: f for f in a["features"]}
    fb = {f["id"]: f for f in b["features"]}
    ea, eb = {tuple(e) for e in a["edges"]}, {tuple(e) for e in b["edges"]}
    return {"nodes_added": sorted(fb.keys() - fa.keys()),
            "nodes_removed": sorted(fa.keys() - fb.keys()),
            "nodes_changed": sorted(i for i in fa.keys() & fb.keys() if fa[i] != fb[i]),
            "edges_added": sorted(map(list, eb - ea)), "edges_removed": sorted(map(list, ea - eb))}


def stat_line(d):
    return f"+{len(d['nodes_added'])} 節點 · +{len(d['edges_added'])} 依賴"
