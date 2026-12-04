# Baghdad Route Finder

Data Structures project (Week 8: Graph, BFS, DFS, Dijkstra).
A web app on the real road network of Central Baghdad (about 12 × 12 km).

## Run it

```
pip install -r requirements.txt
python app.py
```
Or use it online without installing anything: https://alizaid008.github.io/Baghdad-Route-Finder/
(the same Python code, running in the browser; see `web/`).

Keep the terminal open. The browser opens `http://localhost:5000` by itself
(open it in Edge or Chrome if it doesn't).
The **first run downloads the map** (a few minutes) into the `maps` folder.
After that it starts in seconds. Don't delete the `maps` folder.

## Files

| File | What it is |
|---|---|
| `app.py` | **Backend** (Python + Flask). Loads the map, turns the roads into our graph, runs the algorithms, sends results to the page. |
| `pathfinder.py` | **Our algorithms**, written by hand: Bidirectional Dijkstra, Dijkstra, Bellman-Ford, BFS, DFS, the benchmark, and the meeting-point algorithms. |
| `index.html` | **Frontend** (HTML + CSS + JavaScript). The map, the animations, the cinematic intro and the controls. |
| `maps/` | Created on the first run: the saved map of Baghdad. |

## Features

- **Route A to B:** pick two places (click the map, or search hospitals, schools and police stations) and watch the
  chosen algorithm search the real streets, then the route is drawn and a car drives it.
- **Compare all 5:** real running time, memory, roads explored and route length for every algorithm.
- **Meet up:** 2 to 5 friends; finds the fairest meeting point (minimax) or the one with the least total travel (min-sum).
- Fastest time / shortest distance, Arabic / English, cinematic intro and route scenes.

## The graph

Every junction is a **node** and every street is an **edge**, weighted by travel time or length.
One-way streets are **directed** edges. The graph is an **adjacency list**: `node -> [(neighbour, weight), ...]`.
Only the strongly connected part of the map is kept, so every junction can reach every other one.

## The 5 algorithms

| Algorithm | Data structure | Shortest route? | Complexity |
|---|---|---|---|
| Bidirectional Dijkstra | 2 min-heaps | Yes, checks the fewest roads | O((V+E) log V) |
| Dijkstra | min-heap | Yes (weights ≥ 0) | O((V+E) log V) |
| Bellman-Ford | loops over all edges | Yes, also with negative weights | O(V·E) |
| BFS | queue | Fewest roads, not shortest km/time | O(V+E) |
| DFS | stack | No, usually a long detour | O(V+E) |

If any weight is negative, Dijkstra is automatically replaced by Bellman-Ford.

## Meet up

1. One full Dijkstra from each friend: the distance to every junction.
2. Multi-source Dijkstra: all friends in one priority queue; the city splits into territories.
3. The meeting point is the junction with the smallest **longest** trip (fairest) or the smallest **total** (efficient).
