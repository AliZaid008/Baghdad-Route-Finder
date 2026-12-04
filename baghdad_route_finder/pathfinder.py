"""
pathfinder.py  -  Our path-finding algorithms (written by hand, no graph library)
    Bidirectional Dijkstra (main one), Dijkstra, Bellman-Ford, BFS, DFS
    + benchmark() to compare them (time, memory, route distance)

Idea
----
Normal Dijkstra grows ONE "circle" of explored roads around the start point A
until it reaches B.
Bidirectional Dijkstra grows TWO circles at the same time:
    * a FORWARD search that starts at A
    * a BACKWARD search that starts at B (it walks roads in reverse,
      so one-way streets are respected)
When the two searches touch each other, we know the shortest path
goes through the place where they met. Two small circles explore
far fewer roads than one big circle, so it is faster.

Data structures used
--------------------
* Graph      -> adjacency list: dict  node -> list of (neighbour, weight)
* dist       -> dict  node -> best known cost from the search's start
* parent     -> dict  node -> previous node (used to rebuild the path)
* visited    -> set of nodes whose shortest cost is final
* frontier   -> min-heap (priority queue, Python's heapq) of (cost, node)

The search is written as a *generator*: every time it looks at a road it
"yields" an event, so the GUI can draw an arrow for that road and show
the search spreading step by step.

Events produced
---------------
("explore", side, u, v)   side is "A" or "B"; an arrow is drawn along road u->v
                          (for side "B" the arrow points away from B, i.e. v<-u
                          in real driving direction)
("meet", node)            the two searches touched at this node
("done", path, cost)      final shortest path (list of nodes) and its cost
("no_path",)              A and B are not connected
"""

import heapq


def reverse_graph(graph):
    """Build the reversed adjacency list (every road u->v becomes v->u).
    The backward search from B needs this so that it follows one-way
    streets correctly."""
    rev = {node: [] for node in graph}
    for u, edges in graph.items():
        for v, w in edges:
            rev.setdefault(v, []).append((u, w))
    return rev


def build_path(meet, parent_a, parent_b):
    """Join the two half-paths:  A ... meet  +  meet ... B"""
    left = []
    node = meet
    while node is not None:          # walk back from meet to A
        left.append(node)
        node = parent_a[node]
    left.reverse()

    right = []
    node = parent_b[meet]
    while node is not None:          # walk from meet forward to B
        right.append(node)
        node = parent_b[node]
    return left + right


def bidirectional_dijkstra(graph, start, goal, reverse=None):
    """Generator. Yields drawing events (see top of file).

    graph   : dict node -> list of (neighbour, weight)   (forward roads)
    reverse : optional pre-computed reverse_graph(graph)
    """
    if start == goal:
        yield ("done", [start], 0.0)
        return

    if reverse is None:
        reverse = reverse_graph(graph)

    # Everything is stored twice: index "A" = forward search, "B" = backward
    adj = {"A": graph, "B": reverse}
    dist = {"A": {start: 0.0}, "B": {goal: 0.0}}
    parent = {"A": {start: None}, "B": {goal: None}}
    visited = {"A": set(), "B": set()}
    heap = {"A": [(0.0, start)], "B": [(0.0, goal)]}

    best_cost = float("inf")   # cost of the best complete path found so far
    meet_node = None           # node where that best path joins the two halves

    while heap["A"] and heap["B"]:
        # Stopping rule: once (smallest cost waiting on A side) +
        # (smallest cost waiting on B side) is not smaller than the best
        # path we already have, no better path can exist.
        if heap["A"][0][0] + heap["B"][0][0] >= best_cost:
            break

        # Expand the side whose frontier is smaller -> both circles
        # grow at roughly the same speed, which looks like two waves.
        side = "A" if heap["A"][0][0] <= heap["B"][0][0] else "B"
        other = "B" if side == "A" else "A"

        cost_u, u = heapq.heappop(heap[side])
        if u in visited[side]:
            continue                  # old, outdated heap entry -> skip
        visited[side].add(u)

        for v, w in adj[side].get(u, []):
            new_cost = cost_u + w

            # ordinary Dijkstra relaxation
            if new_cost < dist[side].get(v, float("inf")):
                dist[side][v] = new_cost
                parent[side][v] = u
                heapq.heappush(heap[side], (new_cost, v))
                yield ("explore", side, u, v)

            # Has the OTHER search already reached v?  Then A..v..B is a
            # complete path. Keep it if it is the best one so far.
            if v in dist[other]:
                total = dist[side][v] + dist[other][v]
                if total < best_cost:
                    best_cost = total
                    meet_node = v
                    yield ("meet", v)

    if meet_node is None:
        yield ("no_path",)
        return

    path = build_path(meet_node, parent["A"], parent["B"])
    yield ("done", path, best_cost)


# ======================================================================
#  Other algorithms the user can choose (same event format, side is "A")
# ======================================================================
from collections import deque
import time
import tracemalloc


def _rebuild(parent, goal):
    path, node = [], goal
    while node is not None:
        path.append(node)
        node = parent[node]
    return path[::-1]


def path_cost(graph, path):
    """Total weight of a path (uses the cheapest road between each pair)."""
    total = 0.0
    for u, v in zip(path, path[1:]):
        total += min(w for x, w in graph[u] if x == v)
    return total


def dijkstra(graph, start, goal, reverse=None):
    """Normal (one-direction) Dijkstra with a min-heap.
    Works when all weights are >= 0. Always finds the shortest path."""
    dist = {start: 0.0}
    parent = {start: None}
    heap = [(0.0, start)]
    visited = set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in visited:
            continue
        visited.add(u)
        if u == goal:                       # goal taken from heap -> final
            yield ("done", _rebuild(parent, goal), d)
            return
        for v, w in graph.get(u, []):
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                parent[v] = u
                heapq.heappush(heap, (nd, v))
                yield ("explore", "A", u, v)
    yield ("no_path",)


def bellman_ford(graph, start, goal, reverse=None):
    """Bellman-Ford: relax EVERY road again and again (at most V-1 rounds).
    Slower than Dijkstra, O(V*E), but it also works with NEGATIVE weights
    and can detect a negative cycle. We stop early when a whole round
    changes nothing."""
    nodes = set(graph)
    for edges in graph.values():
        for v, _ in edges:
            nodes.add(v)
    dist = {start: 0.0}
    parent = {start: None}
    for _round in range(len(nodes) - 1):
        changed = False
        for u, edges in graph.items():
            if u not in dist:
                continue
            for v, w in edges:
                if dist[u] + w < dist.get(v, float("inf")):
                    dist[v] = dist[u] + w
                    parent[v] = u
                    changed = True
                    yield ("explore", "A", u, v)
        if not changed:
            break
    else:
        # one more round: if something still improves -> negative cycle
        for u, edges in graph.items():
            if u in dist and any(dist[u] + w < dist.get(v, float("inf")) for v, w in edges):
                yield ("negative_cycle",)
                return
    if goal not in dist:
        yield ("no_path",)
        return
    yield ("done", _rebuild(parent, goal), dist[goal])


def bfs(graph, start, goal, reverse=None):
    """Breadth-First Search with a queue. Finds the path with the FEWEST
    roads, ignoring their length -> not always the shortest in km."""
    parent = {start: None}
    queue = deque([start])
    while queue:
        u = queue.popleft()
        if u == goal:
            path = _rebuild(parent, goal)
            yield ("done", path, path_cost(graph, path))
            return
        for v, _w in graph.get(u, []):
            if v not in parent:
                parent[v] = u
                queue.append(v)
                yield ("explore", "A", u, v)
    yield ("no_path",)


def dfs(graph, start, goal, reverse=None):
    """Depth-First Search with a stack. Goes as deep as possible first.
    It finds A path, but usually NOT the shortest one - useful to show
    why we need Dijkstra."""
    parent = {}
    stack = [(start, None)]
    while stack:
        u, p = stack.pop()
        if u in parent:
            continue
        parent[u] = p
        if p is not None:
            yield ("explore", "A", p, u)
        if u == goal:
            path = _rebuild(parent, goal)
            yield ("done", path, path_cost(graph, path))
            return
        for v, _w in reversed(graph.get(u, [])):
            if v not in parent:
                stack.append((v, u))
    yield ("no_path",)


# name shown to the user -> function
ALGORITHMS = {
    "Bidirectional Dijkstra": bidirectional_dijkstra,
    "Dijkstra": dijkstra,
    "Bellman-Ford": bellman_ford,
    "BFS": bfs,
    "DFS": dfs,
}


def find_route(graph, start, goal, reverse=None, algorithm="Dijkstra"):
    """Run an algorithm silently and return (path, cost, roads_explored).
    If Dijkstra cannot be used (a negative weight exists) we automatically
    fall back to Bellman-Ford, as the assignment asks."""
    if algorithm in ("Dijkstra", "Bidirectional Dijkstra") and \
            any(w < 0 for edges in graph.values() for _, w in edges):
        algorithm = "Bellman-Ford"
    path, cost, explored = None, float("inf"), 0
    for event in ALGORITHMS[algorithm](graph, start, goal, reverse):
        if event[0] == "explore":
            explored += 1
        elif event[0] == "done":
            path, cost = event[1], event[2]
    return path, cost, explored


def benchmark(graph, start, goal, reverse=None, repeats=3):
    """Run every algorithm on the same A and B and measure:
       time_ms   - real running time (best of `repeats` runs)
       memory_kb - peak extra memory used while running (tracemalloc)
       cost      - total weight of the route it returned
       explored  - how many roads it looked at
       path      - the route itself
    """
    if reverse is None:
        reverse = reverse_graph(graph)
    results = []
    for name in ALGORITHMS:
        best_time = float("inf")
        for _ in range(repeats):
            t0 = time.perf_counter()
            path, cost, explored = find_route(graph, start, goal, reverse, name)
            took = time.perf_counter() - t0
            best_time = min(best_time, took)
            if took > 0.5:          # slow algorithm on a big map: one run is enough
                break

        tracemalloc.start()
        find_route(graph, start, goal, reverse, name)
        _current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        results.append({
            "name": name,
            "time_ms": best_time * 1000,
            "memory_kb": peak / 1024,
            "cost": cost,
            "explored": explored,
            "path": path,
        })
    return results


def shortest_path(graph, start, goal):
    """Run the search without animation and return (path, cost).
    Handy for testing."""
    result = (None, float("inf"))
    for event in bidirectional_dijkstra(graph, start, goal):
        if event[0] == "done":
            result = (event[1], event[2])
    return result


def plain_dijkstra(graph, start, goal):
    """Ordinary one-directional Dijkstra, only used to double-check that the
    bidirectional version gives the same answer."""
    dist = {start: 0.0}
    parent = {start: None}
    heap = [(0.0, start)]
    done = set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        if u == goal:
            break
        for v, w in graph.get(u, []):
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                parent[v] = u
                heapq.heappush(heap, (nd, v))
    if goal not in dist:
        return None, float("inf")
    path, node = [], goal
    while node is not None:
        path.append(node)
        node = parent[node]
    return path[::-1], dist[goal]


# ======================================================================
#  Meeting point: "where should N friends meet?"
# ======================================================================
def dijkstra_all(graph, start):
    """Single-source Dijkstra over the WHOLE graph (no target).
    Returns (dist, parent, order) where order lists the roads (u, v) in the
    order they were relaxed, for drawing the flood."""
    dist = {start: 0.0}
    parent = {start: None}
    heap = [(0.0, start)]
    done = set()
    order = []
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        for v, w in graph.get(u, []):
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                parent[v] = u
                heapq.heappush(heap, (nd, v))
                order.append((u, v))
    return dist, parent, order


def multi_source_dijkstra(graph, sources):
    """ONE Dijkstra started from ALL friends at once ("all at once").
    The heap holds (cost, node, friend). Every node is claimed by the friend
    who reaches it first, so the city splits into territories (a Voronoi
    diagram on the graph). Returns (owner, order) where order is the list of
    (friend, u, v) roads in the order they were claimed."""
    dist, owner = {}, {}
    heap = []
    for i, s in enumerate(sources):
        if s not in dist:
            dist[s] = 0.0
            owner[s] = i
            heap.append((0.0, s, i))
    heapq.heapify(heap)
    done = set()
    order = []
    while heap:
        d, u, i = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        for v, w in graph.get(u, []):
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                owner[v] = i
                heapq.heappush(heap, (nd, v, i))
                order.append((i, u, v))
    return owner, order


def best_meeting_point(dists, objective="fair"):
    """dists[i][node] = cost for friend i to reach node.
    objective "fair"  -> minimise the LONGEST trip   (minimax)
    objective "total" -> minimise the SUM of trips   (least total travel)
    Only nodes that every friend can reach are candidates."""
    common = set(dists[0])
    for d in dists[1:]:
        common &= set(d)
    best, best_score = None, float("inf")
    for node in common:
        trips = [d[node] for d in dists]
        score = max(trips) if objective == "fair" else sum(trips)
        if score < best_score:
            best, best_score = node, score
    return best, best_score


def path_from_parent(parent, goal):
    if goal not in parent:
        return None
    path, node = [], goal
    while node is not None:
        path.append(node)
        node = parent[node]
    return path[::-1]
