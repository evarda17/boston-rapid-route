"""How fast is routing? Times A* (used by the app) against plain Dijkstra.

    python benchmark.py              # practice grid, works offline
    python benchmark.py --boston     # real Boston street network
"""
import random
import statistics
import sys
import time

import networkx as nx

from rapidroute import Router, TimeOfDayTraffic, load_boston, practice_grid

G = load_boston() if "--boston" in sys.argv else practice_grid(80)
r = Router(G, TimeOfDayTraffic())
nodes = list(G.nodes)
random.seed(7)
pairs = [(random.choice(nodes), random.choice(nodes)) for _ in range(100)]


def timed(fn):
    out = []
    for a, b in pairs:
        t = time.perf_counter()
        try:
            fn(a, b)
        except nx.NetworkXNoPath:
            continue
        out.append((time.perf_counter() - t) * 1000)
    return out


astar = timed(r.route)
dijk = timed(lambda a, b: nx.dijkstra_path(G, a, b, weight=r._weight))
print(f"Graph: {G.number_of_nodes():,} intersections, {G.number_of_edges():,} street segments")
print(f"A* (app):  median {statistics.median(astar):.1f} ms, p95 {sorted(astar)[94]:.1f} ms")
print(f"Dijkstra:  median {statistics.median(dijk):.1f} ms, p95 {sorted(dijk)[94]:.1f} ms")
