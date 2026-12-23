"""Fastest-route search for emergency vehicles.

Edge cost (seconds) = free-flow time / emergency speed factor
                      * (1 + (congestion - 1) * (1 - clearance))

`clearance` models traffic pulling over for lights and sirens: 0 means the
vehicle suffers congestion like everyone else, 1 means congestion doesn't slow
it at all. Closed streets are never used.

Search is A* with a straight-line heuristic, which never over-estimates the
remaining time, so the route found is still the optimal one.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

import networkx as nx

from .graph import road_class
from .traffic import TrafficProvider


@dataclass
class VehicleProfile:
    name: str = "ambulance"
    # How much faster than free-flow the vehicle can safely go, by road class.
    speed_factor: dict = field(default_factory=lambda: {
        "motorway": 1.15, "trunk": 1.2, "primary": 1.25, "secondary": 1.2,
        "tertiary": 1.15, "residential": 1.05, "service": 1.0,
    })
    clearance: float = 0.5
    max_speed_kph: float = 110.0


AMBULANCE = VehicleProfile()
FIRE_ENGINE = VehicleProfile(name="fire_engine", clearance=0.45, max_speed_kph=90.0,
                             speed_factor={"motorway": 1.05, "trunk": 1.1, "primary": 1.15, "secondary": 1.1,
                                           "tertiary": 1.05, "residential": 1.0, "service": 0.9})
CIVILIAN = VehicleProfile(name="civilian", clearance=0.0, speed_factor={})


@dataclass
class Route:
    nodes: list
    seconds: float
    meters: float
    free_flow_seconds: float

    @property
    def minutes(self) -> float:
        return self.seconds / 60

    @property
    def delay_seconds(self) -> float:
        return self.seconds - self.free_flow_seconds


def _haversine_m(a: dict, b: dict) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a["y"], a["x"], b["y"], b["x"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def edge_costs(G: nx.MultiDiGraph, profile: VehicleProfile, congestion: dict) -> dict:
    """Seconds to traverse each edge for this vehicle under these conditions."""
    costs = {}
    for u, v, k, d in G.edges(keys=True, data=True):
        base = d.get("travel_time") or d["length"] / (32 / 3.6)
        f = profile.speed_factor.get(road_class(d), 1.0)
        c = congestion.get((u, v, k), 1.0)
        if math.isinf(c):
            costs[(u, v, k)] = math.inf
            continue
        costs[(u, v, k)] = (base / f) * (1 + (c - 1) * (1 - profile.clearance))
    return costs


class Router:
    def __init__(self, G: nx.MultiDiGraph, traffic: TrafficProvider | None = None,
                 profile: VehicleProfile = AMBULANCE):
        self.G = G
        self.traffic = traffic
        self.profile = profile
        self.refresh()

    def refresh(self, when: datetime | None = None) -> None:
        """Re-read traffic and recompute edge costs (call every minute or two)."""
        when = when or datetime.now()
        self.congestion = self.traffic.congestion(self.G, when) if self.traffic else {}
        self.costs = edge_costs(self.G, self.profile, self.congestion)
        self.free = edge_costs(self.G, self.profile, {})
        self._best = {}
        for (u, v, k), c in self.costs.items():
            if c < self._best.get((u, v), (math.inf, None))[0]:
                self._best[(u, v)] = (c, k)

    def _weight(self, u, v, _data):
        # Returning None hides the edge from NetworkX: closed streets are skipped.
        c = self._best.get((u, v), (math.inf, None))[0]
        return None if math.isinf(c) else c

    def nearest_node(self, lat: float, lon: float):
        target = {"y": lat, "x": lon}
        return min(self.G.nodes, key=lambda n: _haversine_m(self.G.nodes[n], target))

    def route(self, origin, destination) -> Route:
        top = self.profile.max_speed_kph / 3.6
        h = lambda a, b: _haversine_m(self.G.nodes[a], self.G.nodes[b]) / top
        try:
            nodes = nx.astar_path(self.G, origin, destination, heuristic=h, weight=self._weight)
        except nx.NetworkXNoPath:
            raise nx.NetworkXNoPath(f"No open route from {origin} to {destination}") from None
        secs = meters = free = 0.0
        for u, v in zip(nodes, nodes[1:]):
            c, k = self._best[(u, v)]
            secs += c
            free += self.free[(u, v, k)]
            meters += self.G.edges[u, v, k]["length"]
        return Route(nodes, secs, meters, free)

    def times_from(self, sources: list, cutoff_s: float | None = None) -> dict:
        """Fastest time from the nearest of several sources to every reachable node."""
        return nx.multi_source_dijkstra_path_length(self.G, set(sources), cutoff=cutoff_s, weight=self._weight)

    def times_to(self, target, cutoff_s: float | None = None) -> dict:
        """Fastest time from every node to one target (e.g. all stations to an incident)."""
        R = self.G.reverse(copy=False)
        def w(u, v, d):
            return self._weight(v, u, d)
        return nx.single_source_dijkstra_path_length(R, target, cutoff=cutoff_s, weight=w)
