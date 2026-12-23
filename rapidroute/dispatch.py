"""Which unit should go, and how well is the city covered?

- dispatch(): rank stations by live ETA to an incident (one reverse search,
  not one search per station).
- coverage(): share of the street network reachable within a time target,
  for example Boston EMS's 6-minute goal for Priority 1 calls.
- best_new_site(): the location that adds the most coverage if one more unit
  is posted there (a greedy maximal covering location step).
"""
from __future__ import annotations

from dataclasses import dataclass

from .router import Router


@dataclass
class Station:
    name: str
    node: object
    lat: float = 0.0
    lon: float = 0.0


@dataclass
class DispatchOption:
    station: Station
    eta_seconds: float


def dispatch(router: Router, incident_node, stations: list[Station], top: int = 3) -> list[DispatchOption]:
    times = router.times_to(incident_node)
    options = [DispatchOption(s, times[s.node]) for s in stations if s.node in times]
    return sorted(options, key=lambda o: o.eta_seconds)[:top]


def coverage(router: Router, stations: list[Station], target_s: float) -> dict:
    times = router.times_from([s.node for s in stations], cutoff_s=target_s)
    total = router.G.number_of_nodes()
    return {"covered_nodes": len(times), "total_nodes": total, "share": len(times) / total if total else 0.0}


def best_new_site(router: Router, stations: list[Station], target_s: float, candidates: list | None = None,
                  sample: int = 200) -> tuple[object, float]:
    """Return (node, coverage share) for the single best extra posting location."""
    covered = set(router.times_from([s.node for s in stations], cutoff_s=target_s))
    nodes = list(router.G.nodes)
    candidates = candidates or nodes[:: max(1, len(nodes) // sample)]
    best, best_gain = None, -1
    for c in candidates:
        reach = set(router.times_from([c], cutoff_s=target_s))
        gain = len(reach - covered)
        if gain > best_gain:
            best, best_gain = c, gain
    share = (len(covered) + best_gain) / len(nodes)
    return best, share
