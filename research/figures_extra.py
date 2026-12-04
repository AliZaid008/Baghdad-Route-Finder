"""figures_extra.py - Figure 1 (architecture) and Figure 3 (road closure example)."""
import os, random
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from algos import INF, astar, route_cost
from graphs import heuristic, load_full, network

F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")

# ---------------- Figure 1
fig, ax = plt.subplots(figsize=(7.2, 2.6)); ax.axis("off"); ax.set_xlim(0, 100); ax.set_ylim(0, 36)
boxes = [(1, 20, "OpenStreetMap\nsnapshot (OSMnx)"), (18, 20, "Graph construction\nG=(V,E), w=l/v"),
         (35, 20, "Update simulator\nclosures / congestion"), (52, 20, "Adaptive selector\nreuse test, tau rule"),
         (69, 20, "Routing engine\nDijkstra, Bi-Dij, A*,\nLPA*, BF, BFS, DFS"), (86, 20, "Route + metrics")]
for x, y, t in boxes:
    ax.add_patch(FancyBboxPatch((x, y), 13, 12, boxstyle="round,pad=0.4", fc="#e7f1ec", ec="#0b6b4f", lw=1.2))
    ax.text(x + 6.5, y + 6, t, ha="center", va="center", fontsize=5.9)
for (x1, _, _), (x2, _, _) in zip(boxes, boxes[1:]):
    ax.annotate("", (x2 - .5, 26), (x1 + 13.5, 26), arrowprops=dict(arrowstyle="->", color="#333"))
for x, t in [(40, "Flask API + Leaflet map\n(routes, algorithm choice, comparison)"),
             (70, "Benchmark logger\n(CSV: latency, memory, cost, gap)")]:
    ax.add_patch(FancyBboxPatch((x, 2), 26, 10, boxstyle="round,pad=0.4", fc="#f4f4f5", ec="#52525b", lw=1))
    ax.text(x + 13, 7, t, ha="center", va="center", fontsize=6.6)
ax.annotate("", (53, 12.8), (75.5, 19.5), arrowprops=dict(arrowstyle="->", color="#333"))
ax.annotate("", (83, 12.8), (78, 19.5), arrowprops=dict(arrowstyle="->", color="#333"))
fig.tight_layout(); fig.savefig(os.path.join(F, "fig1_architecture.png"), dpi=220); plt.close(fig)

# ---------------- Figure 3: closure on the route and the recalculated route
G = load_full(); net = network(G, 6000, "travel_time"); h = heuristic(net, "travel_time")
succ, pred, c = net["succ"], net["pred"], net["coords"]
rng = random.Random(7)
nodes = sorted(succ)
while True:
    s, t = rng.choice(nodes), rng.choice(nodes)
    p0, c0, _ = astar(succ, pred, s, t, h)
    if p0 and 120 < len(p0) < 200:
        break
on_route = list(zip(p0, p0[1:]))
closed = [on_route[len(on_route) // 2 + k] for k in (-1, 0, 1)]
s2 = {u: dict(e) for u, e in succ.items()}; p2_ = {v: dict(e) for v, e in pred.items()}
for u, v in closed:
    del s2[u][v]; del p2_[v][u]
p1, c1, _ = astar(s2, p2_, s, t, h)
fig, ax = plt.subplots(figsize=(6.2, 5.4))
ys = [c[n][0] for n in p0 + p1]; xs = [c[n][1] for n in p0 + p1]
pad = .012
x0, x1, y0, y1 = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
for u in succ:
    for v in succ[u]:
        a, b = c[u], c[v]
        if x0 < a[1] < x1 and y0 < a[0] < y1:
            ax.plot([a[1], b[1]], [a[0], b[0]], color="#d4d4d8", lw=.45, zorder=1)
ax.plot([c[n][1] for n in p0], [c[n][0] for n in p0], color="#1f4e9c", lw=2.4, label=f"Original route ({c0/60:.1f} min)", zorder=3)
ax.plot([c[n][1] for n in p1], [c[n][0] for n in p1], color="#c2410c", lw=2.0, ls="--", label=f"Recalculated route ({c1/60:.1f} min)", zorder=4)
for u, v in closed:
    ax.plot([c[u][1], c[v][1]], [c[u][0], c[v][0]], color="#dc2626", lw=5, zorder=5)
ax.scatter([c[closed[1][0]][1]], [c[closed[1][0]][0]], marker="X", s=120, color="#dc2626", zorder=6, label="Closed road segments")
ax.scatter([c[s][1], c[t][1]], [c[s][0], c[t][0]], s=60, color=["#ca8a04", "#be185d"], zorder=7)
ax.text(c[s][1], c[s][0], "  A", fontsize=10, weight="bold"); ax.text(c[t][1], c[t][0], "  B", fontsize=10, weight="bold")
ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect(1 / 0.836)
ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude"); ax.legend(fontsize=7.5, frameon=True, loc="upper left")
ax.set_title("Road closure on the current route and A* re-routing (Baghdad 6 km network)", fontsize=9)
ax.text(0.99, 0.01, "Road data (c) OpenStreetMap contributors, ODbL", transform=ax.transAxes, ha="right", fontsize=6, color="#555")
fig.tight_layout(); fig.savefig(os.path.join(F, "fig3_closure_reroute.png"), dpi=200); plt.close(fig)
print("fig3", s, t, round(c0, 1), round(c1, 1), len(p0), len(p1))
