"""Runs app.py and pathfinder.py unchanged inside the browser (Pyodide).

There is no Flask and no osmnx in the browser, so this file gives app.py tiny
stand-ins for the few parts of them it uses, builds the City from the exported
JSON map, and answers the page's /api/... requests by calling app.py's own
functions.
"""
import json
import sys
import types


# ---------------------------------------------------------------- stand-ins
class _Request:
    body = None

    def get_json(self):
        return self.body


class _Flask:
    def __init__(self, *a, **k):
        pass

    def _keep(self, *a, **k):
        return lambda f: f

    get = post = route = errorhandler = _keep

    def after_request(self, f):
        return f


request = _Request()
flask = types.ModuleType("flask")
flask.Flask, flask.request = _Flask, request
flask.jsonify = lambda x=None, **k: x if x is not None else k
flask.send_from_directory = lambda *a, **k: None
werkzeug = types.ModuleType("werkzeug")
werkzeug.exceptions = types.ModuleType("werkzeug.exceptions")
werkzeug.exceptions.HTTPException = type("HTTPException", (Exception,), {})
osmnx = types.ModuleType("osmnx")
osmnx.truncate = types.SimpleNamespace(largest_component=lambda G, strongly=True: G)  # done in export_map.py
sys.modules.update({"flask": flask, "werkzeug": werkzeug,
                    "werkzeug.exceptions": werkzeug.exceptions, "osmnx": osmnx})


class Line:
    """Road shape, like a shapely LineString: .coords is [(lon, lat), ...]."""
    __slots__ = ("coords",)

    def __init__(self, flat):
        self.coords = list(zip(flat[0::2], flat[1::2]))


class _Nodes:
    def __init__(self, g):
        self.g = g

    def __iter__(self):
        return iter(self.g.ids)

    def __call__(self, data=False):
        if not data:
            return iter(self)
        return ((n, {"y": y, "x": x}) for n, y, x in zip(self.g.ids, self.g.lat, self.g.lon))


class MiniGraph:
    """Just the parts of a networkx MultiDiGraph that app.City reads."""

    def __init__(self, m):
        self.ids, self.lat, self.lon = m["ids"], m["lat"], m["lon"]
        self.nodes = _Nodes(self)
        self._edges = []
        self._between = {}
        for u, v, length, tt, geom in m["edges"]:
            u, v = self.ids[u], self.ids[v]
            d = {"length": length, "travel_time": tt}
            if geom:
                d["geometry"] = Line(geom)
            self._edges.append((u, v, d))
            pair = self._between.setdefault((u, v), {})
            pair[len(pair)] = d

    def __len__(self):
        return len(self.lat)

    def edges(self, data=False):
        return iter(self._edges) if data else ((u, v) for u, v, _ in self._edges)

    def get_edge_data(self, u, v):
        return self._between.get((u, v))

    def number_of_edges(self):
        return len(self._edges)


# ---------------------------------------------------------------- start
import app  # noqa: E402  (needs the stand-ins above)


def load(map_json):
    m = json.loads(map_json)
    app.status("Building the graph…")
    app._city = app.City(MiniGraph(m), m["landmarks"])
    app.status("Ready")
    return len(app._city.pos)


ROUTES = {"/api/info": app.api_info, "/api/roads": app.api_roads, "/api/route": app.api_route,
          "/api/benchmark": app.api_benchmark, "/api/meet": app.api_meet}


def handle(path, body_json):
    """One page request -> (status code, JSON text), like the Flask server would answer."""
    request.body = json.loads(body_json) if body_json else None
    try:
        out = ROUTES[path]()
        code = 200
        if isinstance(out, tuple):
            out, code = out
    except Exception as exc:
        out, code = {"error": str(exc)}, 500
    return code, json.dumps(out, separators=(",", ":"))
