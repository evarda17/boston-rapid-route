"""Realistic coverage of Boston: the chance an ambulance arrives in time.

    python -m scripts.response_report              # real Boston map
    python -m scripts.response_report --practice   # small practice map

Writes docs/response_report.json and docs/coverage_map.png.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import patheffects
from matplotlib.collections import LineCollection

from rapidroute.traffic import RUSH_SOURCE
from rapidroute import (AMBULANCE, ResponseModel, Router, Station, TimeOfDayTraffic, best_extra_ambulance,
                        load_boston, practice_grid, simulate, travel_matrix)

ROOT = Path(__file__).resolve().parents[1]
LABELS = {"Downtown": (42.3575, -71.0600), "East Boston": (42.3860, -71.0100), "Charlestown": (42.3790, -71.0610),
          "South Boston": (42.3335, -71.0330), "Allston / Brighton": (42.3520, -71.1450), "Fenway": (42.3440, -71.0950),
          "Roxbury": (42.3230, -71.0880), "Dorchester": (42.3010, -71.0680), "Jamaica Plain": (42.3110, -71.1150),
          "Mattapan": (42.2770, -71.0930), "Roslindale": (42.2880, -71.1300), "West Roxbury": (42.2800, -71.1580),
          "Hyde Park": (42.2560, -71.1200)}
TIMES = {"midday": datetime(2027, 1, 6, 13), "rush_hour": datetime(2027, 1, 6, 17, 30)}


def load_units(router: Router, practice: bool) -> tuple[list[Station], list[int]]:
    if practice:
        picks = [0, len(router.G) // 2, len(router.G) - 1]
        return [Station(f"P{i}", n, router.G.nodes[n]["y"], router.G.nodes[n]["x"]) for i, n in enumerate(picks)], [1, 1, 1]
    stations, units = [], []
    with (ROOT / "data" / "stations.csv").open() as f:
        for row in csv.DictReader(f):
            lat, lon = float(row["lat"]), float(row["lon"])
            stations.append(Station(row["name"], router.nearest_node(lat, lon), lat, lon))
            units.append(len(row["units"].split()))
    return stations, units


def summary(totals: np.ndarray, T: np.ndarray, target_s: float) -> dict:
    on_time = (totals <= target_s).mean(axis=0)
    return {
        "travel_time_only_share": round(float((T.min(axis=0) <= target_s).mean()), 4),
        "average_chance_on_time": round(float(on_time.mean()), 4),
        "share_reached_9_times_in_10": round(float((on_time >= 0.9).mean()), 4),
        "share_less_than_half_the_time": round(float((on_time < 0.5).mean()), 4),
    }


def draw_map(router, stations, chance, target_min, path, labels=None):
    G = router.G
    xy = {n: (d["x"], d["y"]) for n, d in G.nodes(data=True)}
    pts = np.array(list(xy.values()))
    fig, ax = plt.subplots(figsize=(9, 9), dpi=140)
    ax.add_collection(LineCollection([(xy[u], xy[v]) for u, v in G.edges()], colors="#d5d9e0", linewidths=0.35, zorder=1))
    sc = ax.scatter(pts[:, 0], pts[:, 1], c=chance * 100, cmap="RdYlBu", vmin=0, vmax=100,
                    s=4 if len(pts) > 3000 else 40, linewidths=0, zorder=2)
    ax.scatter([s.lon for s in stations], [s.lat for s in stations], marker="P", s=95, c="#14213d",
               edgecolors="white", linewidths=1, zorder=3, label="Ambulance station")
    for name, (lat, lon) in (labels or {}).items():
        ax.text(lon, lat, name, fontsize=9, weight="bold", ha="center", va="center", color="#111", zorder=4,
                path_effects=[patheffects.withStroke(linewidth=3, foreground="white")])
    cb = fig.colorbar(sc, ax=ax, shrink=0.55, pad=0.02)
    cb.set_label(f"Chance (%) that help arrives within {target_min:g} minutes of the call")
    ax.set_title(f"Who can count on an ambulance within {target_min:g} minutes?\n"
                 f"Weekday rush hour, {RUSH_SOURCE} traffic. Blue = very likely, red = unlikely.",
                 loc="left", fontsize=12)
    ax.legend(loc="lower right", frameon=False)
    ax.set_aspect(1 / np.cos(np.radians(pts[:, 1].mean())))
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    fig.text(0.02, 0.01, "Model estimate, not official Boston EMS data.  Map data © OpenStreetMap contributors.  "
             "Analysis © 2026 Eliza Vardanyan", fontsize=7.5, color="#555")
    fig.tight_layout(rect=(0, 0.025, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--practice", action="store_true")
    ap.add_argument("--minutes", type=float, default=8.0, help="target shown on the map")
    ap.add_argument("--out", default=str(ROOT / "docs"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    r = Router(practice_grid() if a.practice else load_boston(), TimeOfDayTraffic(), AMBULANCE)
    stations, units = load_units(r, a.practice)
    model = ResponseModel()
    report = {"stations": len(stations), "ambulances": sum(units), "intersections": r.G.number_of_nodes(),
              "assumptions": {"call_handling_s": model.call_handling_s, "turnout_s": model.turnout_s,
                              "busy_chance": model.busy_prob, "traffic": ("measured from MBTA bus trips (MassDOT open data, CC0)" if RUSH_SOURCE == "measured" else "estimated weekday pattern, not measured")}}
    for label, when in TIMES.items():
        r.refresh(when)
        nodes, T = travel_matrix(r, stations)
        totals = simulate(T, units, model)
        block = {"median_response_min": round(float(np.median(totals)) / 60, 2),
                 "median_travel_min_nearest_station": round(float(np.median(T.min(axis=0))) / 60, 2)}
        for m in (6.0, a.minutes):
            block[f"within_{m:g}_min"] = summary(totals, T, m * 60)
        report[label] = block
    target = a.minutes * 60                                   # still at rush hour
    report["rush_hour_if_ambulances_are_busy"] = {}
    for b in (0.0, 0.3, 0.5, 0.6):
        t = simulate(T, units, ResponseModel(busy_prob=b))
        report["rush_hour_if_ambulances_are_busy"][f"{b:.0%}"] = {
            "median_response_min": round(float(np.median(t)) / 60, 2),
            "average_chance_on_time": round(float((t <= target).mean()), 4)}
    node, gain = best_extra_ambulance(r, totals, nodes, target, model)
    d = r.G.nodes[node]
    names = sorted({str(e.get("name")) for _, _, e in r.G.edges(node, data=True) if e.get("name")})
    report["best_spot_for_one_more"] = {"lat": round(d["y"], 5), "lon": round(d["x"], 5), "streets": names,
                                        "gain_in_average_chance": round(gain, 4)}
    chance = (totals <= target).mean(axis=0)
    draw_map(r, stations, chance, a.minutes, out / "coverage_map.png",
             None if a.practice else LABELS)
    (out / "response_report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
