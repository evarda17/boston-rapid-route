"""Where is Boston's ambulance response gap?

Combines the model with real demand:
  * Boston EMS's 2024 call counts for each of its 12 neighborhood areas,
  * 2020 Census population by neighborhood (BPDA),
  * the city's neighborhood boundaries (downloaded at run time).

Each area's calls are spread evenly over its street corners. Each corner's calls are
given to the station that can reach it fastest, so every station gets a workload.
Ambulances at busier stations are busier: the citywide average stays at 50%, but a
station with twice the average calls per ambulance is busy about twice as often (capped).
Then the usual simulation gives, for every corner, the chance help arrives in time, and
for every area the number of calls a year that would likely wait longer than the target.

    python -m scripts.gap_report --boundaries data/neighborhoods.geojson

Writes docs/gap_report.json, docs/gap_table.md and docs/gap_map.png.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
AVERAGE_BUSY = 0.5
BUSY_RANGE = (0.15, 0.85)


def read_csv(name: str) -> list[dict]:
    with (ROOT / "data" / name).open() as f:
        return list(csv.DictReader(f))


def corner_weights(areas: list[str], calls: dict[str, float]) -> np.ndarray:
    """Calls a year at each corner: each area's calls split evenly over its corners."""
    areas = np.asarray(areas, dtype=object)
    w = np.zeros(len(areas))
    for a, c in calls.items():
        mask = areas == a
        if mask.any():
            w[mask] = c / mask.sum()
    return w


def station_busy(T: np.ndarray, units: list[int], weights: np.ndarray,
                 average: float = AVERAGE_BUSY, bounds=BUSY_RANGE) -> tuple[np.ndarray, np.ndarray]:
    """Calls a year each station is first in line for, and the busy chance of its ambulances."""
    units = np.asarray(units, dtype=float)
    first = np.argmin(T, axis=0)
    load = np.bincount(first, weights=weights, minlength=len(units))
    per_amb = load / units
    rel = per_amb / (load.sum() / units.sum())
    return load, np.clip(average * rel, *bounds)


def area_table(areas, calls, population, ambulances_in_area, chance8, chance6, weights, first, busy) -> list[dict]:
    areas = np.asarray(areas, dtype=object)
    late_total = float(((1 - chance8) * weights).sum())
    rows = []
    for a, c in sorted(calls.items(), key=lambda kv: -kv[1]):
        m = areas == a
        if not m.any():
            continue
        w = weights[m]
        on8 = float((chance8[m] * w).sum() / w.sum())
        on6 = float((chance6[m] * w).sum() / w.sum())
        late = c * (1 - on8)
        pop = population.get(a, 0)
        rows.append({
            "area": a, "calls_2024": int(c), "population_2020": int(pop),
            "calls_per_1000_residents": round(1000 * c / pop) if pop else None,
            "ambulances_based_here": int(ambulances_in_area.get(a, 0)),
            "calls_per_ambulance_based_here": round(c / ambulances_in_area[a]) if ambulances_in_area.get(a) else None,
            "busy_chance_of_first_station": round(float((busy[first[m]] * w).sum() / w.sum()), 2),
            "chance_within_8_min": round(on8, 3), "chance_within_6_min": round(on6, 3),
            "likely_late_calls_a_year": round(late),
            "share_of_city_late_calls": round(late / late_total, 3) if late_total else 0.0,
            "late_calls_per_1000_residents": round(1000 * late / pop, 1) if pop else None,
        })
    return rows


def best_spot_by_calls(router, totals, delay, nodes, weights, target_s, busy=AVERAGE_BUSY, sample=300, seed=11):
    """Where one more ambulance would prevent the most late calls a year."""
    rng = np.random.default_rng(seed)
    free = rng.random(totals.shape[0]) >= busy
    late = totals > target_s
    idx = {n: i for i, n in enumerate(nodes)}
    best, best_gain = None, -1.0
    for c in nodes[:: max(1, len(nodes) // sample)]:
        t = np.full(len(nodes), np.inf, dtype=np.float32)
        for n, s in router.times_from([c], cutoff_s=target_s).items():
            t[idx[n]] = s
        saved = sum(float(weights[late[d] & (t + delay[d] <= target_s)].sum()) for d in np.flatnonzero(free))
        gain = saved / totals.shape[0]
        if gain > best_gain:
            best, best_gain = c, gain
    return best, best_gain


def assign_areas(router, boundaries: Path, hood_to_area: dict[str, str]) -> list[str]:
    """EMS area of every street corner, from the neighborhood polygons."""
    import geopandas as gpd
    from shapely.geometry import Point

    g = gpd.read_file(boundaries).to_crs(4326)
    names = {k.lower(): k for k in hood_to_area}
    col = max((c for c in g.columns if c != "geometry"),
              key=lambda c: g[c].astype(str).str.lower().isin(names).sum())
    g["area"] = g[col].astype(str).str.lower().map(lambda v: hood_to_area.get(names.get(v, ""), None))
    unmatched = sorted(set(g.loc[g["area"].isna(), col].astype(str)))
    g = g.dropna(subset=["area"])[["area", "geometry"]]
    nodes = list(router.G.nodes)
    pts = gpd.GeoDataFrame(geometry=[Point(router.G.nodes[n]["x"], router.G.nodes[n]["y"]) for n in nodes], crs=4326)
    j = gpd.sjoin_nearest(pts.to_crs(26986), g.to_crs(26986), how="left")
    j = j[~j.index.duplicated()]
    if unmatched:
        print("  neighborhoods with no population row (left out):", unmatched)
    return list(j["area"]), g


def draw_gap_map(router, stations, polys, rows, path, best=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects
    from matplotlib.collections import LineCollection

    by = {r["area"]: r for r in rows}
    d = polys.dissolve("area").reset_index()
    d["late"] = d["area"].map(lambda a: by[a]["likely_late_calls_a_year"])
    G = router.G
    fig, ax = plt.subplots(figsize=(9, 9.5), dpi=140)
    d.plot(column="late", cmap="OrRd", ax=ax, edgecolor="white", linewidth=1.2, legend=True,
           legend_kwds={"shrink": 0.5, "pad": 0.02, "label": "Calls a year likely to wait more than 8 minutes"})
    xy = {n: (a["x"], a["y"]) for n, a in G.nodes(data=True)}
    ax.add_collection(LineCollection([(xy[u], xy[v]) for u, v in G.edges()], colors="#00000018", linewidths=0.25))
    ax.scatter([s.lon for s in stations], [s.lat for s in stations], marker="P", s=90, c="#14213d",
               edgecolors="white", linewidths=1, zorder=3, label="Ambulance station")
    if best:
        ax.scatter([best[1]], [best[0]], marker="*", s=260, c="#2a9d8f", edgecolors="white", zorder=4,
                   label="Best spot for one more ambulance")
    for _, r in d.iterrows():
        p = r.geometry.representative_point()
        row = by[r["area"]]
        ax.text(p.x, p.y, f"{r['area']}\n{row['likely_late_calls_a_year']:,} late\n{row['chance_within_8_min']:.0%} on time",
                fontsize=7.5, ha="center", va="center", zorder=5,
                path_effects=[patheffects.withStroke(linewidth=2.5, foreground="white")])
    ax.set_title("Where Boston's ambulance gap is\nWeekday rush hour, 2024 Boston EMS call volumes, 8-minute test",
                 loc="left", fontsize=12)
    ax.legend(loc="lower right", frameon=False)
    ax.set_aspect(1 / np.cos(np.radians(42.32)))
    ax.set_axis_off()
    fig.text(0.02, 0.01, "Model estimate, not official Boston EMS results. Calls: Boston EMS 2024 Vital Statistics. "
             "Boundaries: City of Boston (PDDL). Streets © OpenStreetMap contributors. Analysis © 2026 Eliza Vardanyan",
             fontsize=6.5, color="#555")
    fig.tight_layout(rect=(0, 0.025, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def table_md(rows, summary) -> str:
    out = ["| Area | Calls 2024 | Calls per 1,000 residents | Ambulances based here | Calls per ambulance based here | "
           "Chance within 8 min | Same, if every ambulance were 50% busy | Likely late calls a year | Share of city's late calls |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        out.append(f"| {r['area']} | {r['calls_2024']:,} | {r['calls_per_1000_residents']} | {r['ambulances_based_here']} | "
                   f"{r['calls_per_ambulance_based_here'] if r['calls_per_ambulance_based_here'] else 'none'} | "
                   f"{r['chance_within_8_min']:.0%} | {r.get('chance_within_8_min_if_same_busy', 0):.0%} | {r['likely_late_calls_a_year']:,} | {r['share_of_city_late_calls']:.0%} |")
    out.append(f"\nCitywide: {summary['likely_late_calls_a_year']:,} of {summary['calls']:,} calls a year likely wait "
               f"more than 8 minutes ({summary['chance_within_8_min_call_weighted']:.0%} on time, weighted by calls).")
    return "\n".join(out) + "\n"


def main():
    from scripts.response_report import TIMES, load_units
    from rapidroute import AMBULANCE, ResponseModel, Router, TimeOfDayTraffic, load_boston, simulate, travel_matrix

    ap = argparse.ArgumentParser()
    ap.add_argument("--boundaries", default=str(ROOT / "data" / "neighborhoods.geojson"))
    ap.add_argument("--out", default=str(ROOT / "docs"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

    calls = {r["ems_area"]: float(r["calls_2024"]) for r in read_csv("ems_calls_2024.csv")}
    pops = read_csv("neighborhood_population_2020.csv")
    hood_to_area = {r["neighborhood"]: r["ems_area"] for r in pops}
    population: dict[str, int] = {}
    for r in pops:
        population[r["ems_area"]] = population.get(r["ems_area"], 0) + int(r["population_2020"])

    r = Router(load_boston(), TimeOfDayTraffic(), AMBULANCE)
    r.refresh(TIMES["rush_hour"])
    stations, units = load_units(r, practice=False)
    nodes, T = travel_matrix(r, stations)
    areas, polys = assign_areas(r, Path(a.boundaries), hood_to_area)
    weights = corner_weights(areas, calls)
    first = np.argmin(T, axis=0)
    load, busy = station_busy(T, units, weights)

    with (ROOT / "data" / "stations.csv").open() as f:
        st_rows = list(csv.DictReader(f))
    st_area = [areas[nodes.index(s.node)] for s in stations]
    amb_in_area: dict[str, int] = {}
    for ar, u in zip(st_area, units):
        amb_in_area[ar] = amb_in_area.get(ar, 0) + u

    results = {}
    for label, b in (("same_busy_everywhere", AVERAGE_BUSY), ("busy_by_workload", busy)):
        totals, delay = simulate(T, units, ResponseModel(busy_prob=b), return_delay=True)
        c8 = (totals <= 480).mean(axis=0); c6 = (totals <= 360).mean(axis=0)
        results[label] = (totals, delay, c8, c6)

    totals, delay, c8, c6 = results["busy_by_workload"]
    rows = area_table(areas, calls, population, amb_in_area, c8, c6, weights, first, busy)
    _, _, u8, u6 = results["same_busy_everywhere"]
    flat = {x["area"]: x for x in area_table(areas, calls, population, amb_in_area, u8, u6, weights, first,
                                             np.full(len(units), AVERAGE_BUSY))}
    for x in rows:
        x["chance_within_8_min_if_same_busy"] = flat[x["area"]]["chance_within_8_min"]
        x["likely_late_calls_if_same_busy"] = flat[x["area"]]["likely_late_calls_a_year"]
    node, gain = best_spot_by_calls(r, totals, delay, nodes, weights, 480)
    bd = r.G.nodes[node]
    best_area = areas[nodes.index(node)]
    streets = sorted({str(e.get("name")) for _, _, e in r.G.edges(node, data=True) if e.get("name")})

    total_calls = float(weights.sum())
    report = {
        "question": "Where do the calls that likely wait more than 8 minutes come from, at weekday rush hour?",
        "calls_counted": int(total_calls),
        "summary": {
            "calls": int(total_calls),
            "chance_within_8_min_call_weighted": round(float((c8 * weights).sum() / total_calls), 3),
            "chance_within_6_min_call_weighted": round(float((c6 * weights).sum() / total_calls), 3),
            "chance_within_8_min_every_corner_equal": round(float(c8.mean()), 3),
            "likely_late_calls_a_year": round(float(((1 - c8) * weights).sum())),
            "if_busy_were_the_same_everywhere": {
                "chance_within_8_min_call_weighted": round(float((results["same_busy_everywhere"][2] * weights).sum() / total_calls), 3),
                "likely_late_calls_a_year": round(float(((1 - results["same_busy_everywhere"][2]) * weights).sum()))},
        },
        "stations": [{"name": s.name, "area": ar, "ambulances": u, "calls_first_in_line": round(float(l)),
                      "calls_per_ambulance": round(float(l) / u), "busy_chance": round(float(b), 2)}
                     for s, ar, u, l, b in sorted(zip(stations, st_area, units, load, busy), key=lambda z: -z[3] / z[2])],
        "areas": rows,
        "best_spot_for_one_more": {"lat": round(bd["y"], 5), "lon": round(bd["x"], 5), "area": best_area,
                                   "streets": streets, "late_calls_prevented_a_year": round(gain)},
        "assumptions": {
            "calls": "Boston EMS 2024 clinical incidents by area, spread evenly over each area's street corners",
            "busy": f"citywide average {AVERAGE_BUSY:.0%}; each station scaled by its calls per ambulance, kept within {BUSY_RANGE}",
            "time": "weekday 5:30 pm, rush-hour traffic measured from MBTA buses",
            "ambulances": f"{sum(units)} listed on boston.gov; Boston EMS reports peak staffing of 21",
        },
    }
    (out / "gap_report.json").write_text(json.dumps(report, indent=1) + "\n")
    (out / "gap_table.md").write_text(table_md(rows, report["summary"]))
    draw_gap_map(r, stations, polys, rows, out / "gap_map.png", (bd["y"], bd["x"]))
    print(table_md(rows, report["summary"]))
    print(json.dumps({k: report[k] for k in ("summary", "best_spot_for_one_more")}, indent=1))
    print(json.dumps(report["stations"][:6], indent=1))


if __name__ == "__main__":
    main()
