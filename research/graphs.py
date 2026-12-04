"""graphs.py - builds the benchmark networks from the saved OpenStreetMap snapshot."""
import hashlib
import math
import os

import networkx as nx
import osmnx as ox

HERE = os.path.dirname(os.path.abspath(__file__))
GRAPHML = os.path.join(HERE, "..", "baghdad_route_finder", "maps", "central_baghdad_6000m.graphml")
CENTER = (33.30, 44.387)
R_EARTH = 6371008.8


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH * math.asin(math.sqrt(a))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_full():
    return ox.load_graphml(GRAPHML)


def network(G, radius_m, weight):
    """Sub-network within radius_m of the centre, largest strongly connected
    component, as succ/pred dicts with the cheapest parallel edge."""
    keep = [n for n, d in G.nodes(data=True)
            if haversine(CENTER[0], CENTER[1], d["y"], d["x"]) <= radius_m]
    H = G.subgraph(keep)
    comp = max(nx.strongly_connected_components(H), key=len)
    H = H.subgraph(comp)
    succ = {n: {} for n in H.nodes}
    pred = {n: {} for n in H.nodes}
    vmax = 0.0
    for u, v, d in H.edges(data=True):
        if u == v:
            continue
        w = float(d[weight])
        if w <= 0:
            w = 1e-6
        if w < succ[u].get(v, math.inf):
            succ[u][v] = w
            pred[v][u] = w
        if d.get("travel_time", 0) > 0:
            vmax = max(vmax, float(d["length"]) / float(d["travel_time"]))
    coords = {n: (H.nodes[n]["y"], H.nodes[n]["x"]) for n in H.nodes}
    n_edges = sum(len(e) for e in succ.values())
    lengths = {(u, v): min(float(d["length"]) for d in H.get_edge_data(u, v).values())
               for u in succ for v in succ[u]}
    return dict(succ=succ, pred=pred, coords=coords, vmax=vmax, nodes=len(succ),
                edges=n_edges, raw_edges=H.number_of_edges(), lengths=lengths, radius=radius_m)


def heuristic(net, weight):
    """Admissible A* heuristic: great-circle distance (metres) for length,
    or great-circle distance / fastest speed in the network for travel time.
    Multiplied by 0.999 to absorb floating-point rounding."""
    c = net["coords"]
    vmax = net["vmax"]
    if weight == "length":
        def h(u, t):
            a, b = c[u], c[t]
            return 0.999 * haversine(a[0], a[1], b[0], b[1])
    else:
        def h(u, t):
            a, b = c[u], c[t]
            return 0.999 * haversine(a[0], a[1], b[0], b[1]) / vmax
    return h
