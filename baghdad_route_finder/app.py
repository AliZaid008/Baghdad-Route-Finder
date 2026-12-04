"""
Version 3 - Web app (Python backend + HTML frontend)
====================================================

    pip install flask osmnx
    python app.py            -> the browser opens http://localhost:5000

BACKEND (this file) - a Flask web server written in Python.
    * Downloads (once) the real roads of CENTRAL BAGHDAD (about 12 x 12 km:
      Al-Mansour, Al-Karrada, Al-Jadriya and everything between) from
      OpenStreetMap with osmnx, plus hospitals, schools and police stations,
      and saves them in the "maps" folder.
    * Turns the roads into OUR graph (adjacency list) and runs OUR algorithms
      from pathfinder.py.
    * Talks to the page through these addresses (an "API"):
        GET  /               -> the page (index.html)
        GET  /api/info       -> map size, districts, landmarks, algorithms
        GET  /api/roads      -> every road (only when "Road graph" is switched on)
        POST /api/route      -> runs ONE algorithm from A to B and returns every
                                road it explored (in order), the route and stats
        POST /api/benchmark  -> runs ALL algorithms on the same A and B
        POST /api/meet       -> where should 2-5 friends meet? (one Dijkstra per
                                friend + one multi-source Dijkstra)

FRONTEND (index.html) - the page: map, controls, animations and charts.
"""

import json
import math
import os
import sys
import threading
import time
import webbrowser

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from pathfinder import (ALGORITHMS, benchmark, best_meeting_point, dijkstra_all, find_route,
                        multi_source_dijkstra, path_from_parent, reverse_graph)

HERE = os.path.dirname(os.path.abspath(__file__))
MAP_DIR = os.path.join(HERE, "maps")

# ------------------------------------------------------------------ settings
MAP_NAME = "Central Baghdad"
CENTER = (33.3000, 44.3870)      # between Al-Mansour, Al-Karrada and Al-Jadriya
RADIUS_M = 6000                  # 6 km in every direction -> about 12 x 12 km
if "--small" in sys.argv:        # python app.py --small  -> 8 x 8 km, downloads about twice as fast
    RADIUS_M = 4000

# Districts are just shortcuts: the page flies the map to them.
DISTRICTS = {
    "Al-Mansour": (33.3155, 44.3500),
    "Al-Karrada": (33.3045, 44.4230),
    "Al-Jadriya": (33.2775, 44.3830),
}
LANDMARK_TAGS = {"amenity": ["hospital", "school", "police"]}
MODES = {"fastest": "travel_time", "shortest": "length"}

# The browser cannot draw hundreds of thousands of arrows smoothly, so very
# big searches (Bellman-Ford) send an evenly spread sample of what they explored.
MAX_DRAWN_ROADS = 45000

# OpenStreetMap download servers - the main one is often busy.
OVERPASS_SERVERS = [
    "https://overpass-api.de/api",
    "https://overpass.kumi.systems/api",
    "https://maps.mail.ru/osm/tools/overpass/api",
    "https://overpass.private.coffee/api",
]

app = Flask(__name__)
STATUS = {"text": "Starting…", "error": None}     # shown on the page while the map loads


def status(text):
    STATUS["text"] = text
    print(text)


@app.after_request
def allow_other_pages(resp):
    # lets the page work even when it is opened from a file or another preview server
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return resp


# ====================================================================
#  Downloading the map (osmnx is only used here)
# ====================================================================
def _file(suffix):
    # the size is part of the file name, so changing RADIUS_M downloads a new map
    return os.path.join(MAP_DIR, f"central_baghdad_{RADIUS_M}m{suffix}")


def _server_answers(url):
    """Quick check (10 s) that a server is reachable before sending it a big job."""
    import requests
    try:
        requests.get(url + "/status", timeout=10)
        return True
    except requests.exceptions.RequestException:
        return False


def with_servers(task, what):
    """Run a download, trying each OpenStreetMap server until one answers."""
    import osmnx as ox
    ox.settings.requests_timeout = 180        # give up on a stuck server after 3 minutes
    ox.settings.overpass_rate_limit = False
    last_error = None
    for url in OVERPASS_SERVERS:
        host = url.split("/")[2]
        status(f"Downloading {what} from {host}…")
        if not _server_answers(url):
            print(f"  {host} does not answer, trying the next server")
            continue
        ox.settings.overpass_url = url
        try:
            return task(ox)
        except Exception as exc:
            print(f"  {host} failed ({type(exc).__name__}), trying the next server")
            last_error = exc
    raise RuntimeError(f"Could not download {what} from any server. "
                       "Check the internet and run again.") from last_error


def load_roads():
    import osmnx as ox
    path = _file(".graphml")
    if os.path.exists(path):
        status("Loading the saved map…")
        return ox.load_graphml(path)
    status("Downloading the roads of Central Baghdad (first run only, a few minutes)…")
    G = with_servers(lambda ox: ox.graph_from_point(CENTER, dist=RADIUS_M, network_type="drive"),
                     "roads")
    G = ox.add_edge_speeds(G)          # estimated speed of each road (km/h)
    G = ox.add_edge_travel_times(G)    # -> travel time in seconds
    os.makedirs(MAP_DIR, exist_ok=True)
    ox.save_graphml(G, path)
    return G


def load_landmarks():
    path = _file("_landmarks.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    status("Downloading hospitals, schools and police stations…")
    landmarks = []
    try:
        gdf = with_servers(lambda ox: ox.features_from_point(CENTER, tags=LANDMARK_TAGS, dist=RADIUS_M),
                           "landmarks")
        for _, row in gdf.iterrows():
            kind = row.get("amenity")
            if kind not in LANDMARK_TAGS["amenity"]:
                continue
            point = row.geometry.centroid          # buildings are polygons -> use centre
            name = _clean(row.get("name:en")) or _clean(row.get("name")) or kind.title()
            name_ar = _clean(row.get("name:ar")) or _clean(row.get("name"))
            landmarks.append({"type": kind, "name": name,
                              "name_ar": name_ar if name_ar != name else "",
                              "lat": point.y, "lon": point.x})
    except Exception as exc:                       # no landmarks is not fatal
        print("Could not download landmarks:", exc)
        return landmarks                           # not saved -> tries again next run
    os.makedirs(MAP_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(landmarks, f, ensure_ascii=False, indent=1)
    return landmarks


def _clean(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return str(value).strip()


# ====================================================================
#  The city = graph + helpers
# ====================================================================
class City:
    def __init__(self, G, landmarks):
        import osmnx as ox
        # Cutting the map at its edge leaves some one-way streets you can enter
        # but never leave. Keep only the "strongly connected" part, where every
        # intersection can reach every other one -> "no route" cannot happen.
        status("Building the graph…")
        before = len(G)
        G = ox.truncate.largest_component(G, strongly=True)
        print(f"Graph: {len(G)} intersections, {G.number_of_edges()} roads "
              f"({before - len(G)} unreachable intersections removed)")
        self.G = G
        self.pos = {n: (float(d["y"]), float(d["x"])) for n, d in G.nodes(data=True)}  # (lat, lon)
        self.lat_scale = math.cos(math.radians(CENTER[0]))

        # OUR graph: node -> [(neighbour, weight)], one for each mode
        self.adj, self.rev = {}, {}
        for mode, attr in MODES.items():
            best = {}
            for u, v, data in G.edges(data=True):
                w = float(data.get(attr, data.get("length", 1.0)))
                if (u, v) not in best or w < best[(u, v)]:
                    best[(u, v)] = w
            adj = {n: [] for n in G.nodes}
            for (u, v), w in best.items():
                adj[u].append((v, w))
            self.adj[mode] = adj
            self.rev[mode] = reverse_graph(adj)

        # landmarks outside the map are dropped, the rest get their nearest intersection
        lats = [p[0] for p in self.pos.values()]
        lons = [p[1] for p in self.pos.values()]
        self.bounds = [[min(lats), min(lons)], [max(lats), max(lons)]]
        self.landmarks = []
        for lm in landmarks:
            if not (self.bounds[0][0] <= lm["lat"] <= self.bounds[1][0]
                    and self.bounds[0][1] <= lm["lon"] <= self.bounds[1][1]):
                continue
            lm = dict(lm, id=len(self.landmarks))
            lm["node"] = self.nearest_node(lm["lat"], lm["lon"])
            self.landmarks.append(lm)
        self._roads = None

    def nearest_node(self, lat, lon):
        best, best_d = None, float("inf")
        for node, (y, x) in self.pos.items():
            d = ((x - lon) * self.lat_scale) ** 2 + (y - lat) ** 2
            if d < best_d:
                best, best_d = node, d
        return best

    def edge_data(self, u, v, mode):
        attr = MODES[mode]
        edges = self.G.get_edge_data(u, v).values()
        return min(edges, key=lambda d: float(d.get(attr, d.get("length", 0))))

    def edge_shape(self, u, v, mode):
        """Real (curved) shape of a road as [[lat, lon], ...]."""
        geom = self.edge_data(u, v, mode).get("geometry")
        if geom is not None:
            pts = [[round(y, 6), round(x, 6)] for x, y in geom.coords]
            if pts and _close(pts[0], self.pos[v]):    # stored the other way round
                pts.reverse()
            return pts
        return [list(self.pos[u]), list(self.pos[v])]

    def route_shape(self, path, mode):
        pts = []
        for u, v in zip(path, path[1:]):
            seg = self.edge_shape(u, v, mode)
            pts.extend(seg if not pts else seg[1:])
        return pts or [list(self.pos[path[0]])]

    def route_stats(self, path, mode):
        dist_m = time_s = 0.0
        for u, v in zip(path, path[1:]):
            e = self.edge_data(u, v, mode)
            dist_m += float(e.get("length", 0))
            time_s += float(e.get("travel_time", 0))
        return dist_m, time_s

    def roads(self):
        if self._roads is None:
            seen, out = set(), []
            for u, v, data in self.G.edges(data=True):
                if (v, u) in seen:          # two-way road: send it once
                    continue
                seen.add((u, v))
                geom = data.get("geometry")
                if geom is not None:
                    out.append([[round(y, 5), round(x, 5)] for x, y in geom.coords])
                else:
                    out.append([[round(c, 5) for c in self.pos[u]], [round(c, 5) for c in self.pos[v]]])
            self._roads = out
        return self._roads


def _close(a, b):
    return abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6


_city = None
_lock = threading.Lock()


def get_city():
    global _city
    with _lock:
        if _city is None:
            _city = City(load_roads(), load_landmarks())
        return _city


# ====================================================================
#  API
# ====================================================================
@app.get("/")
def index():
    return send_from_directory(HERE, "index.html")


@app.get("/api/info")
def api_info():
    if STATUS["error"]:
        return jsonify({"error": STATUS["error"]}), 500
    if _city is None:                       # still downloading / loading
        return jsonify({"loading": True, "status": STATUS["text"]}), 503
    city = _city
    return jsonify({
        "name": MAP_NAME,
        "center": CENTER,
        "bounds": city.bounds,
        "size_km": round(RADIUS_M * 2 / 1000),
        "districts": [{"name": n, "center": c} for n, c in DISTRICTS.items()],
        "algorithms": list(ALGORITHMS),
        "landmarks": [{k: lm[k] for k in ("id", "type", "name", "name_ar", "lat", "lon")}
                      for lm in city.landmarks],
        "intersections": len(city.pos),
        "roads": city.G.number_of_edges(),
    })


@app.get("/api/roads")
def api_roads():
    return jsonify(get_city().roads())


def _read_points(data, city):
    """A and B can be a clicked point {"lat","lon"} or a landmark {"landmark": id}."""
    nodes = []
    for key in ("a", "b"):
        p = data[key]
        if p.get("landmark") is not None:
            nodes.append(city.landmarks[int(p["landmark"])]["node"])
        else:
            nodes.append(city.nearest_node(float(p["lat"]), float(p["lon"])))
    return nodes


@app.post("/api/route")
def api_route():
    data = request.get_json()
    city = get_city()
    mode = data.get("mode", "fastest")
    algo = data.get("algorithm", "Bidirectional Dijkstra")
    a, b = _read_points(data, city)
    adj, rev = city.adj[mode], city.rev[mode]

    # run once, timing it, and record every road the algorithm looks at, in order
    explored, meet, path, error = [], None, None, None
    t0 = time.perf_counter()
    for event in ALGORITHMS[algo](adj, a, b, rev):
        kind = event[0]
        if kind == "explore":
            explored.append((event[1], event[2], event[3]))
        elif kind == "meet":
            meet = event[1]
        elif kind == "done":
            path = event[1]
        elif kind == "no_path":
            error = "No road connects these two points."
        elif kind == "negative_cycle":
            error = "Negative cycle found, so no shortest path exists."
    run_ms = (time.perf_counter() - t0) * 1000

    total = len(explored)
    step = max(1, math.ceil(total / MAX_DRAWN_ROADS))       # 1 = draw everything
    drawn = [[0 if side == "A" else 1, *city.pos[u], *city.pos[v]]
             for side, u, v in explored[::step]]

    result = {"a": list(city.pos[a]), "b": list(city.pos[b]), "explored": drawn,
              "sample_step": step,
              "meet": list(city.pos[meet]) if (meet is not None and algo == "Bidirectional Dijkstra") else None,
              "error": error}
    if path:
        dist_m, time_s = city.route_stats(path, mode)
        result.update(path=city.route_shape(path, mode), stats={
            "algorithm": algo, "distance_km": dist_m / 1000, "time_min": time_s / 60,
            "explored": total, "intersections": len(path), "run_ms": run_ms})
    return jsonify(result)


@app.post("/api/benchmark")
def api_benchmark():
    data = request.get_json()
    city = get_city()
    mode = data.get("mode", "fastest")
    a, b = _read_points(data, city)
    rows = []
    for r in benchmark(city.adj[mode], a, b, city.rev[mode]):
        row = {"name": r["name"], "time_ms": r["time_ms"], "memory_kb": r["memory_kb"],
               "explored": r["explored"], "distance_km": None, "time_min": None, "path": None}
        if r["path"]:
            dist_m, time_s = city.route_stats(r["path"], mode)
            row.update(distance_km=dist_m / 1000, time_min=time_s / 60,
                       path=city.route_shape(r["path"], mode))
        rows.append(row)
    return jsonify({"results": rows, "mode": mode})


MAX_FLOOD_PER_FRIEND = 14000   # roads drawn per friend in the "one by one" film
MAX_FLOOD_TOGETHER = 32000     # roads drawn in the "all at once" film


def _sample(seq, limit):
    step = max(1, math.ceil(len(seq) / limit))
    return seq[::step], step


def _r(p):
    return [round(p[0], 5), round(p[1], 5)]


def _nearest_landmark(city, node, max_m=450):
    """Name the meeting point after a landmark when one is close by."""
    lat, lon = city.pos[node]
    best, best_d = None, float("inf")
    for lm in city.landmarks:
        d = math.hypot((lm["lon"] - lon) * 111320 * city.lat_scale, (lm["lat"] - lat) * 110540)
        if d < best_d:
            best, best_d = lm, d
    if best and best_d <= max_m:
        return {"id": best["id"], "name": best["name"], "name_ar": best.get("name_ar", ""), "meters": round(best_d)}
    return None


@app.post("/api/meet")
def api_meet():
    data = request.get_json()
    city = get_city()
    mode = data.get("mode", "fastest")
    adj = city.adj[mode]
    friends = []
    for p in data["friends"][:5]:
        if p.get("landmark") is not None:
            friends.append(city.landmarks[int(p["landmark"])]["node"])
        else:
            friends.append(city.nearest_node(float(p["lat"]), float(p["lon"])))
    if len(friends) < 2:
        return jsonify({"error": "Add at least two friends."}), 400

    # 1) one full Dijkstra per friend: distance from that friend to EVERY junction
    t0 = time.perf_counter()
    runs = [dijkstra_all(adj, f) for f in friends]
    one_ms = (time.perf_counter() - t0) * 1000
    dists = [r[0] for r in runs]

    # 2) one multi-source Dijkstra: all friends in the same priority queue
    t0 = time.perf_counter()
    owner, together = multi_source_dijkstra(adj, friends)
    all_ms = (time.perf_counter() - t0) * 1000

    # 3) the two possible answers: fairest (minimax) and least total travel (min-sum)
    answers = {}
    for objective in ("fair", "total"):
        node, score = best_meeting_point(dists, objective)
        if node is None:
            return jsonify({"error": "These friends cannot all reach one common place."}), 400
        trips = []
        for (dist, parent, _), f in zip(runs, friends):
            path = path_from_parent(parent, node)
            dist_m, time_s = city.route_stats(path, mode)
            trips.append({"km": dist_m / 1000, "min": time_s / 60,
                          "path": [_r(p) for p in city.route_shape(path, mode)]})
        answers[objective] = {
            "point": _r(city.pos[node]), "landmark": _nearest_landmark(city, node),
            "longest_km": max(t["km"] for t in trips), "longest_min": max(t["min"] for t in trips),
            "total_km": sum(t["km"] for t in trips), "total_min": sum(t["min"] for t in trips),
            "trips": trips}

    one_by_one, steps1 = [], []
    for _, _, order in runs:
        sample, step = _sample(order, MAX_FLOOD_PER_FRIEND)
        one_by_one.append([[*_r(city.pos[u]), *_r(city.pos[v])] for u, v in sample])
        steps1.append(len(order))
    sample, _ = _sample(together, MAX_FLOOD_TOGETHER)
    all_at_once = [[i, *_r(city.pos[u]), *_r(city.pos[v])] for i, u, v in sample]

    return jsonify({
        "friends": [_r(city.pos[f]) for f in friends],
        "one_by_one": one_by_one, "one_by_one_counts": steps1, "one_ms": one_ms,
        "all_at_once": all_at_once, "all_count": len(together), "all_ms": all_ms,
        "answers": answers, "mode": mode})


@app.errorhandler(Exception)
def on_error(exc):
    if isinstance(exc, HTTPException):
        return exc
    print("Error:", exc)
    return jsonify({"error": str(exc)}), 500


def load_in_background():
    try:
        get_city()
        status("Ready ->  http://localhost:5000")
    except Exception as exc:
        STATUS["error"] = f"Could not load the map: {exc}"
        print(STATUS["error"])


if __name__ == "__main__":
    # the server starts at once; the map loads in the background and the page
    # shows the progress, then connects by itself
    threading.Thread(target=load_in_background, daemon=True).start()
    print("Open  http://localhost:5000  (the page connects when the map is ready)")
    threading.Timer(1.0, lambda: webbrowser.open("http://localhost:5000")).start()
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
