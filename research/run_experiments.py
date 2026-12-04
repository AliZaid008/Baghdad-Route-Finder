"""
run_experiments.py - every number in the report comes from the CSV files this
script writes into results/.   Run:  python run_experiments.py
"""
import csv, gc, json, os, platform, random, statistics, sys, time, tracemalloc

import networkx, osmnx, scipy, matplotlib
from algos import (INF, astar, bellman_ford, bfs, bidirectional, dfs, dijkstra,
                   route_cost, LPAStar, route_unaffected)
from graphs import GRAPHML, haversine, heuristic, load_full, network, sha256

SEED = 2026
WEIGHT = "travel_time"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(OUT, exist_ok=True)
ALGOS = {"Dijkstra": dijkstra, "Bidirectional Dijkstra": bidirectional, "A*": astar,
         "BFS": bfs, "DFS": dfs}
REPEATS = 5


def timed(fn, *a, **k):
    gc.disable()   # gc.collect() is run once per query instead (it is slow with the big OSM graph in memory)
    t0 = time.perf_counter_ns()
    try:
        r = fn(*a, **k)
    finally:
        t1 = time.perf_counter_ns(); gc.enable()
    return r, (t1 - t0) / 1e6


def distance_m(net, path):
    return sum(net["lengths"][(u, v)] for u, v in zip(path, path[1:])) if path else None


def pairs(net, n, rng):
    nodes = sorted(net["succ"])
    out = []
    while len(out) < n:
        s, t = rng.choice(nodes), rng.choice(nodes)
        if s != t:
            out.append((s, t))
    return out


def writer(name, fields):
    f = open(os.path.join(OUT, name), "w", newline="")
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    return f, w


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------ setup
G = load_full()
gc.freeze()   # move the loaded OSM graph out of the collector's way
meta = dict(
    graphml=os.path.basename(GRAPHML), sha256=sha256(GRAPHML),
    osm_query="osmnx.graph_from_point((33.30, 44.387), dist=6000, network_type='drive')",
    full_nodes=G.number_of_nodes(), full_edges=G.number_of_edges(),
    python=sys.version.split()[0], osmnx=osmnx.__version__, networkx=networkx.__version__,
    scipy=scipy.__version__, matplotlib=matplotlib.__version__,
    platform=platform.platform(), cpu=platform.processor() or "see lscpu",
    seed=SEED, repeats=REPEATS, weight=WEIGHT, started=time.strftime("%Y-%m-%d %H:%M:%S"))
nets = {}
for r in (2000, 4000, 6000):
    nets[r] = network(G, r, WEIGHT)
    meta[f"net_{r}"] = dict(nodes=nets[r]["nodes"], edges=nets[r]["edges"],
                            raw_edges=nets[r]["raw_edges"], vmax_ms=nets[r]["vmax"])
    log("network", r, nets[r]["nodes"], nets[r]["edges"])

# ------------------------------------------------------------ 1. static
FIELDS = ["graph", "scenario", "algorithm", "query_id", "repeat", "seed", "source", "target",
          "nodes", "edges", "latency_ms", "cost_s", "distance_m", "hops", "expanded",
          "reference_cost_s", "gap_pct", "valid_route", "timeout", "straight_m"]
f, w = writer("static_raw.csv", FIELDS)
rng = random.Random(SEED)
for r, net in nets.items():
    succ, pred, h = net["succ"], net["pred"], heuristic(net, WEIGHT)
    qs = pairs(net, 1000, rng)
    for name, fn in ALGOS.items():            # warm-up
        fn(succ, pred, qs[0][0], qs[0][1], h)
    for qi, (s, t) in enumerate(qs):
        gc.collect()
        ref = dijkstra(succ, pred, s, t)[1]
        straight = haversine(*net["coords"][s], *net["coords"][t])
        order = list(ALGOS); rng.shuffle(order)
        for name in order:
            for rep in range(REPEATS):
                (p, c, ex), ms = timed(ALGOS[name], succ, pred, s, t, h)
                valid = p is not None and p[0] == s and p[-1] == t and abs(route_cost(succ, p) - c) < 1e-6
                w.writerow(dict(graph=f"Baghdad-{r//1000}km", scenario="static", algorithm=name,
                    query_id=qi, repeat=rep, seed=SEED, source=s, target=t, nodes=net["nodes"],
                    edges=net["edges"], latency_ms=round(ms, 4), cost_s=round(c, 4),
                    distance_m=round(distance_m(net, p), 2), hops=len(p) - 1, expanded=ex,
                    reference_cost_s=round(ref, 4), gap_pct=round(100 * (c - ref) / ref, 6),
                    valid_route=int(valid), timeout=0, straight_m=round(straight, 1)))
        # Bellman-Ford: first 50 queries only, one run, 120 s limit
        if qi < 50:
            try:
                (p, c, ex), ms = timed(bellman_ford, succ, pred, s, t, None,
                                       deadline=time.perf_counter() + 120)
                to = 0
            except TimeoutError:
                p, c, ex, ms, to = None, INF, 0, 120000, 1
            w.writerow(dict(graph=f"Baghdad-{r//1000}km", scenario="static", algorithm="Bellman-Ford",
                query_id=qi, repeat=0, seed=SEED, source=s, target=t, nodes=net["nodes"],
                edges=net["edges"], latency_ms=round(ms, 4), cost_s=round(c, 4) if p else "",
                distance_m=round(distance_m(net, p), 2) if p else "", hops=len(p) - 1 if p else "",
                expanded=ex, reference_cost_s=round(ref, 4),
                gap_pct=round(100 * (c - ref) / ref, 6) if p else "",
                valid_route=int(p is not None), timeout=to, straight_m=round(straight, 1)))
        if qi % 50 == 0:
            log("static", r, qi); f.flush()
f.close()

# ------------------------------------------------------------ 2. memory
f, w = writer("memory_raw.csv", ["graph", "algorithm", "query_id", "peak_memory_MB"])
for r, net in nets.items():
    succ, pred, h = net["succ"], net["pred"], heuristic(net, WEIGHT)
    qs = pairs(net, 50, random.Random(SEED + r))
    for qi, (s, t) in enumerate(qs):
        for name, fn in list(ALGOS.items()) + ([("Bellman-Ford", bellman_ford)] if qi < 10 else []):
            gc.collect(); tracemalloc.start()
            fn(succ, pred, s, t, h)
            peak = tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
            w.writerow(dict(graph=f"Baghdad-{r//1000}km", algorithm=name, query_id=qi,
                            peak_memory_MB=round(peak / 1e6, 4)))
    log("memory", r)
f.close()


# ------------------------------------------------------------ 3. dynamic
def make_update(net, kind, level, rng):
    """Returns list of (u, v, old, new).  closure: fraction of edges -> INF,
    congestion: 20 % of edges multiplied by `level`."""
    edges = [(u, v) for u in net["succ"] for v in net["succ"][u]]
    if kind == "closure":
        chosen = rng.sample(edges, max(1, int(level * len(edges))))
        return [(u, v, net["succ"][u][v], INF) for u, v in chosen]
    chosen = rng.sample(edges, int(0.20 * len(edges)))
    return [(u, v, net["succ"][u][v], net["succ"][u][v] * level) for u, v in chosen]


def apply(net, changes):
    succ = {u: dict(e) for u, e in net["succ"].items()}
    pred = {v: dict(e) for v, e in net["pred"].items()}
    for u, v, old, new in changes:
        if new == INF:
            del succ[u][v]; del pred[v][u]
        else:
            succ[u][v] = new; pred[v][u] = new
    return succ, pred


SCEN = [("closure", 0.01), ("closure", 0.05), ("closure", 0.10),
        ("congestion", 1.25), ("congestion", 1.5), ("congestion", 2.0)]
DFIELDS = ["graph", "phase", "scenario", "level", "query_id", "repeat", "method", "latency_ms",
           "selection_ms", "decision", "cost_s", "reference_cost_s", "gap_pct", "valid_route",
           "reachable", "changed_edges", "changed_fraction", "changed_on_route", "lpa_init_ms",
           "expanded"]
f, w = writer("dynamic_raw.csv", DFIELDS)


def run_dynamic(net, phase, nq, reps, rng):
    succ0, pred0, h = net["succ"], net["pred"], heuristic(net, WEIGHT)
    gname = f"Baghdad-{net['radius']//1000}km"
    qs = pairs(net, nq, rng)
    for kind, level in SCEN:
        for qi, (s, t) in enumerate(qs):
            changes = make_update(net, kind, level, rng)
            frac = len(changes) / net["edges"]
            p0, c0, _ = astar(succ0, pred0, s, t, h)           # previous optimal route (state)
            route_edges = set(zip(p0, p0[1:]))
            on_route = sum((u, v) in route_edges for u, v, _, _ in changes)
            succ, pred = apply(net, changes)
            gc.collect()
            ref = dijkstra(succ, pred, s, t)[1]
            reach = ref < INF
            for rep in range(reps):
                res = {}
                for name, fn in (("Dijkstra (recompute)", dijkstra),
                                 ("Bidirectional (recompute)", bidirectional),
                                 ("A* (recompute)", astar)):
                    (p, c, ex), ms = timed(fn, succ, pred, s, t, h)
                    res[name] = (p, c, ms, 0.0, "recompute", ex)
                L = LPAStar(succ0, pred0, s, t, h)
                _, init_ms = timed(L.compute)
                ch = [(u, v, new) for u, v, old, new in changes]
                def lpa_repair():
                    L.update_edges(ch); return L.compute()
                (p, c), ms = timed(lpa_repair)
                res["LPA* (incremental)"] = (p, c, ms, 0.0, "repair", L.expanded)
                # proposed method, step 1: the reuse test (its time is logged on its own;
                # the analysis adds the time of the fallback solver measured above on the
                # same query and repetition when the test fails)
                ok, sel_ms = timed(route_unaffected, route_edges, changes)
                if ok:
                    res["Reuse check"] = (p0, route_cost(succ, p0), sel_ms, sel_ms, "reuse", 0)
                else:
                    res["Reuse check"] = (None, INF, sel_ms, sel_ms, "solve", 0)
                for name, (p, c, ms, sms, dec, ex) in res.items():
                    if name == "Reuse check" and dec == "solve":
                        p, c = res["A* (recompute)"][0], res["A* (recompute)"][1]
                    valid = (p is not None and p[0] == s and p[-1] == t
                             and all(v in succ[u] for u, v in zip(p, p[1:])))
                    w.writerow(dict(graph=gname, phase=phase, scenario=kind, level=level,
                        query_id=qi, repeat=rep, method=name, latency_ms=round(ms, 4),
                        selection_ms=round(sms, 4), decision=dec,
                        cost_s=round(c, 4) if c < INF else "", reference_cost_s=round(ref, 4) if reach else "",
                        gap_pct=round(100 * (c - ref) / ref, 6) if (reach and c < INF) else "",
                        valid_route=int(valid) if reach else "", reachable=int(reach),
                        changed_edges=len(changes), changed_fraction=round(frac, 5),
                        changed_on_route=on_route, lpa_init_ms=round(init_ms, 3), expanded=ex))
            if qi % 25 == 0:
                log("dynamic", phase, kind, level, qi); f.flush()


run_dynamic(nets[4000], "development", 100, 1, random.Random(SEED + 1))
run_dynamic(nets[6000], "test", 300, 3, random.Random(SEED + 2))
f.close()

# ------------------------------------------------------ 4. update sequences
f, w = writer("sequence_raw.csv", ["graph", "sequence_id", "step", "method", "latency_ms",
                                    "decision", "cost_s", "reference_cost_s", "valid_route"])
net = nets[6000]; h = heuristic(net, WEIGHT); rng = random.Random(SEED + 3)
qs = pairs(net, 50, rng)
for qi, (s, t) in enumerate(qs):
    steps = []
    closed = set()
    edges = [(u, v) for u in net["succ"] for v in net["succ"][u]]
    for k in range(10):
        new = [e for e in rng.sample(edges, int(0.005 * len(edges))) if e not in closed]
        closed.update(new)
        steps.append([(u, v, net["succ"][u][v], INF) for u, v in new])
    succ = {u: dict(e) for u, e in net["succ"].items()}
    pred = {v: dict(e) for v, e in net["pred"].items()}
    L = LPAStar(succ, pred, s, t, h); L.compute()
    route, _, _ = astar(succ, pred, s, t, h)
    routes = {"Proposed (reuse + A*)": route, "Proposed (reuse + Bidirectional)": route}
    for k, ch in enumerate(steps):
        for u, v, old, new in ch:
            del succ[u][v]; del pred[v][u]
        ref = dijkstra(succ, pred, s, t)[1]
        out = {}
        (p, c, _), ms = timed(astar, succ, pred, s, t, h); out["A* (recompute)"] = (p, c, ms, "recompute")
        (p, c, _), ms = timed(dijkstra, succ, pred, s, t); out["Dijkstra (recompute)"] = (p, c, ms, "recompute")
        def rep():
            L.update_edges([(u, v, INF) for u, v, o, n in ch]); return L.compute()
        (p, c), ms = timed(rep); out["LPA* (incremental)"] = (p, c, ms, "repair")
        (p, c, _), ms = timed(bidirectional, succ, pred, s, t); out["Bidirectional (recompute)"] = (p, c, ms, "recompute")
        # proposed: reuse the current route if the update cannot affect it, otherwise solve
        for label, solver in (("Proposed (reuse + A*)", astar), ("Proposed (reuse + Bidirectional)", bidirectional)):
            route = routes[label]
            if route is not None:
                ok, sel = timed(route_unaffected, set(zip(route, route[1:])), ch)
            else:
                ok, sel = False, 0.0
            if ok:
                out[label] = (route, route_cost(succ, route), sel, "reuse")
            else:
                (p, c, _), ms = timed(solver, succ, pred, s, t, h)
                routes[label] = p
                out[label] = (p, c, ms + sel, "solve")
        for name, (p, c, ms, dec) in out.items():
            valid = p is not None and all(v in succ[u] for u, v in zip(p, p[1:]))
            w.writerow(dict(graph="Baghdad-6km", sequence_id=qi, step=k, method=name,
                latency_ms=round(ms, 4), decision=dec, cost_s=round(c, 4) if c < INF else "",
                reference_cost_s=round(ref, 4) if ref < INF else "",
                valid_route=int(valid) if ref < INF else ""))
    if qi % 10 == 0:
        log("sequence", qi); f.flush()
f.close()

meta["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
json.dump(meta, open(os.path.join(OUT, "run_metadata.json"), "w"), indent=2)
log("done")
