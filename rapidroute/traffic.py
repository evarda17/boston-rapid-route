"""Traffic conditions, as a multiplier on each street's free-flow travel time.

    congestion = 1.0   free flow
    congestion = 2.0   traffic takes twice as long
    congestion = inf   street closed (crash, construction, flooding)

Providers:
- TimeOfDayTraffic: typical weekday pattern by road class, no API needed.
- TomTomTraffic:    live flow and incidents (free key from developer.tomtom.com).
- ManualTraffic:    set conditions by hand, for testing and "what if" scenarios.
"""
from __future__ import annotations

import math
import os
from abc import ABC, abstractmethod
from datetime import datetime

import httpx
import networkx as nx

from .graph import road_class

Edge = tuple  # (u, v, key)


class TrafficProvider(ABC):
    @abstractmethod
    def congestion(self, G: nx.MultiDiGraph, when: datetime) -> dict[Edge, float]:
        """Return a congestion factor for the edges it knows about (others = 1.0)."""


class ManualTraffic(TrafficProvider):
    def __init__(self, factors: dict[Edge, float] | None = None, closed: set[Edge] | None = None):
        self.factors = dict(factors or {})
        for e in closed or set():
            self.factors[e] = math.inf

    def congestion(self, G, when):
        return self.factors


# Rough weekday multipliers by hour for busy roads. Replace with measured
# values once live data has been logged for a few weeks.
RUSH = {7: 1.5, 8: 1.8, 9: 1.4, 16: 1.5, 17: 1.9, 18: 1.6}
BUSY_CLASSES = {"motorway", "trunk", "primary", "secondary"}


class TimeOfDayTraffic(TrafficProvider):
    def congestion(self, G, when):
        if when.weekday() >= 5:
            return {}
        factor = RUSH.get(when.hour, 1.0)
        if factor == 1.0:
            return {}
        out = {}
        for u, v, k, d in G.edges(keys=True, data=True):
            cls = road_class(d)
            out[(u, v, k)] = factor if cls in BUSY_CLASSES else 1 + (factor - 1) / 2
        return out


class TomTomTraffic(TrafficProvider):
    """Live speeds from the TomTom Traffic Flow API, sampled on major roads.

    Calling the API for every street is too slow and too expensive, so this
    samples the midpoints of the busiest road classes (where congestion
    matters most) and leaves small streets at free flow.
    """

    FLOW = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
    INCIDENTS = "https://api.tomtom.com/traffic/services/5/incidentDetails"

    def __init__(self, api_key: str | None = None, max_samples: int = 150):
        self.api_key = api_key or os.getenv("TOMTOM_API_KEY", "")
        self.max_samples = max_samples

    def congestion(self, G, when):
        if not self.api_key:
            print("[tomtom] no TOMTOM_API_KEY set; using free-flow times")
            return {}
        edges = [(u, v, k, d) for u, v, k, d in G.edges(keys=True, data=True) if road_class(d) in BUSY_CLASSES]
        edges.sort(key=lambda e: -e[3].get("length", 0))
        out: dict[Edge, float] = {}
        with httpx.Client(timeout=10) as client:
            for u, v, k, d in edges[: self.max_samples]:
                lat = (G.nodes[u]["y"] + G.nodes[v]["y"]) / 2
                lon = (G.nodes[u]["x"] + G.nodes[v]["x"]) / 2
                try:
                    r = client.get(self.FLOW, params={"key": self.api_key, "point": f"{lat},{lon}", "unit": "KMPH"})
                    r.raise_for_status()
                    seg = r.json()["flowSegmentData"]
                except (httpx.HTTPError, KeyError, ValueError):
                    continue
                if seg.get("roadClosure"):
                    out[(u, v, k)] = math.inf
                elif seg.get("currentSpeed"):
                    out[(u, v, k)] = max(1.0, seg["freeFlowSpeed"] / max(seg["currentSpeed"], 1))
        return out
