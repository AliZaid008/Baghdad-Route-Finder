"""Turn a saved map (maps/*.graphml) into the small JSON file the browser version loads.

    python web/export_map.py                     # central_baghdad_6000m, the map app.py uses
    python web/export_map.py central_baghdad_4000m

Keeps only what app.py needs: each intersection's position and each road's length,
travel time and shape. Like app.py, it keeps only the strongly connected part of the
graph, so every intersection can reach every other one.
"""
import json
import os
import sys
import xml.etree.ElementTree as ET

import networkx as nx

HERE = os.path.dirname(os.path.abspath(__file__))
MAPS = os.path.join(HERE, "..", "maps")
name = sys.argv[1] if len(sys.argv) > 1 else "central_baghdad_6000m"

NS = "{http://graphml.graphdrawing.org/xmlns}"
root = ET.parse(os.path.join(MAPS, name + ".graphml")).getroot()
keys = {k.get("id"): k.get("attr.name") for k in root.iter(NS + "key")}


def attrs(el):
    return {keys[d.get("key")]: d.text for d in el.findall(NS + "data")}


nodes, edges = {}, []
for el in root.iter(NS + "node"):
    a = attrs(el)
    nodes[el.get("id")] = (float(a["y"]), float(a["x"]))
for el in root.iter(NS + "edge"):
    a = attrs(el)
    geom = None
    if a.get("geometry"):     # "LINESTRING (lon lat, lon lat, ...)"
        pts = a["geometry"][a["geometry"].index("(") + 1:-1].split(",")
        geom = [round(float(c), 6) for p in pts for c in p.split()]
    edges.append((el.get("source"), el.get("target"), float(a.get("length", 0)),
                  float(a.get("travel_time", 0)), geom))

# largest strongly connected component, same as ox.truncate.largest_component(G, strongly=True)
g = nx.DiGraph()
g.add_nodes_from(nodes)
g.add_edges_from((u, v) for u, v, *_ in edges)
keep = max(nx.strongly_connected_components(g), key=len)

# Same order as networkx keeps them (nodes as in the file, each node's roads grouped by
# neighbour), so the algorithms break ties exactly as they do in app.py.
ids = [n for n in nodes if n in keep]
index = {n: i for i, n in enumerate(ids)}
grouped = {n: {} for n in ids}
for u, v, *rest in edges:
    if u in keep and v in keep:
        grouped[u].setdefault(v, []).append(rest)
out = {
    "name": name,
    "ids": [int(n) for n in ids],          # OpenStreetMap ids
    "lat": [round(nodes[n][0], 7) for n in ids],
    "lon": [round(nodes[n][1], 7) for n in ids],
    # [from, to, length m, travel time s, shape as flat [lon, lat, lon, lat, ...] or 0]
    # from/to are positions in "ids"
    "edges": [[index[u], index[v], length, tt, geom or 0]
              for u in ids for v, roads in grouped[u].items() for length, tt, geom in roads],
}
with open(os.path.join(MAPS, name + "_landmarks.json"), encoding="utf-8") as f:
    out["landmarks"] = json.load(f)

path = os.path.join(HERE, name + ".json")
with open(path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
print(f"{path}: {len(ids)} intersections, {len(out['edges'])} roads, "
      f"{os.path.getsize(path) / 1e6:.1f} MB")
