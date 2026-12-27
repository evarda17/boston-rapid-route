"""Realistic response times: what a 911 caller actually waits for.

Travel time alone makes coverage look too good. A real response is

    call handling   (answering, sorting and assigning the call)
  + turnout         (crew gets to the vehicle and rolls)
  + travel          from the nearest ambulance that is FREE right now

This simulates many calls. In each one, every ambulance has a chance of being
out on another call, and the two handling steps take a random but plausible
time. The result is, for every intersection, the chance that help arrives
within the target.

The settings are planning assumptions, not Boston EMS figures (see README).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .dispatch import Station
from .router import Router


@dataclass
class ResponseModel:
    call_handling_s: tuple = (45, 75, 150)   # shortest, most likely, longest
    turnout_s: tuple = (30, 60, 120)
    busy_prob: object = 0.50                 # chance an ambulance is on another call (one value, or one per station)
    draws: int = 600                         # simulated calls
    seed: int = 7


def travel_matrix(router: Router, stations: list[Station]) -> tuple[list, np.ndarray]:
    """Travel seconds from each station (rows) to each intersection (columns)."""
    nodes = list(router.G.nodes)
    idx = {n: i for i, n in enumerate(nodes)}
    T = np.full((len(stations), len(nodes)), np.inf, dtype=np.float32)
    for row, s in enumerate(stations):
        for n, t in router.times_from([s.node]).items():
            T[row, idx[n]] = t
    return nodes, T


def _draws(m: "ResponseModel", n_stations: int, units) -> tuple[np.ndarray, np.ndarray]:
    """Which stations have a free ambulance in each simulated call, and the handling delay."""
    rng = np.random.default_rng(m.seed)
    all_busy = np.asarray(m.busy_prob, dtype=float) ** np.asarray(units, dtype=float)
    free = rng.random((m.draws, n_stations)) >= all_busy
    delay = rng.triangular(*m.call_handling_s, m.draws) + rng.triangular(*m.turnout_s, m.draws)
    return free, delay


def simulate(T: np.ndarray, units: list[int], model: ResponseModel | None = None,
             return_delay: bool = False):
    """Total response seconds, one row per simulated call, one column per intersection.

    `units` is the number of ambulances at each station: a station can respond
    as long as at least one of its ambulances is free. `model.busy_prob` is one
    chance for every ambulance, or one per station. If every ambulance in the
    city is busy, the call counts as not reached (inf).
    """
    m = model or ResponseModel()
    free, delay = _draws(m, len(units), units)
    out = np.full((m.draws, T.shape[1]), np.inf, dtype=np.float32)
    for d in range(m.draws):
        if free[d].any():
            out[d] = T[free[d]].min(axis=0) + delay[d]
    return (out, delay) if return_delay else out


def best_extra_ambulance(router: Router, totals: np.ndarray, nodes: list, target_s: float,
                         model: ResponseModel | None = None, sample: int = 250) -> tuple[object, float]:
    """Where one more ambulance raises the average on-time chance the most: (node, gain)."""
    m = model or ResponseModel()
    rng = np.random.default_rng(m.seed + 1)
    free = rng.random(m.draws) >= m.busy_prob
    delay = rng.triangular(*m.call_handling_s, m.draws) + rng.triangular(*m.turnout_s, m.draws)
    late = totals > target_s
    idx = {n: i for i, n in enumerate(nodes)}
    best, best_gain = None, -1.0
    for c in nodes[:: max(1, len(nodes) // sample)]:
        t = np.full(len(nodes), np.inf, dtype=np.float32)
        for n, s in router.times_from([c], cutoff_s=target_s).items():
            t[idx[n]] = s
        saved = sum(int((late[d] & (t + delay[d] <= target_s)).sum()) for d in np.flatnonzero(free))
        gain = saved / totals.size
        if gain > best_gain:
            best, best_gain = c, gain
    return best, best_gain
