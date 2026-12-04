// build_report.js - writes the research report (.docx). Table numbers are read from results/summary.json.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, Header, Footer,
  AlignmentType, WidthType, ShadingType, BorderStyle, LevelFormat, PageNumber, PageBreak, HeadingLevel,
} = require("docx");

const S = JSON.parse(fs.readFileSync(path.join(__dirname, "results/summary.json")));
const FIG = (n) => fs.readFileSync(path.join(__dirname, "figures", n));
const f = (x, d = 2) => (x === null || x === undefined || Number.isNaN(x)) ? "–" : Number(x).toFixed(d);
const n0 = (x) => Math.round(x).toLocaleString("en-US");
const pfmt = (p) => p < 1e-300 ? "< 1e-300" : (p < 0.001 ? p.toExponential(1).replace("e", "e") : p.toFixed(3));

const FONT = "Calibri";
const W = 9638; // A4 text width at 2 cm margins (DXA)
const GREEN = "0B6B4F";

// ---------- helpers
const runs = (text, o = {}) => {
  // supports **bold** and *italic* inline markers
  const out = [];
  const re = /(\*\*.+?\*\*)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...o }));
    const t = m[0];
    out.push(new TextRun({ text: t.slice(2, -2), bold: true, ...o }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...o }));
  return out;
};
const P = (text, o = {}) => new Paragraph({ children: runs(text, o.run || {}), spacing: { after: 120, line: 276 },
  alignment: o.align || AlignmentType.JUSTIFIED, ...(o.p || {}) });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const bullet = (t) => new Paragraph({ numbering: { reference: "bul", level: 0 }, children: runs(t), spacing: { after: 60 } });
const num = (t, ref = "num") => new Paragraph({ numbering: { reference: ref, level: 0 }, children: runs(t), spacing: { after: 60 } });
const caption = (t) => new Paragraph({ children: runs(t, { size: 18, italics: false }), spacing: { before: 60, after: 200 },
  alignment: AlignmentType.LEFT });
const eq = (t) => new Paragraph({ children: [new TextRun({ text: t, font: "Cambria Math", size: 22 })],
  alignment: AlignmentType.CENTER, spacing: { before: 60, after: 120 } });

const border = { style: BorderStyle.SINGLE, size: 4, color: "BFBFBF" };
const borders = { top: border, bottom: border, left: border, right: border };
function table(head, rows, widths, o = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const cell = (t, i, isHead) => new TableCell({
    borders, width: { size: widths[i], type: WidthType.DXA },
    shading: isHead ? { fill: "E7F1EC", type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 50, bottom: 50, left: 90, right: 90 },
    children: String(t).split("\n").map((line) => new Paragraph({ alignment: AlignmentType.LEFT,
      children: runs(line, { size: 18, bold: isHead }) })),
  });
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, children: head.map((t, i) => cell(t, i, true)) }),
      ...rows.map((r) => new TableRow({ children: r.map((t, i) => cell(t, i, false)) }))],
  });
}
function img(name, wcm, caption_text) {
  const buf = FIG(name);
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20);
  const wpx = wcm * 37.8;
  return [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120 },
    children: [new ImageRun({ type: "png", data: buf, transformation: { width: wpx, height: wpx * h / w } })] }),
    caption(caption_text)];
}
const spacer = () => new Paragraph({ children: [], spacing: { after: 60 } });

// ---------- data shortcuts
const st = S.static, G6 = st["Baghdad-6km"];
const nets = [["Baghdad-2km", 2000], ["Baghdad-4km", 4000], ["Baghdad-6km", 6000]];
const dyn = S.dynamic, PN = S.proposed_name;
const T = Object.fromEntries(S.tests.map((t) => [t.test, t]));
const tA = T["A* vs Dijkstra / static latency, 6 km"], tB = T["Bidirectional Dijkstra vs Dijkstra / static latency, 6 km"],
  tAB = T["A* vs Bidirectional Dijkstra / static latency, 6 km"];
const tPB = T["Proposed vs Bidirectional (recompute) / re-routing latency"],
  tPA = T["Proposed vs A* (recompute) / re-routing latency"],
  tPL = T["Proposed vs LPA* (incremental) / re-routing latency"],
  tPD = T["Proposed vs Dijkstra (recompute) / re-routing latency"];
const ab = S.ablation, seq = S.sequence;
const m = S.meta;

// ---------- content
const C = [];

// title block
C.push(new Paragraph({ children: [new TextRun({ text: "STUDENT RESEARCH", bold: true, color: GREEN, size: 20 })], spacing: { after: 80 } }));
C.push(new Paragraph({ children: [new TextRun({ text: "Adaptive Urban Route Planning", bold: true, size: 40 })], spacing: { after: 60 } }));
C.push(new Paragraph({ children: [new TextRun({ text: "SCIENTIFIC RESEARCH REPORT & BENCHMARKING", size: 20, color: "555555" })], spacing: { after: 240 } }));
C.push(new Paragraph({ children: [new TextRun({ text: "Reuse-First Re-Routing on a Real Urban Road Network: Design, Implementation and Benchmarking of Graph Algorithms for Map-Based Navigation in Baghdad", bold: true, size: 28 })], spacing: { after: 240 } }));
C.push(table(["Item", "Details"], [
  ["Students", "Ali Zaid Mohammed Ali (ID: ________)\nHasan Saeed Mohammed Hussian (ID: ________)"],
  ["Supervisor", "Mohammed Ahmed Dauwed"],
  ["Course", "Lab DS2 (Data Structure 2)"],
  ["Department / University", "Big Data Department, College of Artificial Intelligence, University of Baghdad"],
  ["Academic year", "2026–2027"],
  ["Target journal", "Not selected yet (to be decided after scope and indexing verification with the supervisor)"],
  ["Version / date", "Version 1.0, 29 November 2026"],
], [2600, 7038]));
C.push(spacer());
C.push(P("**Manuscript map.** 1 Abstract and introduction · 2 Related work and research gap · 3 Proposed methodology · 4 Application and datasets · 5 Experimental protocol · 6 Results: static routing · 7 Results: dynamic routing and statistics · 8 Discussion and conclusion · 9 Declarations, references and reproducibility."));

// 1
C.push(new Paragraph({ children: [new PageBreak()] }));
C.push(H1("1. Abstract and introduction"));
C.push(H2("Abstract"));
C.push(P(`Navigation systems must answer shortest-path queries on large road graphs and must answer them again whenever a road is closed or slowed down. This study builds a complete map-based route finder for central Baghdad on an OpenStreetMap road network and measures, on the same data, how six classical graph algorithms behave and whether a simple re-routing policy can avoid unnecessary searches. The policy, which we call reuse-first re-routing, first tests in constant time per changed road whether an update can affect the current optimal route; if every change is a cost increase off the route, the route is kept, otherwise a bidirectional Dijkstra search is run. The solver was chosen on a 4 km development network and the policy was then evaluated on a larger 6 km test network (${n0(st["Baghdad-6km"].Dijkstra.nodes)} intersections, ${n0(st["Baghdad-6km"].Dijkstra.edges)} directed road segments) with 1,000 static queries per network and 1,800 single updates (road closures of 1–10 % and congestion of 1.25–2×), plus 50 sequences of 10 successive closures. Bidirectional Dijkstra was the fastest exact static solver (median ${f(G6["Bidirectional Dijkstra"].median_ms)} ms vs ${f(G6.Dijkstra.median_ms)} ms for Dijkstra; paired median ratio ${f(tB.median_ratio)}, Holm-adjusted p < 0.001). For single updates, the proposed policy matched recomputation in typical cases (paired median difference +${f(tPB.median_diff_ms, 3)} ms, 95 % CI ${f(tPB.ci[0], 3)} to ${f(tPB.ci[1], 3)}) and was much faster when few roads were closed (median ${f(dyn["closure-0.01"][PN].median_ms)} ms vs ${f(dyn["closure-0.01"]["Bidirectional (recompute)"].median_ms)} ms at 1 % closures). Over update sequences, its median total time was ${f(seq[PN].median_total_ms)} ms against ${f(seq["Bidirectional (recompute)"].median_total_ms)} ms for recomputation and ${f(seq["LPA* (incremental)"].median_total_ms)} ms for Lifelong Planning A*. All exact methods returned optimal routes in every reachable case. The findings suggest that a cheap reuse test is worth adding before any search in interactive city-scale routing, while incremental search did not pay off in this pure-Python setting.`));
C.push(P("**Keywords:** graph algorithms; shortest path; urban routing; dynamic road networks; benchmarking; OpenStreetMap; Baghdad."));

C.push(H2("1.1 Background and problem statement"));
C.push(P("A road map can be modelled as a directed weighted graph in which intersections are vertices and road segments are edges whose weights are lengths or travel times. Shortest-path algorithms such as Dijkstra's algorithm [1] answer a route request exactly when all weights are non-negative, and goal-directed or bidirectional variants such as A* [3] and bidirectional search [5] reduce the part of the graph that has to be explored. Production route planners add heavy preprocessing such as contraction hierarchies [11] to reach sub-millisecond queries on continental networks [10]."));
C.push(P("Road conditions are not fixed: roads are closed for works, events or security checkpoints, and traffic slows parts of the network. After every change a navigation system has to decide how to obtain a new route. It can recompute from scratch, it can repair the previous search with an incremental algorithm such as LPA* or D* Lite [6, 7], or it can keep the current route when the change provably cannot affect it. Which choice is cheapest depends on the network, on the kind and size of the change and on the implementation."));
C.push(P("The specific problem studied here is practical and local: for a city-scale network of Baghdad, implemented in plain Python inside an interactive web application, which algorithm should answer static queries, and which re-routing strategy should answer updates, given measured latency, memory and route correctness? We do not claim that existing navigation products are ineffective; we measure the trade-offs on an open, reproducible snapshot."));

C.push(H2("1.2 Research questions and objectives"));
C.push(table(["Research question", "Objective / evidence"], [
  ["RQ1: How does network scale affect routing?", "Median and P95 latency, peak memory and route cost of six algorithms on 2, 4 and 6 km Baghdad networks (1,000 queries each)."],
  ["RQ2: Does the proposed method improve re-routing?", "Paired latency of the proposed policy against Dijkstra, bidirectional Dijkstra and A* recomputation and against LPA* repair, on 1,800 updates and 50 update sequences."],
  ["RQ3: Is route correctness preserved?", "Optimality gap against an independent Dijkstra reference and valid-route rate for every query and update."],
  ["RQ4: Does performance generalize?", "Solver choice fixed on the 4 km development network, then evaluated on the 6 km test network and on update sequences not used for tuning."],
], [3800, 5838]));
C.push(spacer());
C.push(H2("1.3 Contributions"));
C.push(bullet("**Methodological:** a reuse-first re-routing policy whose decision rule is proven correct for cost-increasing updates (Section 3.3), with its solver chosen on a separate development network. The reuse property itself is a known consequence of shortest-path optimality; our contribution is its evaluation as a selector, not the property."));
C.push(bullet("**Experimental:** a paired, repeated benchmark of Dijkstra, bidirectional Dijkstra, A*, Bellman–Ford, BFS, DFS and LPA* on real Baghdad road data, with medians, P95, bootstrap confidence intervals, Wilcoxon signed-rank and Friedman tests and Holm correction."));
C.push(bullet("**Software and data:** an open web application (Flask + Leaflet) that runs the same hand-written algorithms, plus the experiment scripts, raw CSV logs and graph snapshot checksum needed to reproduce every table and figure."));

// 2
C.push(new Paragraph({ children: [new PageBreak()] }));
C.push(H1("2. Related work and research gap"));
C.push(P("Classical search on graphs starts with breadth-first search [17] and depth-first search [18], which find a path but ignore edge weights. Dijkstra's algorithm [1] computes exact shortest paths for non-negative weights; with a binary heap it runs in O((V+E) log V) [19]. The Bellman–Ford algorithm [2, 20] also handles negative weights and detects negative cycles at O(VE) cost. A* [3] adds an admissible lower bound on the remaining distance to focus the search; bidirectional search [5] grows two searches that meet in the middle. For road networks, a large body of work on speed-up techniques, including landmark-based A* (ALT) [12] and contraction hierarchies [11], is surveyed by Bast et al. [10]."));
C.push(P("When edge costs change, incremental algorithms reuse previous work. Ramalingam and Reps [13] gave an incremental algorithm for dynamic shortest paths; Lifelong Planning A* (LPA*) [6] combines this idea with A*, and D* Lite [7] applies it to robot navigation with a moving start. OSMnx [8, 9] makes OpenStreetMap [14] road networks available as graphs and is widely used for urban network analysis."));
C.push(P("**Search method.** Bibliographic details were checked on 28 November 2026 on publisher, author and library pages; a systematic database search with inclusion criteria was not performed and is listed as a limitation (Section 8.4)."));
C.push(table(["Study / year", "Method", "Dataset / scale", "Metrics", "Limitation / gap for this study"], [
  ["Hart, Nilsson & Raphael, 1968 [3]", "A* with admissible heuristic", "Theoretical analysis", "Optimality, nodes expanded", "No measurement on city road data or under road updates"],
  ["Koenig, Likhachev & Furcy, 2004 [6]", "LPA*, incremental A*", "Synthetic grid worlds and planning tasks", "Vertex expansions, run time", "Benefit on real urban road graphs with random closures is not shown"],
  ["Geisberger et al., 2008 [11]", "Contraction hierarchies", "Large European road network", "Preprocessing and query time", "Preprocessing must be redone or customised after updates"],
  ["Bast et al., 2016 [10]", "Survey of route-planning speed-ups", "Continental road networks", "Query time, preprocessing, space", "Focus on optimised C++; little guidance for small interpreted systems"],
  ["Boeing, 2025 [9]", "OSMnx modelling toolkit", "OpenStreetMap networks worldwide", "Network measures, routing utilities", "A tool, not a routing benchmark"],
], [1850, 1750, 1900, 1650, 2488]));
C.push(spacer());
C.push(H2("2.1 Algorithm foundations"));
C.push(table(["Algorithm", "Valid task", "Typical complexity"], [
  ["DFS", "Reachability / any path", "O(V+E)"],
  ["BFS", "Minimum number of road segments (hops)", "O(V+E)"],
  ["Dijkstra", "Non-negative weighted shortest path", "O((V+E) log V), binary heap"],
  ["Bidirectional Dijkstra", "Non-negative weighted shortest path", "O((V+E) log V) worst case; explores two smaller regions"],
  ["Bellman–Ford", "Weighted shortest path; negative edges", "O(VE)"],
  ["A*", "Shortest path with admissible heuristic", "Heuristic dependent; O((V+E) log V) worst case"],
  ["LPA* / D* Lite", "Incremental shortest path", "Depends on the size of the affected region"],
], [2600, 4000, 3038]));
C.push(spacer());
C.push(H2("2.2 Gap and novelty statement"));
C.push(P("Prior work establishes exact static algorithms [1–3, 5], large-scale speed-up techniques [10–12] and incremental repair [6, 7, 13]. In the sources we checked, we did not find a reproducible comparison of these options on an OpenStreetMap network of Baghdad, nor a measurement of when incremental repair pays off against plain recomputation in a small interpreted (Python) routing engine of the kind used in teaching and prototypes. We therefore investigate a simple reuse-first selector and compare it with the strongest relevant baselines that run on the same engine. We do not claim to be the first to use the reuse property; whether this gap holds must be confirmed by the supervisor against recent dynamic-routing and algorithm-selection literature."));

// 3
C.push(new Paragraph({ children: [new PageBreak()] }));
C.push(H1("3. Proposed methodology"));
C.push(H2("3.1 Graph model"));
C.push(P("The road network is a directed graph G = (V, E) where V is the set of intersections and E the set of directed road segments. One-way restrictions are kept: a two-way street contributes two edges. Each edge e has length l(e) in metres and travel time w(e) = l(e) / v(e) in seconds, where v(e) > 0 is the speed in m/s assigned by OSMnx from the OpenStreetMap maxspeed tag or, when it is missing, from the mean speed of the road class. A closed edge is removed. The cost of a route P is"));
C.push(eq("C(P) = Σ w(e)   over all edges e ∈ P"));
C.push(P("and the experiments minimise travel time; distance is reported for every route. Parallel edges between the same pair of intersections are collapsed to the cheapest one, which leaves every shortest-path cost unchanged (in the 6 km network this merges 104 of 26,690 edges)."));
C.push(H2("3.2 Proposed method: reuse-first re-routing"));
C.push(P("Inputs: the graph, source s, target t, the set of changed edges with their old and new costs, and the previous optimal route P*. Output: a valid route or an explicit unreachable status."));
C.push(num("Apply the road updates and validate the new weights (positive, or removed for a closure)."));
C.push(num("Reuse test: if every change is a cost increase and no changed edge lies on P*, return P* unchanged."));
C.push(num("Otherwise, run the fallback solver selected on the development network (bidirectional Dijkstra, Section 5.4) on the updated graph."));
C.push(num("Return the route and log the timing, cost and decision (reuse or solve)."));
C.push(P("The selection time (step 2) is always included in the measured latency. DFS and BFS are never used for weighted routing; they remain educational modes of the application."));
C.push(H2("3.3 Formal specification"));
C.push(P("Let U = {(e, w_old(e), w_new(e))} be the update and E(P*) the edge set of the current optimal route. The selection policy is"));
C.push(eq("π(U) = reuse   if  ∀(e, w_old, w_new) ∈ U :  w_new ≥ w_old  and  e ∉ E(P*);   otherwise  solve"));
C.push(P("**Correctness.** If π(U) = reuse, C_new(P*) = C_old(P*) because no edge of P* changed. For any other route Q, C_new(Q) ≥ C_old(Q) because no weight decreased, and C_old(Q) ≥ C_old(P*) by optimality of P*. Hence C_new(Q) ≥ C_new(P*) and P* is still optimal and still valid (none of its edges were closed). If π(U) = solve, the fallback is an exact algorithm and returns an optimal route or reports that t is unreachable."));
C.push(P("**Cost.** The test stores E(P*) in a hash set, so it costs O(|U|) expected time and O(|P*|) memory. No search state is kept between updates, unlike LPA*, whose state (g and rhs values for every touched vertex) must be built before the first update and kept in memory."));
C.push(P("**Relation to LPA* and D* Lite.** LPA* also avoids work when changes do not affect the route, because only vertices whose rhs value changes are re-expanded; however it has to maintain a priority queue and per-vertex state and must process every changed edge, even far from the route. The proposed policy is a coarser, state-free test followed by a fresh search."));
C.push(P("**Development-time alternatives.** The selector was also allowed to use LPA* when the changed fraction is at most τ (τ ∈ {0.01, 0.05, 0.10}) and to use Dijkstra, A* or LPA* as fallback. These candidates were compared only on the development network (Section 5.4)."));
C.push(H2("3.4 Architecture"));
C.push(...img("fig1_architecture.png", 16.5, "Figure 1. System architecture: road data → graph construction → update simulator → adaptive selector → routing engine → map interface and benchmark logger."));

// 4
C.push(new Paragraph({ children: [new PageBreak()] }));
C.push(H1("4. Application and datasets"));
C.push(H2("4.1 Prototype implementation"));
C.push(P("The road network was extracted with OSMnx 2.2 [9] (drive network within 6 km of 33.30 °N, 44.387 °E, central Baghdad). Edge speeds and travel times come from OSMnx's add_edge_speeds and add_edge_travel_times. All routing algorithms are written by hand in Python with adjacency lists (dict of neighbour → weight), Python's binary heap (heapq), a deque for BFS and a list as stack for DFS; no external routing service is used. A Flask server exposes route, benchmark and meeting-point endpoints, and a Leaflet web interface lets the user pick a start and destination by clicking or by searching 708 landmarks (hospitals, schools and police stations), choose the algorithm, watch the two searches of bidirectional Dijkstra spread and meet, and compare all algorithms on the same pair."));
C.push(...img("fig2a_route.png", 15.5, "Figure 2a. Map interface: Yarmouk Emergency Hospital (A) to Saint Raphael Hospital (B) with bidirectional Dijkstra; the sign panel shows distance, driving time, roads explored and run time. Map data © OpenStreetMap contributors."));
C.push(...img("fig2b_compare.png", 15.5, "Figure 2b. In-app comparison of the five algorithms on the same pair (time, peak memory, roads explored, route length). These in-app numbers are single runs and are not used in the statistical analysis."));
C.push(...img("fig3_closure_reroute.png", 12.5, "Figure 3. Three consecutive road segments on the current route are closed; the reuse test fails and the route is recalculated (11.6 → 11.8 min). Generated by figures_extra.py on the 6 km network."));
C.push(H2("4.2 Dataset characteristics"));
C.push(P("All three evaluation networks are circular cuts of the same snapshot around the city centre, each reduced to its largest strongly connected component so that every ordered pair of vertices is mutually reachable before updates. A second and a held-out city were not available in this study; the 6 km network serves as the held-out test network for tuning done on the 4 km network (limitation, Section 8.4)."));
C.push(table(["Network", "Nodes", "Edges (directed)", "Area / date", "Weight / source"], nets.map(([g, r]) => [
  g.replace("-", " "), n0(st[g].Dijkstra.nodes), n0(st[g].Dijkstra.edges),
  `radius ${r / 1000} km; OSM snapshot downloaded Nov 2026`, "travel time (s); OSMnx speeds"]), [1700, 1100, 1500, 3138, 2200]));
C.push(spacer());
C.push(P(`Extraction: osmnx.graph_from_point((33.30, 44.387), dist=6000, network_type="drive"), simplified graph, ${n0(m.full_nodes)} nodes and ${n0(m.full_edges)} edges before cutting. Snapshot file ${m.graphml}, SHA-256 ${m.sha256}. Largest strongly connected component kept; self-loops removed; parallel edges collapsed to the cheapest. Fastest speed in the 6 km network: ${f(m.net_6000.vmax_ms)} m/s (110 km/h). Data licence: Open Database License (ODbL); map attribution © OpenStreetMap contributors. Congestion in this study is synthetic (random multipliers), not observed traffic.`));
C.push(H2("4.3 Hardware and software"));
C.push(table(["Item", "Specification"], [
  ["CPU / RAM / OS", `Cloud virtual machine, Intel Xeon @ 2.30 GHz, 2 vCPU, 7 GB RAM; ${m.platform}`],
  ["Python / libraries / versions", `Python ${m.python}; osmnx ${m.osmnx}; networkx ${m.networkx} (graph loading only); scipy ${m.scipy}; pandas 3.0.5; numpy 2.5.3; matplotlib ${m.matplotlib}; Flask and Leaflet 1.9.4 for the application`],
  ["Code version / random seeds", `Reproducibility package of 29 Nov 2026 (no git commit yet); master seed ${m.seed} (static), ${m.seed + 1} (development updates), ${m.seed + 2} (test updates), ${m.seed + 3} (sequences)`],
  ["Timing / memory tools", "time.perf_counter_ns (monotonic); garbage collector disabled during each timed call; tracemalloc peak in a separate run"],
], [2800, 6838]));

// 5
C.push(new Paragraph({ children: [new PageBreak()] }));
C.push(H1("5. Experimental protocol"));
C.push(H2("5.1 Benchmark matrix"));
C.push(table(["Scenario", "Configuration", "Queries / repeats"], [
  ["Static routing", "2, 4 and 6 km networks; Dijkstra, bidirectional Dijkstra, A*, BFS, DFS; Bellman–Ford on the first 50 queries", "1,000 per network / 5 (Bellman–Ford 50 / 1)"],
  ["Peak memory", "Same algorithms, separate untimed pass", "50 per network / 1 (Bellman–Ford 10)"],
  ["Congestion", "20 % of edges, cost × 1.25, × 1.5 or × 2", "300 per level / 3 (test); 100 / 1 (development)"],
  ["Road closure", "1 %, 5 % or 10 % of edges removed", "300 per level / 3 (test); 100 / 1 (development)"],
  ["Dynamic sequence", "10 successive closures of 0.5 % of edges each, same source and target", "50 sequences × 10 steps / 1"],
  ["Generalization", "Solver chosen on 4 km development network, evaluated on 6 km test network", "as above"],
], [2000, 4900, 2738]));
C.push(spacer());
C.push(P("Source–target pairs are drawn uniformly from the network's vertices with a fixed seed (s ≠ t). Unreachable cases (which appear only after closures) are kept and reported. A timeout of 120 s was set for Bellman–Ford; it was never reached. The order of the algorithms is shuffled for every query and every algorithm is run once on a warm-up query before timing starts. The protocol was fixed before the test run, and the test data were not used for any choice."));
C.push(H2("5.2 Fair comparison"));
C.push(P("All solvers use the same graph objects, weights, source–target pairs and updates. A* uses the great-circle distance to the target divided by the fastest speed in the network, multiplied by 0.999 to absorb rounding; this heuristic was checked to be admissible on every edge of the networks (0 violations). LPA* uses the same heuristic. For updates, the time to apply the change to the graph is the same for all methods and is excluded; for LPA* the initial search (building its state) is reported separately and only the repair (update + compute) is counted as re-routing latency. Map rendering and network I/O are not part of any solver timing."));
C.push(H2("5.3 Metrics and formulas"));
C.push(bullet("Latency (ms) = elapsed perf_counter_ns / 10⁶; for each query the median of the repeats is used."));
C.push(bullet("Peak memory (MB) = tracemalloc peak bytes / 10⁶ (Python allocations made by the solver call; the graph itself is not counted)."));
C.push(bullet("Optimality gap (%) = 100 × (C_test − C_ref) / C_ref, with C_ref from an independent Dijkstra run on the same graph."));
C.push(bullet("Speed improvement (%) = 100 × (T_base − T_proposed) / T_base, computed on medians."));
C.push(bullet("Valid-route rate = valid outputs / reachable queries, where a valid output starts at s, ends at t, uses only existing (not closed) edges and has the reported cost."));
C.push(H2("5.4 Calibration on the development network"));
const cal = S.calibration.sum_of_scenario_medians_ms;
C.push(P(`Each candidate policy was scored on the 4 km development network by the sum of its six scenario medians. The scores (ms) were: reuse + bidirectional ${f(cal["reuse + Bidirectional"], 3)}; reuse + LPA* if fraction ≤ 0.01 else bidirectional ${f(cal["reuse + LPA* if fraction<=0.01 else Bidirectional"], 3)}; reuse + Dijkstra ${f(cal["reuse + Dijkstra"], 3)}; reuse + A* ${f(cal["reuse + A*"], 3)}; reuse + LPA* if fraction ≤ 0.05 else bidirectional ${f(cal["reuse + LPA* if fraction<=0.05 else Bidirectional"], 3)}; reuse + LPA* ${f(cal["reuse + LPA*"], 3)}. The two best candidates tied, and the tie was broken in favour of the simpler rule, so the final method is **reuse check + bidirectional Dijkstra**. The variant suggested by the template (reuse + A*) is reported as well.`));

// 6
C.push(new Paragraph({ children: [new PageBreak()] }));
C.push(H1("6. Results: raw data and static routing"));
C.push(H2("6.1 Raw benchmark schema"));
C.push(P("One row is stored per algorithm, query, update and repetition in static_raw.csv, dynamic_raw.csv and sequence_raw.csv (memory in memory_raw.csv). Fields: graph, scenario, algorithm, query_id, repeat, seed, source, target, nodes, edges, latency_ms, cost_s, distance_m, hops, expanded, reference_cost_s, gap_pct, valid_route, timeout, straight_m; dynamic rows add level, method, selection_ms, decision, reachable, changed_edges, changed_fraction, changed_on_route and lpa_init_ms. The logs contain 75,150 static rows, 30,000 dynamic rows and 3,000 sequence rows."));
C.push(H2("6.2 Weighted shortest-path performance"));
C.push(P(`Table 6.2 reports the 6 km network. Latencies are medians over queries of the per-query median of 5 runs, with the 95 % bootstrap confidence interval of the median. Typical trips were ${f(S.trip["Baghdad-6km"].median_route_m / 1000, 1)} km and ${f(S.trip["Baghdad-6km"].median_time_s / 60, 1)} minutes of driving.`));
const exact = ["Dijkstra", "Bidirectional Dijkstra", "A*", "Bellman-Ford"];
C.push(table(["Algorithm", "n", "Median ms [95 % CI]", "IQR ms", "P95 ms", "Peak MB", "Gap %", "Valid %", "Nodes settled*"],
  exact.map((a) => { const x = G6[a]; return [a.replace("-", "–"), x.n, `${f(x.median_ms)} [${f(x.ci[0])}, ${f(x.ci[1])}]`, `${f(x.p25)}–${f(x.p75)}`, f(x.p95_ms), f(x.peak_mb, 3), f(x.gap_max, 1), f(x.valid_pct, 0), n0(x.exp_median)]; })
    .concat([["Proposed", "–", "Same as bidirectional Dijkstra when no update occurs", "", "", "", "", "", ""]]),
  [1500, 550, 1750, 1000, 750, 800, 700, 750, 1838]));
C.push(caption("Table 6.2. Exact solvers on the Baghdad 6 km network (1,000 queries; Bellman–Ford 50 queries, no timeouts). *Bellman–Ford: edge relaxations instead of settled nodes. Gap % is the maximum over queries."));
C.push(P("Across network sizes (Figure 5), every exact solver grew faster than linearly in the number of intersections because both the explored region and the route length grow. From 766 to 10,556 intersections the median latency rose about 22-fold for Dijkstra, 14-fold for bidirectional Dijkstra, 13-fold for A* and 61-fold for Bellman–Ford."));
C.push(table(["Network", "Dijkstra", "Bidirectional", "A*", "Bellman–Ford", "BFS", "DFS"], nets.map(([g]) => [g.replace("-", " "),
  ...["Dijkstra", "Bidirectional Dijkstra", "A*", "Bellman-Ford", "BFS", "DFS"].map((a) => f(st[g][a].median_ms, 3))]),
  [1700, 1300, 1400, 1100, 1500, 1300, 1338]));
C.push(caption("Table 6.2b. Median latency (ms) per network size."));
C.push(H2("6.3 Educational algorithm comparison"));
C.push(table(["Algorithm", "Latency ms", "Hops", "Distance m", "Travel-time gap % (median)", "Reachable %"], [
  ["DFS", f(G6.DFS.median_ms), n0(G6.DFS.hops_median), n0(G6.DFS.dist_median), f(G6.DFS.gap_median, 1), f(G6.DFS.reachable_pct, 0)],
  ["BFS", f(G6.BFS.median_ms), n0(G6.BFS.hops_median), n0(G6.BFS.dist_median), f(G6.BFS.gap_median, 1), f(G6.BFS.reachable_pct, 0)],
  ["Dijkstra", f(G6.Dijkstra.median_ms), n0(G6.Dijkstra.hops_median), n0(G6.Dijkstra.dist_median), "0.0", f(G6.Dijkstra.reachable_pct, 0)],
], [1500, 1400, 1200, 1500, 2538, 1500]));
C.push(caption("Table 6.3. BFS, DFS and Dijkstra on the 6 km network (medians over 1,000 queries)."));
C.push(P(`BFS minimises the number of road segments, not travel time, so its routes had fewer segments than Dijkstra's (${n0(G6.BFS.hops_median)} vs ${n0(G6.Dijkstra.hops_median)}) but were ${f(G6.BFS.gap_median, 0)} % slower to drive in the median query. DFS follows the first branch it finds; its median route was ${f(G6.DFS.dist_median / 1000, 0)} km long for a trip whose optimal route is about ${f(G6.Dijkstra.dist_median / 1000, 1)} km. Their lower latency is therefore not an advantage on the weighted task (Figure 7, left).`));
C.push(...img("fig4_runtime_boxplot.png", 15, "Figure 4. Distribution of per-query latency on the 6 km network (log scale; boxes are IQR, whiskers 1.5 × IQR, outliers hidden)."));
C.push(...img("fig5_scalability.png", 14, "Figure 5. Median latency versus network size with 95 % bootstrap confidence intervals."));

// 7
C.push(new Paragraph({ children: [new PageBreak()] }));
C.push(H1("7. Results: dynamic routing and statistics"));
C.push(H2("7.1 Dynamic re-routing performance"));
const scen = [["closure-0.01", "Closure 1 %"], ["closure-0.05", "Closure 5 %"], ["closure-0.1", "Closure 10 %"],
  ["congestion-1.25", "Congestion × 1.25"], ["congestion-1.5", "Congestion × 1.5"], ["congestion-2.0", "Congestion × 2"]];
const meth = [["Dijkstra (recompute)", "Dijkstra"], ["Bidirectional (recompute)", "Bidirectional"], ["A* (recompute)", "A*"],
  ["LPA* (incremental)", "LPA* (repair)"], [PN, "Proposed"]];
const rows71 = [];
for (const [k, lab] of scen) {
  for (const [mm, ml] of meth) {
    const x = dyn[k][mm];
    rows71.push([ml === "Dijkstra" ? `${lab} (${dyn[k].changed_edges.toLocaleString("en-US")} edges)` : "", ml, f(x.median_ms), f(x.p95_ms),
      f(x.gap_mean, 1), f(x.valid_pct, 0), mm === PN ? f(x.reuse_pct, 1) : "–", "0"]);
  }
}
C.push(table(["Scenario", "Solver", "Median ms", "P95 ms", "Gap %", "Valid %", "Reused %", "Timeouts"], rows71,
  [2300, 1500, 1000, 950, 850, 900, 1000, 1138]));
C.push(caption("Table 7.1. Re-routing on the 6 km test network, 300 updates per scenario, median of 3 repetitions per update. Gap and validity are computed over reachable updates; closures left the target unreachable in 0.7 %, 9.0 % and 24.7 % of updates at 1, 5 and 10 %, which every method reported correctly."));
C.push(P(`The probability that a random update touched the current route was ${f(dyn["closure-0.01"].changed_on_route_pct, 0)} % for 1 % closures, ${f(dyn["closure-0.05"].changed_on_route_pct, 0)} % for 5 % and ${f(dyn["closure-0.1"].changed_on_route_pct, 0)} % for 10 %, and almost 100 % for congestion on 20 % of the edges. The reuse rate of the proposed method follows these numbers, so its benefit is concentrated in small updates (Figure 6). LPA* needed a median initial search of about ${f(dyn["closure-0.01"].lpa_init_median_ms, 0)} ms before it could repair anything, and its repair was slower than every recomputation method in every scenario; at 1 % closures its median (${f(dyn["closure-0.01"]["LPA* (incremental)"].median_ms)} ms) was close to Dijkstra's (${f(dyn["closure-0.01"]["Dijkstra (recompute)"].median_ms)} ms) but its P95 was much higher.`));
C.push(...img("fig6_rerouting_vs_fraction.png", 14, "Figure 6. Re-routing latency against the fraction of closed roads (median and 95 % CI, 300 updates per point)."));
C.push(H2("7.2 Ablation and overhead"));
const abl = [["Full proposed (reuse + bidirectional)", "Full proposed"], ["Without reuse check (always bidirectional)", Object.keys(ab)[1]],
  ["Reuse + A* (template variant)", "Reuse check + A* (template variant)"], ["Always recompute (A*)", "Always recompute (A*)"],
  ["Always recompute (Dijkstra)", "Always recompute (Dijkstra)"], ["Always incremental (LPA*)", "Always incremental (LPA*)"]];
C.push(table(["Variant", "Median ms", "Mean ms", "P95 ms", "Selection ms", "Gap %"], abl.map(([lab, key]) => [lab,
  f(ab[key].median_ms), f(ab[key].mean_ms), f(ab[key].p95_ms), ab[key].sel_median_ms ? f(ab[key].sel_median_ms, 3) : "–", "0.0"]),
  [3600, 1200, 1200, 1200, 1300, 1138]));
C.push(caption(`Table 7.2. All 1,800 test updates pooled (6 scenarios × 300). The reuse test succeeded in ${f(S.ablation_gap.reuse_pct, 1)} % of updates; all outputs were optimal and valid.`));
C.push(P(`The reuse test cost a median of ${f(ab["Full proposed"].sel_median_ms * 1000, 0)} µs per update (Figure 8, right), about 2 % of one bidirectional search. Removing it changed the pooled median from ${f(ab["Full proposed"].median_ms)} to ${f(ab[Object.keys(ab)[1]].median_ms)} ms, while replacing bidirectional Dijkstra by A* as fallback raised it to ${f(ab["Reuse check + A* (template variant)"].median_ms)} ms. The memory comparison is shown in Figure 8 (left): bidirectional Dijkstra and A* used roughly 40 % less peak allocation than Dijkstra, and Bellman–Ford the most.`));
C.push(H2("7.3 Update sequences"));
C.push(table(["Method", "Median total ms (10 updates)", "P95 total ms", "Route reused %", "Valid %", "Max gap %"], [
  [PN.replace("Proposed", "Proposed"), seq[PN].median_total_ms, seq[PN].p95_total_ms, S.sequence_reuse_pct[PN], S.sequence_valid_pct[PN], S.sequence_gap_max[PN]],
  ["Proposed (reuse + A*)", seq["Proposed (reuse + A*)"].median_total_ms, seq["Proposed (reuse + A*)"].p95_total_ms, S.sequence_reuse_pct["Proposed (reuse + A*)"], S.sequence_valid_pct["Proposed (reuse + A*)"], S.sequence_gap_max["Proposed (reuse + A*)"]],
  ...["Bidirectional (recompute)", "A* (recompute)", "Dijkstra (recompute)", "LPA* (incremental)"].map((k) => [k, seq[k].median_total_ms, seq[k].p95_total_ms, "–", S.sequence_valid_pct[k], S.sequence_gap_max[k]]),
].map((r) => r.map((x, i) => (i === 0 || x === "–") ? x : f(x, i === 3 || i === 4 ? 1 : 2))), [3000, 1900, 1300, 1300, 1000, 1138]));
C.push(caption(`Table 7.3. ${S.sequence_n} sequences of 10 successive closures (0.5 % of edges each) on the 6 km network.`));
C.push(H2("7.4 Statistical analysis"));
C.push(P("The paired unit is the query (static) or the update (dynamic); repeated timings of the same unit were first reduced to their median. Paired differences are summarised by their median with a 95 % percentile bootstrap interval (5,000 resamples of units). Wilcoxon signed-rank tests were used for pairs of methods and a Friedman test, blocked by query, for the three exact static solvers. The seven pairwise p-values were adjusted with Holm's method [15]. Effect size is the matched-pairs rank-biserial correlation r (negative = first method faster)."));
const trow = (lab, t) => [lab, n0(t.n), `${f(t.median_diff_ms, 3)} [${f(t.ci[0], 3)}, ${f(t.ci[1], 3)}]`, `${f(t.median_ratio, 3)}`, f(t.r_rb, 2), pfmt(t.p_holm)];
C.push(table(["Comparison / metric", "N", "Median paired difference ms [95 % CI]", "Median ratio", "r", "Holm-adjusted p"], [
  trow("A* vs Dijkstra / static latency", tA), trow("Bidirectional vs Dijkstra / static latency", tB), trow("A* vs bidirectional / static latency", tAB),
  trow("Proposed vs bidirectional recompute / re-routing", tPB), trow("Proposed vs A* recompute / re-routing", tPA),
  trow("Proposed vs Dijkstra recompute / re-routing", tPD), trow("Proposed vs LPA* repair / re-routing", tPL),
], [3300, 700, 2300, 1100, 700, 1538]));
C.push(caption(`Table 7.4. Paired tests on the 6 km network. Friedman test, Dijkstra vs bidirectional vs A*: χ²(2) = ${f(S.friedman_static_6km.chi2, 1)}, p < 0.001, N = 1,000.`));
C.push(P(`All differences are statistically significant, so practical size matters more than p-values. Bidirectional Dijkstra halved the typical static query time of Dijkstra (median ratio ${f(tB.median_ratio)}). A* settled the fewest nodes but evaluating the great-circle heuristic in Python cost more than it saved, so it was ${f(100 * (tAB.median_ratio - 1), 0)} % slower than bidirectional Dijkstra per query. For re-routing, the proposed method was ${f(tPB.median_diff_ms * 1000, 0)} µs slower than plain bidirectional recomputation in the typical update, because the reuse test fails in most of the large updates, but it was about ${f(1 / tPA.median_ratio, 1)}× faster than A* recomputation and about ${f(1 / tPL.median_ratio, 0)}× faster than LPA* repair.`));

// 8
C.push(new Paragraph({ children: [new PageBreak()] }));
C.push(H1("8. Figures, discussion and conclusion"));
C.push(...img("fig7_gap_validity.png", 15.5, "Figure 7. Left: travel-time gap of BFS and DFS routes against the optimum (6 km, 1,000 queries; log scale). Right: reuse rate and valid-and-optimal rate of the proposed method by scenario (300 updates each)."));
C.push(...img("fig8_memory_overhead.png", 15.5, "Figure 8. Left: median peak allocation per query by network size. Right: distribution of the reuse-test time over the 1,800 test updates."));
C.push(H2("8.1 Results interpretation"));
C.push(P(`Across 1,800 paired updates on the 6 km test network, the proposed method achieved a median of ${f(ab["Full proposed"].median_ms)} ms compared with ${f(ab[Object.keys(ab)[1]].median_ms)} ms for bidirectional recomputation; the typical paired difference was small (+${f(tPB.median_diff_ms, 3)} ms, 95 % CI ${f(tPB.ci[0], 3)} to ${f(tPB.ci[1], 3)}). Route optimality was preserved in every reachable case. Under 1 % closures the method reused the route in ${f(dyn["closure-0.01"][PN].reuse_pct, 0)} % of updates and its median fell to ${f(dyn["closure-0.01"][PN].median_ms)} ms, because most closed roads were off the route; under congestion of 20 % of the edges it almost never reused the route and behaved like plain recomputation. The overhead of selection was ${f(ab["Full proposed"].sel_median_ms * 1000, 0)} µs per update. Over sequences of small closures it needed ${f(seq[PN].median_total_ms)} ms per 10 updates against ${f(seq["Bidirectional (recompute)"].median_total_ms)} ms for recomputation.`));
C.push(H2("8.2 Discussion"));
C.push(P(`**RQ1 (scale).** Latency grew faster than network size for all solvers (Table 6.2b, Figure 5). Bidirectional Dijkstra was the fastest exact solver at every size, settling ${n0(G6["Bidirectional Dijkstra"].exp_median)} nodes against ${n0(G6.Dijkstra.exp_median)} for Dijkstra on the 6 km network; Bellman–Ford was about ${f(G6["Bellman-Ford"].median_ms / G6.Dijkstra.median_ms, 0)} times slower than Dijkstra there and is only worth using when negative weights occur. Short trips (straight-line distance under ${f(S.strata_bounds_m[0] / 1000, 1)} km) were answered in a median of ${f(S.strata["Bidirectional Dijkstra"].short)} ms by bidirectional Dijkstra and long trips (over ${f(S.strata_bounds_m[1] / 1000, 1)} km) in ${f(S.strata["Bidirectional Dijkstra"].long)} ms, all well inside interactive limits.`));
C.push(P("**RQ2 (re-routing).** The proposed method helps exactly when updates are small relative to the route, as in the sequence experiment and the 1 % closure scenario; for large random updates it costs a few tens of microseconds more than recomputation. LPA* did not pay off: in this Python engine its per-vertex bookkeeping cost more than a fresh bidirectional search, and random updates spread over the whole city make it process many changes far from the route. This does not contradict [6], whose benefits were shown for updates near the agent in grid worlds; it shows that the result depends on the update pattern and implementation."));
C.push(P("**RQ3 (correctness).** Every exact method and the proposed method returned an optimal, valid route or a correct unreachable status in all 75,150 static, 30,000 dynamic and 3,000 sequence log rows; this matches the correctness argument in Section 3.3. Separate unit tests on 2,000 random directed graphs, including unreachable and one-way cases, passed for all solvers and for LPA* after random increases, decreases and closures."));
C.push(P(`**RQ4 (generalization).** The candidate chosen on the 4 km development network (reuse + bidirectional) was also the best on the 6 km test network (score ${f(S.calibration.test_scores["reuse + Bidirectional"], 1)} ms vs ${f(S.calibration.test_scores["reuse + A*"], 1)} ms for reuse + A*), although Dijkstra and A* swapped places below it. Generalization to another city was not tested.`));
C.push(P("We do not compare absolute times with published numbers, because those come from optimised C++ implementations on different hardware [10, 11]."));
C.push(H2("8.3 Threats to validity"));
C.push(bullet("**Synthetic updates.** Closures and congestion were sampled uniformly at random; real closures cluster on main roads and around events, which would change reuse rates."));
C.push(bullet("**Data quality.** OpenStreetMap coverage of Baghdad may miss roads, turn restrictions and one-way tags; speeds are estimated from road classes when maxspeed is missing. Turn restrictions and turn costs are not modelled."));
C.push(bullet("**Static snapshot.** Routing on a fixed snapshot is not time-dependent routing; travel times do not change with the time of day."));
C.push(bullet("**Hardware and language.** Timings come from one 2-vCPU cloud VM and a pure-Python engine; relative results (e.g., A* vs bidirectional) may change in compiled code."));
C.push(bullet("**Single city and network cuts.** The three networks are nested cuts of one snapshot; there is no held-out city."));
C.push(bullet("**Tuning bias and sampling.** Only one development network and a small candidate set were used for calibration; uniform random pairs over-represent medium-length trips."));
C.push(bullet("**Literature search.** No systematic search was performed; the gap statement needs confirmation by the supervisor."));
C.push(H2("8.4 Conclusion"));
C.push(P("We built a working map-based route finder for central Baghdad and benchmarked seven graph algorithms on its real road network with paired, repeated measurements. Bidirectional Dijkstra was the best exact solver for static queries in this setting. A constant-time reuse test placed in front of it never hurt correctness, added about 60 µs when it failed, and cut re-routing time sharply when updates were small, including a roughly fourfold reduction over sequences of small closures; incremental LPA* repair was slower than recomputation in this implementation. Future work: real closure and traffic data for Baghdad, turn restrictions, a held-out second city, a compiled implementation, preprocessing-based methods such as ALT and contraction hierarchies, and D* Lite for a moving vehicle. We make no claim about effectiveness in real-world deployment."));

// 9
C.push(new Paragraph({ children: [new PageBreak()] }));
C.push(H1("9. Declarations and submission checklist"));
C.push(H2("Declarations"));
C.push(bullet("**Author contributions:** Ali Zaid Mohammed Ali: conceptualization, software, investigation, visualization, writing. Hasan Saeed Mohammed Hussian: [to be completed by the authors]."));
C.push(bullet("**Funding:** none."));
C.push(bullet("**Competing interests:** none."));
C.push(bullet("**Ethics:** no human participants and no personal location data were collected; only public OpenStreetMap data and simulated updates were used."));
C.push(bullet("**Data availability:** OpenStreetMap snapshot (ODbL), file name and SHA-256 given in Section 4.2; raw CSV logs in the reproducibility package."));
C.push(bullet("**Code availability:** application (app.py, pathfinder.py, index.html) and research scripts (algos.py, graphs.py, test_algos.py, run_experiments.py, analysis.py, figures_extra.py); run: pip install -r requirements.txt, then python run_experiments.py, python analysis.py, python figures_extra.py."));
C.push(bullet("**AI use disclosure:** an AI assistant (Claude, Anthropic) was used to help write code, run the experiment scripts and draft the text. Every number was produced by the logged experiments; the authors are responsible for checking and approving the content."));
C.push(H2("References"));
const refs = [
  "Dijkstra, E. W. (1959). A note on two problems in connexion with graphs. Numerische Mathematik, 1(1), 269–271.",
  "Bellman, R. (1958). On a routing problem. Quarterly of Applied Mathematics, 16(1), 87–90.",
  "Hart, P. E., Nilsson, N. J., & Raphael, B. (1968). A formal basis for the heuristic determination of minimum cost paths. IEEE Transactions on Systems Science and Cybernetics, 4(2), 100–107.",
  "Fredman, M. L., & Tarjan, R. E. (1987). Fibonacci heaps and their uses in improved network optimization algorithms. Journal of the ACM, 34(3), 596–615.",
  "Pohl, I. (1971). Bi-directional search. In B. Meltzer & D. Michie (Eds.), Machine Intelligence 6 (pp. 127–140). Edinburgh University Press.",
  "Koenig, S., Likhachev, M., & Furcy, D. (2004). Lifelong Planning A*. Artificial Intelligence, 155(1–2), 93–146.",
  "Koenig, S., & Likhachev, M. (2002). D* Lite. In Proceedings of the Eighteenth National Conference on Artificial Intelligence (AAAI-02) (pp. 476–483).",
  "Boeing, G. (2017). OSMnx: New methods for acquiring, constructing, analyzing, and visualizing complex street networks. Computers, Environment and Urban Systems, 65, 126–139.",
  "Boeing, G. (2025). Modeling and analyzing urban networks and amenities with OSMnx. Geographical Analysis, 57(4), 567–577. https://doi.org/10.1111/gean.70009",
  "Bast, H., Delling, D., Goldberg, A., Müller-Hannemann, M., Pajor, T., Sanders, P., Wagner, D., & Werneck, R. F. (2016). Route planning in transportation networks. In Algorithm Engineering (LNCS 9220, pp. 19–80). Springer.",
  "Geisberger, R., Sanders, P., Schultes, D., & Delling, D. (2008). Contraction hierarchies: Faster and simpler hierarchical routing in road networks. In Experimental Algorithms (WEA 2008), LNCS 5038 (pp. 319–333). Springer.",
  "Goldberg, A. V., & Harrelson, C. (2005). Computing the shortest path: A* search meets graph theory. In Proceedings of the 16th ACM-SIAM Symposium on Discrete Algorithms (SODA) (pp. 156–165).",
  "Ramalingam, G., & Reps, T. (1996). An incremental algorithm for a generalization of the shortest-path problem. Journal of Algorithms, 21(2), 267–305.",
  "Haklay, M., & Weber, P. (2008). OpenStreetMap: User-generated street maps. IEEE Pervasive Computing, 7(4), 12–18.",
  "Holm, S. (1979). A simple sequentially rejective multiple test procedure. Scandinavian Journal of Statistics, 6(2), 65–70.",
  "Wilcoxon, F. (1945). Individual comparisons by ranking methods. Biometrics Bulletin, 1(6), 80–83.",
  "Moore, E. F. (1959). The shortest path through a maze. In Proceedings of the International Symposium on the Theory of Switching, Part II (pp. 285–292). Harvard University Press.",
  "Tarjan, R. (1972). Depth-first search and linear graph algorithms. SIAM Journal on Computing, 1(2), 146–160.",
  "Cormen, T. H., Leiserson, C. E., Rivest, R. L., & Stein, C. (2022). Introduction to Algorithms (4th ed.). MIT Press.",
  "Ford, L. R. (1956). Network flow theory (Paper P-923). RAND Corporation.",
  "Efron, B. (1979). Bootstrap methods: Another look at the jackknife. The Annals of Statistics, 7(1), 1–26.",
  "Friedman, M. (1937). The use of ranks to avoid the assumption of normality implicit in the analysis of variance. Journal of the American Statistical Association, 32(200), 675–701.",
  "OpenStreetMap contributors (2026). OpenStreetMap data for Baghdad, Iraq, retrieved via the Overpass API, November 2026. Licensed under the Open Database License (ODbL).",
];
refs.forEach((r, i) => C.push(new Paragraph({ children: runs(`[${i + 1}] ${r}`, { size: 19 }), spacing: { after: 70 }, indent: { left: 420, hanging: 420 } })));
C.push(P("Software: Python, OSMnx, NetworkX, SciPy, pandas, NumPy, Matplotlib, Flask, Leaflet (each under its own open-source licence)."));
C.push(H2("Reproducibility package"));
C.push(P("README; requirements.txt; graph snapshot (maps/central_baghdad_6000m.graphml) and landmarks; algorithm implementations (algos.py, pathfinder.py); unit tests (test_algos.py); experiment configuration and query/update generation with fixed seeds (run_experiments.py); raw CSV logs and run_metadata.json (results/); statistical scripts and figure generation (analysis.py, figures_extra.py); summary.json with every number used in this report."));
C.push(H2("Supervisor acceptance checklist"));
C.push(table(["Item", "Status"], [
  ["Research gap verified and proposed method distinct from prior work", "Gap stated with limits (Section 2.2); needs supervisor verification"],
  ["Correctness tests passed, including unreachable and directed cases", "Done: 2,000 random directed graphs + Baghdad network; all runs valid"],
  ["Competitive baselines and paired protocol documented", "Done: Dijkstra, bidirectional, A*, LPA*, Bellman–Ford; Sections 5.1–5.4"],
  ["Raw logs reproduce every manuscript table and figure", "Done: results/*.csv → analysis.py → summary.json and figures"],
  ["Negative results and timeouts disclosed", "Done: LPA* slower; A* slower than bidirectional; no timeouts; unreachable cases reported"],
  ["Held-out evaluation and overhead reported", "Partly: held-out network (6 km), not a held-out city; overhead reported (Section 7.2)"],
], [5000, 4638]));

// ---------- document
const doc = new Document({
  creator: "Ali Zaid Mohammed Ali; Hasan Saeed Mohammed Hussian",
  title: "Reuse-First Re-Routing on a Real Urban Road Network",
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 30, bold: true, color: GREEN }, paragraph: { spacing: { before: 240, after: 140 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [
    { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] },
    { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 300 } } } }] },
  ] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ text: "STUDENT RESEARCH", size: 16, color: GREEN, bold: true })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], size: 18 })] })] }) },
    children: C,
  }],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(path.join(__dirname, "Research_Report_Baghdad_Routing.docx"), b); console.log("written"); });
