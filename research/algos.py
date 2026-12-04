"""
algos.py - instrumented shortest-path solvers used for the benchmark.

Graph format (built by graphs.py):
    succ[u] = {v: w}   outgoing roads, w = cost (seconds or metres); parallel
                       edges are collapsed to the cheapest one, which leaves
                       every shortest-path cost unchanged.
    pred[v] = {u: w}   the same roads, reversed.
Every solver returns (path, cost, expanded) where `expanded` is the number of
nodes settled (taken from the priority queue / queue / stack).  An unreachable
target returns (None, inf, expanded).
"""
import heapq
import math
from collections import deque

INF = float("inf")


def _rebuild(parent, goal):
    path, node = [], goal
    while node is not None:
        path.append(node)
        node = parent[node]
    return path[::-1]


def route_cost(succ, path):
    return sum(succ[u][v] for u, v in zip(path, path[1:]))


# ---------------------------------------------------------------- Dijkstra
def dijkstra(succ, pred, s, t, h=None):
    dist, parent, heap, done = {s: 0.0}, {s: None}, [(0.0, s)], set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        if u == t:
            return _rebuild(parent, t), d, len(done)
        for v, w in succ[u].items():
            nd = d + w
            if nd < dist.get(v, INF):
                dist[v], parent[v] = nd, u
                heapq.heappush(heap, (nd, v))
    return None, INF, len(done)


# --------------------------------------------------- Bidirectional Dijkstra
def bidirectional(succ, pred, s, t, h=None):
    if s == t:
        return [s], 0.0, 1
    adj = (succ, pred)
    dist = ({s: 0.0}, {t: 0.0})
    par = ({s: None}, {t: None})
    done = (set(), set())
    heap = ([(0.0, s)], [(0.0, t)])
    best, meet = INF, None
    while heap[0] and heap[1]:
        if heap[0][0][0] + heap[1][0][0] >= best:
            break
        k = 0 if heap[0][0][0] <= heap[1][0][0] else 1
        d, u = heapq.heappop(heap[k])
        if u in done[k]:
            continue
        done[k].add(u)
        for v, w in adj[k][u].items():
            nd = d + w
            if nd < dist[k].get(v, INF):
                dist[k][v], par[k][v] = nd, u
                heapq.heappush(heap[k], (nd, v))
            if v in dist[1 - k] and dist[k][v] + dist[1 - k][v] < best:
                best, meet = dist[k][v] + dist[1 - k][v], v
    expanded = len(done[0]) + len(done[1])
    if meet is None:
        return None, INF, expanded
    a = _rebuild(par[0], meet)
    b, node = [], par[1][meet]
    while node is not None:
        b.append(node)
        node = par[1][node]
    return a + b, best, expanded


# ------------------------------------------------------------------- A*
def astar(succ, pred, s, t, h):
    """h(u, t) must be admissible (never over-estimates the remaining cost)."""
    g, parent, done = {s: 0.0}, {s: None}, set()
    heap = [(h(s, t), 0.0, s)]
    while heap:
        f, d, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        if u == t:
            return _rebuild(parent, t), d, len(done)
        for v, w in succ[u].items():
            nd = d + w
            if nd < g.get(v, INF):
                g[v], parent[v] = nd, u
                heapq.heappush(heap, (nd + h(v, t), nd, v))
    return None, INF, len(done)


# ------------------------------------------------------------ Bellman-Ford
def bellman_ford(succ, pred, s, t, h=None, deadline=None):
    """Early-exit Bellman-Ford with a source-reachable-only relaxation.
    `expanded` = number of edge relaxations attempted / 1 (reported as rounds*E
    work is not comparable with settled nodes, so we return relaxations)."""
    import time
    dist, parent = {s: 0.0}, {s: None}
    relax = 0
    nodes = list(succ)
    for _ in range(len(nodes) - 1):
        changed = False
        for u in nodes:
            du = dist.get(u)
            if du is None:
                continue
            for v, w in succ[u].items():
                relax += 1
                if du + w < dist.get(v, INF):
                    dist[v], parent[v] = du + w, u
                    changed = True
        if not changed:
            break
        if deadline and time.perf_counter() > deadline:
            raise TimeoutError
    if t not in dist:
        return None, INF, relax
    return _rebuild(parent, t), dist[t], relax


# --------------------------------------------------------- BFS and DFS
def bfs(succ, pred, s, t, h=None):
    parent, q, n = {s: None}, deque([s]), 0
    while q:
        u = q.popleft(); n += 1
        if u == t:
            p = _rebuild(parent, t)
            return p, route_cost(succ, p), n
        for v in succ[u]:
            if v not in parent:
                parent[v] = u
                q.append(v)
    return None, INF, n


def dfs(succ, pred, s, t, h=None):
    parent, stack = {}, [(s, None)]
    while stack:
        u, p = stack.pop()
        if u in parent:
            continue
        parent[u] = p
        if u == t:
            path = _rebuild(parent, t)
            return path, route_cost(succ, path), len(parent)
        for v in reversed(list(succ[u])):
            if v not in parent:
                stack.append((v, u))
    return None, INF, len(parent)


# ------------------------------------------------------------------ LPA*
class LPAStar:
    """Lifelong Planning A* (Koenig, Likhachev & Furcy, 2004) for a fixed
    source/target pair.  After edge costs change, `update_edges` + `compute`
    repairs the previous search instead of starting again.
    The class keeps its own copy of the costs so that it always sees the
    graph exactly as it was when it was last told about changes."""

    def __init__(self, succ, pred, s, t, h):
        self.succ = {u: dict(e) for u, e in succ.items()}
        self.pred = {v: dict(e) for v, e in pred.items()}
        self.s, self.t, self.h = s, t, h
        self.g, self.rhs = {}, {s: 0.0}
        self.heap, self.inq = [], {}
        self._push(s)
        self.expanded = 0

    def _key(self, u):
        m = min(self.g.get(u, INF), self.rhs.get(u, INF))
        return (m + self.h(u, self.t), m)

    def _push(self, u):
        k = self._key(u)
        self.inq[u] = k
        heapq.heappush(self.heap, (k, u))

    def _update_vertex(self, u):
        if u != self.s:
            best = INF
            g = self.g
            for p, w in self.pred[u].items():
                c = g.get(p, INF) + w
                if c < best:
                    best = c
            self.rhs[u] = best
        self.inq.pop(u, None)
        if self.g.get(u, INF) != self.rhs.get(u, INF):
            self._push(u)

    def _top(self):
        while self.heap:
            k, u = self.heap[0]
            if self.inq.get(u) == k:
                return k
            heapq.heappop(self.heap)
        return (INF, INF)

    def compute(self):
        n = 0
        t = self.t
        while (self._top() < self._key(t)
               or self.rhs.get(t, INF) != self.g.get(t, INF)):
            k, u = heapq.heappop(self.heap)
            if self.inq.get(u) != k:
                continue
            del self.inq[u]
            n += 1
            if self.g.get(u, INF) > self.rhs.get(u, INF):
                self.g[u] = self.rhs[u]
                for v in self.succ[u]:
                    self._update_vertex(v)
            else:
                self.g[u] = INF
                self._update_vertex(u)
                for v in self.succ[u]:
                    self._update_vertex(v)
            if not self.heap:
                break
        self.expanded = n
        return self.path()

    def update_edges(self, changes):
        """changes: iterable of (u, v, new_cost)  (INF = closed road)."""
        for u, v, w in changes:
            self.succ[u][v] = w
            self.pred[v][u] = w
            self._update_vertex(v)

    def path(self):
        t, s = self.t, self.s
        cost = self.g.get(t, INF)
        if cost == INF:
            return None, INF
        path, v = [t], t
        while v != s:
            best, bp = INF, None
            for p, w in self.pred[v].items():
                c = self.g.get(p, INF) + w
                if c < best:
                    best, bp = c, p
            if bp is None or len(path) > len(self.succ) + 1:
                return None, INF
            path.append(bp)
            v = bp
        return path[::-1], cost


# --------------------------------------------------- proposed: adaptive selector
def route_unaffected(route_edges, changes):
    """Selection test.  If every change is a cost INCREASE (closure or
    congestion) and none of the changed roads lies on the current optimal
    route, the route is still optimal: its own cost did not change and every
    other route can only have become more expensive."""
    for u, v, old, new in changes:
        if new < old:
            return False
        if (u, v) in route_edges:
            return False
    return True
