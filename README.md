# Baghdad Route Finder

Find the fastest way across Baghdad on its real streets, and watch five graph algorithms race to find it.

**Live site:** https://alizaid008.github.io/Baghdad-Route-Finder/

A web app built on the real OpenStreetMap road network of central Baghdad (about 12 × 12 km), made for the Data Structures course at the College of Artificial Intelligence, University of Baghdad. Every algorithm is written by hand in Python, and every route runs on real junctions and one-way streets.

![Route from Yarmouk Emergency Hospital to Saint Raphael Hospital, found by Bidirectional Dijkstra](docs/route.png)

## How the live site works

GitHub Pages cannot run a Python server, so the live site runs the same `app.py` and
`pathfinder.py` inside the browser with [Pyodide](https://pyodide.org) (Python compiled to
WebAssembly). The map is loaded from `web/central_baghdad_6000m.json`, a compact copy of the
saved OpenStreetMap graph made by `web/export_map.py`. The answers are the same as the local
server's, road for road. The first visit takes a few seconds while Python loads.

## What it does

- **Route A to B:** pick two places by clicking the map or searching 177 hospitals and clinics, 85 police stations and 448 schools. Watch the chosen algorithm search the streets, then a car drives the route.
- **Compare all 5:** real running time, memory, roads explored and route length for every algorithm, side by side.
- **Meet up:** 2 to 5 friends across the city. It finds the fairest meeting point (the longest trip kept as short as possible) or the one with the least total travel.
- **Made for Baghdad:** Arabic and English, district shortcuts (Al-Mansour, Al-Karrada, Al-Jadriya), street map or satellite, and a cinematic intro through the city.

![Comparing all five algorithms on the same trip](docs/compare.png)

## The graph

| | |
|---|---|
| Junctions (nodes) | 14,539 |
| Road segments (directed edges) | 37,358 |
| Landmarks | 710 hospitals and clinics, schools and police stations |
| Weights | travel time or length; one-way streets respected |

Only the strongly connected part of the map is kept, so every junction can reach every other one. The graph is an adjacency list: `node -> [(neighbour, weight), ...]`.

## The 5 algorithms

| Algorithm | Data structure | Shortest route? | Complexity |
|---|---|---|---|
| Bidirectional Dijkstra | 2 min-heaps | Yes, and checks the fewest roads | O((V+E) log V) |
| Dijkstra | min-heap | Yes (weights ≥ 0) | O((V+E) log V) |
| Bellman-Ford | loops over all edges | Yes, also with negative weights | O(V·E) |
| BFS | queue | Fewest roads, not shortest km or time | O(V+E) |
| DFS | stack | No, usually a long detour | O(V+E) |

If any weight is negative, Dijkstra is automatically replaced by Bellman-Ford.

## Run it

Needs Python 3.10 or newer.

```
cd baghdad_route_finder
pip install -r requirements.txt
python app.py
```

The browser opens `http://localhost:5000` by itself. The `maps` folder already holds the saved map of Baghdad, so it starts in seconds. Keep the terminal open while you use it.

## The research

The `research` folder holds a full study built on the same data: **Reuse-First Re-Routing on a Real Urban Road Network** ([report](research/Research_Report_Baghdad_Routing.docx)).

When a road closes, a navigation system usually searches again from scratch. The study tests a simple policy first: check, in constant time per changed road, whether the closure can affect the current route at all, and search again only if it can.

- Bidirectional Dijkstra was the fastest exact solver: median **2.64 ms** against 5.11 ms for Dijkstra (1,000 queries on a 10,556-junction network).
- Over sequences of 10 road closures, the reuse-first policy took a median **5.61 ms** in total, against 23.64 ms for recomputing every time and 59.64 ms for Lifelong Planning A*.
- Every exact method returned the optimal route in every reachable case.

![A road closure on the current route and the re-planned route](docs/closure.png)

`research/run_experiments.py` reproduces every table and figure; raw logs are in `research/results`.

## Files

| Path | What it is |
|---|---|
| `baghdad_route_finder/app.py` | Backend (Flask): loads the map, builds the graph, runs the algorithms |
| `baghdad_route_finder/pathfinder.py` | The algorithms, written by hand, plus the benchmark and meeting-point logic |
| `baghdad_route_finder/index.html` | Frontend (Leaflet): the map, animations, intro and controls |
| `baghdad_route_finder/maps/` | Saved road graphs and landmarks for central Baghdad and three districts |
| `research/` | Experiment code, results, figures and the report |

## Credits

Built by **Ali Hamandi** (Ali Zaid Mohammed Ali), College of Artificial Intelligence, University of Baghdad, 2026.

Map data © OpenStreetMap contributors, available under the Open Database License (ODbL).
