"""Correctness tests: random graphs + the real Baghdad network."""
import random, math, time
from algos import *
from graphs import load_full, network, heuristic

def rand_graph(n, m, seed):
    r = random.Random(seed)
    succ = {i: {} for i in range(n)}; pred = {i: {} for i in range(n)}
    for _ in range(m):
        u, v = r.randrange(n), r.randrange(n)
        if u != v:
            w = r.uniform(1, 10); succ[u][v] = w; pred[v][u] = w
    return succ, pred

def check(succ, pred, s, t, h, ref):
    for f in (bidirectional, astar, bellman_ford):
        p, c, _ = f(succ, pred, s, t, h)
        assert (p is None) == (ref[0] is None), (f.__name__, s, t)
        if p: assert abs(c - ref[1]) < 1e-6 and abs(route_cost(succ, p) - c) < 1e-6 and p[0] == s and p[-1] == t, f.__name__
    for f in (bfs, dfs):
        p, c, _ = f(succ, pred, s, t, h)
        assert (p is None) == (ref[0] is None)
        if p: assert c >= ref[1] - 1e-6

zero = lambda u, t: 0.0
nt = 0
for seed in range(200):
    succ, pred = rand_graph(40, 90, seed)   # sparse -> many unreachable and one-way cases
    r = random.Random(seed)
    for _ in range(10):
        s, t = r.randrange(40), r.randrange(40)
        ref = dijkstra(succ, pred, s, t)
        check(succ, pred, s, t, zero, ref); nt += 1
        # LPA*: initial + 3 rounds of random changes (increases, decreases, closures)
        L = LPAStar(succ, pred, s, t, zero); p, c = L.compute()
        assert (p is None) == (ref[0] is None) and (p is None or abs(c - ref[1]) < 1e-6)
        cur = {u: dict(e) for u, e in succ.items()}; cp = {u: dict(e) for u, e in pred.items()}
        for _ in range(3):
            ch = []
            for _ in range(5):
                u = r.randrange(40)
                if cur[u]:
                    v = r.choice(list(cur[u])); w = r.choice([INF, r.uniform(1, 20)])
                    cur[u][v] = w; cp[v][u] = w; ch.append((u, v, w))
            L.update_edges(ch); p, c = L.compute()
            cs = {u: {v: w for v, w in e.items() if w < INF} for u, e in cur.items()}
            cpp = {u: {v: w for v, w in e.items() if w < INF} for u, e in cp.items()}
            ref2 = dijkstra(cs, cpp, s, t)
            assert (p is None) == (ref2[0] is None), (seed, s, t)
            if p: assert abs(c - ref2[1]) < 1e-6 and abs(route_cost(cur, p) - c) < 1e-6
print('random graphs OK:', nt, 'queries')

G = load_full()
for weight in ('travel_time', 'length'):
    net = network(G, 2000, weight); h = heuristic(net, weight)
    nodes = list(net['succ']); r = random.Random(1)
    # admissibility check on every edge
    bad = sum(1 for u in net['succ'] for v, w in net['succ'][u].items() if h(u, v) > w + 1e-9)
    print(weight, 'nodes', net['nodes'], 'edges', net['edges'], 'inadmissible edges', bad)
    for _ in range(40):
        s, t = r.choice(nodes), r.choice(nodes)
        ref = dijkstra(net['succ'], net['pred'], s, t)
        check(net['succ'], net['pred'], s, t, h, ref)
    print(weight, 'Baghdad 2 km OK')
