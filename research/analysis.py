"""
analysis.py - turns the raw CSV logs into every table, statistic and figure of
the report.  Writes results/summary.json and figures/*.png.
"""
import json, os, random
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "results"); FIGDIR = os.path.join(HERE, "figures")
os.makedirs(FIGDIR, exist_ok=True)
meta = json.load(open(os.path.join(R, "run_metadata.json")))
S = {"meta": meta}
rng = np.random.default_rng(2026)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})
COL = {"Dijkstra": "#1f4e9c", "Bidirectional Dijkstra": "#0b6b4f", "A*": "#c2410c",
       "Bellman-Ford": "#d97706", "BFS": "#7c3aed", "DFS": "#be123c"}


def boot_ci(x, fn=np.median, n=5000):
    x = np.asarray(x)
    idx = rng.integers(0, len(x), (n, len(x)))
    b = fn(x[idx], axis=1)
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def q(x, p):
    return float(np.percentile(x, p))


def rank_biserial(d):
    d = np.asarray(d); d = d[d != 0]
    r = stats.rankdata(np.abs(d))
    return float((r[d > 0].sum() - r[d < 0].sum()) / r.sum())


# ===================================================== static
st = pd.read_csv(os.path.join(R, "static_raw.csv"))
mem = pd.read_csv(os.path.join(R, "memory_raw.csv"))
per_q = (st.groupby(["graph", "algorithm", "query_id"])
           .agg(lat=("latency_ms", "median"), cost=("cost_s", "first"), ref=("reference_cost_s", "first"),
                gap=("gap_pct", "first"), valid=("valid_route", "first"), hops=("hops", "first"),
                dist=("distance_m", "first"), exp=("expanded", "first"), nodes=("nodes", "first"),
                edges=("edges", "first"), timeout=("timeout", "max"), straight=("straight_m", "first"))
           .reset_index())
graphs = ["Baghdad-2km", "Baghdad-4km", "Baghdad-6km"]
order = ["Dijkstra", "Bidirectional Dijkstra", "A*", "Bellman-Ford", "BFS", "DFS"]
S["static"] = {}
for g in graphs:
    S["static"][g] = {}
    for a in order:
        d = per_q[(per_q.graph == g) & (per_q.algorithm == a)]
        m = mem[(mem.graph == g) & (mem.algorithm == a)].peak_memory_MB
        ok = d[d.timeout == 0]
        S["static"][g][a] = dict(
            n=int(len(d)), median_ms=float(ok.lat.median()), p25=q(ok.lat, 25), p75=q(ok.lat, 75),
            p95_ms=q(ok.lat, 95), ci=boot_ci(ok.lat), mean_ms=float(ok.lat.mean()), sd_ms=float(ok.lat.std()),
            peak_mb=float(m.median()), peak_mb_n=int(len(m)), gap_mean=float(ok.gap.mean()),
            gap_median=float(ok.gap.median()), gap_max=float(ok.gap.max()),
            valid_pct=float(100 * d.valid.mean()), timeouts=int(d.timeout.sum()),
            exp_median=float(ok.exp.median()), hops_median=float(ok.hops.median()),
            dist_median=float(ok.dist.median()), reachable_pct=float(100 * (d.valid == 1).mean()),
            nodes=int(d.nodes.iloc[0]), edges=int(d.edges.iloc[0]))
S["trip"] = {g: dict(median_straight_m=float(per_q[(per_q.graph == g) & (per_q.algorithm == "Dijkstra")].straight.median()),
                     median_route_m=float(per_q[(per_q.graph == g) & (per_q.algorithm == "Dijkstra")].dist.median()),
                     median_time_s=float(per_q[(per_q.graph == g) & (per_q.algorithm == "Dijkstra")].ref.median()))
             for g in graphs}

# trip-length strata (6 km)
d6 = per_q[per_q.graph == "Baghdad-6km"]
base = d6[d6.algorithm == "Dijkstra"].set_index("query_id")
terc = pd.qcut(base.straight, 3, labels=["short", "medium", "long"])
S["strata"] = {}
for a in ["Dijkstra", "Bidirectional Dijkstra", "A*"]:
    x = d6[d6.algorithm == a].set_index("query_id").lat
    S["strata"][a] = {str(k): float(x[terc == k].median()) for k in ["short", "medium", "long"]}
S["strata_bounds_m"] = [float(base.straight.quantile(1 / 3)), float(base.straight.quantile(2 / 3))]

# ===================================================== dynamic
dy = pd.read_csv(os.path.join(R, "dynamic_raw.csv"))
dy["key"] = dy.scenario + "-" + dy.level.astype(str)
SOLVERS = {"Dijkstra": "Dijkstra (recompute)", "Bidirectional": "Bidirectional (recompute)",
           "A*": "A* (recompute)", "LPA*": "LPA* (incremental)"}
idx = ["phase", "key", "query_id", "repeat"]
W = dy[dy.method != "Reuse check"].pivot_table(index=idx, columns="method", values="latency_ms")
V = dy[dy.method != "Reuse check"].pivot_table(index=idx, columns="method", values="valid_route").reindex(W.index)
Gp = dy[dy.method != "Reuse check"].pivot_table(index=idx, columns="method", values="gap_pct").reindex(W.index)
rc = dy[dy.method == "Reuse check"].set_index(idx)
info = dy[dy.method == "A* (recompute)"].set_index(idx)[["changed_fraction", "changed_on_route", "reachable",
                                                        "lpa_init_ms", "changed_edges"]]
reuse = (rc.decision == "reuse")
sel = rc.latency_ms


def composite(rule):
    """rule(frac) -> solver name.  Latency = reuse-check time, plus the measured
    time of the chosen solver on the same query and repetition when the check fails."""
    frac = info.changed_fraction
    cols = frac.map(lambda f: SOLVERS[rule(f)])
    solve_lat = pd.Series([W.at[i, c] for i, c in cols.items()], index=cols.index)
    lat = sel + np.where(reuse, 0.0, solve_lat)
    val = pd.Series([V.at[i, c] for i, c in cols.items()], index=cols.index)
    val = np.where(reuse, rc.valid_route, val)
    gap = pd.Series([Gp.at[i, c] for i, c in cols.items()], index=cols.index)
    gap = np.where(reuse, pd.to_numeric(rc.gap_pct, errors="coerce"), gap)
    return pd.DataFrame(dict(lat=lat, valid=val, gap=gap, reuse=reuse, sel=sel)).join(info)


def per_query(df):
    return df.groupby(["phase", "key", "query_id"]).agg(
        lat=("lat", "median"), valid=("valid", "first"), gap=("gap", "first"), reuse=("reuse", "first"),
        sel=("sel", "median"), reach=("reachable", "first"), frac=("changed_fraction", "first")).reset_index()


def score(rule, phase):
    d = per_query(composite(rule)); d = d[d.phase == phase]
    return float(d.groupby("key").lat.median().sum())


cands = {}
for F in SOLVERS:
    cands[f"reuse + {F}"] = (lambda F: (lambda f: F))(F)
for tau in (0.01, 0.05, 0.10):
    for F in ("A*", "Bidirectional"):
        cands[f"reuse + LPA* if fraction<={tau} else {F}"] = (lambda tau, F: (lambda f: "LPA*" if f <= tau else F))(tau, F)
cal = {name: score(rule, "development") for name, rule in cands.items()}
best = min(cal, key=cal.get)
S["calibration"] = {"sum_of_scenario_medians_ms": cal, "chosen": best,
                    "test_scores": {name: score(rule, "test") for name, rule in cands.items()}}
FALLBACK = best.split("+ ")[1]
prop_all = per_query(composite(cands[best]))
prop = prop_all[prop_all.phase == "test"].copy()
propA = per_query(composite(cands["reuse + A*"])); propA = propA[propA.phase == "test"]

aggq = (dy[dy.method != "Reuse check"].groupby(["phase", "key", "query_id", "method"])
        .agg(lat=("latency_ms", "median"), gap=("gap_pct", "first"), valid=("valid_route", "first"),
             reach=("reachable", "first"), init=("lpa_init_ms", "median"), onr=("changed_on_route", "first"),
             frac=("changed_fraction", "first"), ce=("changed_edges", "first"))
        .reset_index())
test = aggq[aggq.phase == "test"]
methods = list(SOLVERS.values())
keys = ["closure-0.01", "closure-0.05", "closure-0.1", "congestion-1.25", "congestion-1.5", "congestion-2.0"]
PNAME = f"Proposed (reuse + {FALLBACK})"
S["proposed_name"] = PNAME
S["dynamic"] = {}
for k in keys:
    S["dynamic"][k] = {}
    for m in methods:
        d = test[(test.key == k) & (test.method == m)]
        S["dynamic"][k][m] = dict(median_ms=float(d.lat.median()), p95_ms=q(d.lat, 95),
                                  gap_mean=float(pd.to_numeric(d.gap, errors="coerce").mean()),
                                  valid_pct=float(100 * pd.to_numeric(d[d.reach == 1].valid).mean()),
                                  reach_pct=float(100 * d.reach.mean()), n=int(len(d)))
    for nm, dd in ((PNAME, prop), ("Proposed (reuse + A*)", propA)):
        d = dd[dd.key == k]
        S["dynamic"][k][nm] = dict(
            median_ms=float(d.lat.median()), p95_ms=q(d.lat, 95),
            gap_mean=float(pd.to_numeric(d.gap, errors="coerce").mean()),
            valid_pct=float(100 * pd.to_numeric(d[d.reach == 1].valid).mean()),
            reuse_pct=float(100 * d.reuse.mean()), n=int(len(d)))
    tk = test[(test.key == k) & (test.method == "LPA* (incremental)")]
    S["dynamic"][k]["lpa_init_median_ms"] = float(tk.init.median())
    S["dynamic"][k]["changed_edges"] = int(tk.ce.iloc[0])
    S["dynamic"][k]["changed_on_route_pct"] = float(100 * (tk.onr > 0).mean())
    S["dynamic"][k]["reach_pct"] = float(100 * tk.reach.mean())


def summ(lat, sel=None):
    return dict(median_ms=float(np.median(lat)), mean_ms=float(np.mean(lat)), p95_ms=q(lat, 95),
                sel_median_ms=float(np.median(sel)) if sel is not None else 0.0)


A = test.pivot_table(index=["key", "query_id"], columns="method", values="lat")
S["ablation"] = {
    "Full proposed": summ(prop.lat, prop.sel),
    f"Without reuse check (always {FALLBACK})": summ(A[SOLVERS[FALLBACK]]),
    "Reuse check + A* (template variant)": summ(propA.lat, propA.sel),
    "Always recompute (A*)": summ(A["A* (recompute)"]),
    "Always recompute (Dijkstra)": summ(A["Dijkstra (recompute)"]),
    "Always incremental (LPA*)": summ(A["LPA* (incremental)"]),
}
S["ablation_gap"] = dict(proposed_gap_max=float(pd.to_numeric(prop.gap, errors="coerce").max()),
                         proposed_valid=float(100 * pd.to_numeric(prop[prop.reach == 1].valid).mean()),
                         reuse_pct=float(100 * prop.reuse.mean()), n=int(len(prop)))

# ===================================================== statistics (paired, Holm)
tests = []
w6 = per_q[per_q.graph == "Baghdad-6km"].pivot(index="query_id", columns="algorithm", values="lat")
for a, b in [("A*", "Dijkstra"), ("Bidirectional Dijkstra", "Dijkstra"), ("A*", "Bidirectional Dijkstra")]:
    tests.append((f"{a} vs {b} / static latency, 6 km", w6[a].values, w6[b].values))
P = prop.set_index(["key", "query_id"]).lat
for b in [SOLVERS[FALLBACK], "A* (recompute)", "LPA* (incremental)", "Dijkstra (recompute)"]:
    tests.append((f"Proposed vs {b} / re-routing latency", P.values, A.loc[P.index, b].values))
res = []
for name, x, y in tests:
    d = x - y
    wst = stats.wilcoxon(x, y, zero_method="wilcox")
    ratio = np.median(x / y)
    res.append(dict(test=name, n=int(len(d)), median_diff_ms=float(np.median(d)), ci=boot_ci(d),
                    median_ratio=float(ratio), ratio_ci=boot_ci(x / y),
                    speedup_pct=float(100 * (np.median(y) - np.median(x)) / np.median(y)),
                    W=float(wst.statistic), p=float(wst.pvalue), r_rb=rank_biserial(d)))
ps = np.array([r["p"] for r in res]); ordr = np.argsort(ps); m = len(ps); adj = np.empty(m); running = 0
for i, idx in enumerate(ordr):
    running = max(running, min(1.0, (m - i) * ps[idx])); adj[idx] = running
for r, a in zip(res, adj):
    r["p_holm"] = float(a)
S["tests"] = res
# Friedman across the three exact static solvers (blocked by query)
fr = stats.friedmanchisquare(w6["Dijkstra"], w6["Bidirectional Dijkstra"], w6["A*"])
S["friedman_static_6km"] = dict(chi2=float(fr.statistic), p=float(fr.pvalue), n=int(len(w6)))

# ===================================================== sequences
sq = pd.read_csv(os.path.join(R, "sequence_raw.csv"))
tot = sq.groupby(["sequence_id", "method"]).latency_ms.sum().unstack()
S["sequence"] = {m: dict(median_total_ms=float(tot[m].median()), p95_total_ms=q(tot[m], 95))
                 for m in tot.columns}
S["sequence_reuse_pct"] = {m: float(100 * (g.decision == "reuse").mean()) for m, g in sq[sq.method.str.startswith("Proposed")].groupby("method")}
vv = pd.to_numeric(sq.valid_route, errors="coerce")
S["sequence_valid_pct"] = {m: float(100 * vv[sq.method == m].mean()) for m in tot.columns}
gp = sq[sq.reference_cost_s.notna() & sq.cost_s.notna()]
S["sequence_gap_max"] = {m: float((100 * (g.cost_s - g.reference_cost_s) / g.reference_cost_s).max())
                         for m, g in gp.groupby("method")}
S["sequence_n"] = int(tot.shape[0])

json.dump(S, open(os.path.join(R, "summary.json"), "w"), indent=2, default=float)

# ===================================================== figures
def save(fig, name):
    fig.tight_layout(); fig.savefig(os.path.join(FIGDIR, name), dpi=200); plt.close(fig)

# Fig 4 - runtime distributions (6 km)
fig, ax = plt.subplots(figsize=(6.6, 3.4))
algs = ["Dijkstra", "Bidirectional Dijkstra", "A*", "BFS", "DFS", "Bellman-Ford"]
data = [d6[(d6.algorithm == a) & (d6.timeout == 0)].lat.values for a in algs]
bp = ax.boxplot(data, showfliers=False, patch_artist=True, widths=.55)
for patch, a in zip(bp["boxes"], algs):
    patch.set_facecolor(COL[a]); patch.set_alpha(.35); patch.set_edgecolor(COL[a])
for med in bp["medians"]:
    med.set_color("black")
ax.set_yscale("log"); ax.set_ylabel("Latency per query (ms, log scale)")
ax.set_xticks(range(1, 7)); ax.set_xticklabels([f"{a}\n(n={len(x)})" for a, x in zip(algs, data)], fontsize=7.5)
ax.set_title("Baghdad 6 km network: query latency (median of 5 runs per query; whiskers 1.5 IQR)", fontsize=9)
save(fig, "fig4_runtime_boxplot.png")

# Fig 5 - scalability
fig, ax = plt.subplots(figsize=(6.2, 3.4))
for a in ["Dijkstra", "Bidirectional Dijkstra", "A*", "BFS", "DFS", "Bellman-Ford"]:
    xs = [S["static"][g][a]["nodes"] for g in graphs]
    ys = [S["static"][g][a]["median_ms"] for g in graphs]
    lo = [S["static"][g][a]["ci"][0] for g in graphs]; hi = [S["static"][g][a]["ci"][1] for g in graphs]
    ax.errorbar(xs, ys, yerr=[np.subtract(ys, lo), np.subtract(hi, ys)], marker="o", ms=4, capsize=3,
                color=COL[a], label=a, lw=1.4)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("Network size (intersections, log scale)")
ax.set_ylabel("Median latency (ms, log scale)")
ax.set_title("Scalability: median latency with 95% bootstrap CI (2, 4 and 6 km networks)", fontsize=9)
ax.legend(fontsize=7, frameon=False, ncol=2)
save(fig, "fig5_scalability.png")

# Fig 6 - re-routing latency vs changed-edge fraction (closures)
fig, ax = plt.subplots(figsize=(6.2, 3.4))
lv = [0.01, 0.05, 0.10]
mc = {"Dijkstra (recompute)": "#1f4e9c", "Bidirectional (recompute)": "#0b6b4f", "A* (recompute)": "#c2410c",
      "LPA* (incremental)": "#6b7280", PNAME: "#111827"}
for mname, c in mc.items():
    ys, lo, hi = [], [], []
    for l in lv:
        k = f"closure-{l}"
        x = (prop[prop.key == k].lat if mname == PNAME else test[(test.key == k) & (test.method == mname)].lat).values
        ys.append(np.median(x)); a, b = boot_ci(x); lo.append(a); hi.append(b)
    ax.errorbar([100 * l for l in lv], ys, yerr=[np.subtract(ys, lo), np.subtract(hi, ys)], marker="o", ms=4,
                capsize=3, color=c, label=mname, lw=1.6 if "Proposed" in mname else 1.1,
                ls="-" if "Proposed" in mname else "--")
ax.set_yscale("log"); ax.set_xlabel("Closed roads (% of edges)"); ax.set_ylabel("Re-routing latency (ms, log)")
ax.set_xticks([1, 5, 10]); ax.legend(fontsize=7, frameon=False)
ax.set_title("Road closures on the 6 km test network: median re-routing latency, 95% CI", fontsize=9)
save(fig, "fig6_rerouting_vs_fraction.png")

# Fig 7 - optimality gap (static, approximate) and valid-route / reuse rates (dynamic)
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.2))
bins = np.logspace(-1, 5, 50)
for a in ["BFS", "DFS"]:
    g = d6[d6.algorithm == a].gap.values
    axs[0].hist(np.clip(g, 0.1, None), bins=bins, alpha=.55, color=COL[a], label=f"{a} (median {np.median(g):.0f}%)")
axs[0].set_xscale("log")
axs[0].set_xlabel("Travel-time gap vs. optimal (%, log; 0 shown as 0.1)"); axs[0].set_ylabel("Queries")
axs[0].legend(fontsize=7, frameon=False); axs[0].set_title("Static 6 km: BFS/DFS route quality", fontsize=9)
xk = np.arange(len(keys)); wdt = .38
axs[1].bar(xk - wdt / 2, [S["dynamic"][k][PNAME]["reuse_pct"] for k in keys], wdt, color="#111827", label="Route reused (%)")
axs[1].bar(xk + wdt / 2, [S["dynamic"][k][PNAME]["valid_pct"] for k in keys], wdt, color="#0b6b4f", alpha=.7, label="Valid & optimal (%)")
axs[1].set_xticks(xk); axs[1].set_xticklabels(["cl 1%", "cl 5%", "cl 10%", "cg 1.25x", "cg 1.5x", "cg 2x"], fontsize=7)
axs[1].set_ylim(0, 125); axs[1].set_yticks([0, 20, 40, 60, 80, 100]); axs[1].legend(fontsize=7, frameon=False, loc="upper center", ncol=2)
axs[1].set_title("Proposed method by scenario (6 km test)", fontsize=9)
save(fig, "fig7_gap_validity.png")

# Fig 8 - memory and selection overhead
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.2))
for a in ["Dijkstra", "Bidirectional Dijkstra", "A*", "BFS", "DFS", "Bellman-Ford"]:
    axs[0].plot([S["static"][g][a]["nodes"] for g in graphs], [S["static"][g][a]["peak_mb"] for g in graphs],
                marker="o", ms=4, color=COL[a], label=a)
axs[0].set_xscale("log"); axs[0].set_yscale("log"); axs[0].set_xlabel("Intersections (log)")
axs[0].set_ylabel("Median peak allocation (MB, log)"); axs[0].legend(fontsize=6.5, frameon=False)
axs[0].set_title("Peak memory (tracemalloc)", fontsize=9)
sel = prop.sel.values * 1000
axs[1].hist(sel, bins=40, color="#111827", alpha=.7)
axs[1].set_xlabel("Reuse-check time per update (microseconds)"); axs[1].set_ylabel("Updates")
axs[1].set_title(f"Selection overhead (median {np.median(sel):.0f} us)", fontsize=9)
save(fig, "fig8_memory_overhead.png")
print(json.dumps({k: S[k] for k in ["calibration", "ablation", "ablation_gap", "sequence", "sequence_reuse_pct", "sequence_valid_pct", "sequence_gap_max"]}, indent=1, default=float))
for t in S["tests"]: print(t["test"], t["n"], round(t["median_diff_ms"],3), [round(c,3) for c in t["ci"]], round(t["median_ratio"],3), round(t["speedup_pct"],1), t["p_holm"], round(t["r_rb"],3))
