"""How much of Boston can an ambulance reach within N minutes, midday vs. rush hour?

    python -m scripts.coverage_report            # 6-minute target
    python -m scripts.coverage_report --minutes 8
"""
import argparse
from datetime import datetime

from rapidroute import AMBULANCE, Router, TimeOfDayTraffic, best_new_site, coverage, load_boston
from rapidroute.api import load_stations


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=6.0)
    args = ap.parse_args()
    G = load_boston()
    r = Router(G, TimeOfDayTraffic(), AMBULANCE)
    stations = load_stations(router=r)
    target = args.minutes * 60
    print(f"{len(stations)} EMS stations, {G.number_of_nodes():,} intersections, target {args.minutes:g} min\n")
    for label, when in [("Weekday midday (1pm)", datetime(2026, 12, 21, 13)),
                        ("Weekday rush hour (5:30pm)", datetime(2026, 12, 21, 17, 30))]:
        r.refresh(when)
        c = coverage(r, stations, target)
        node, share = best_new_site(r, stations, target)
        d = G.nodes[node]
        print(f"{label}: {c['share']:.1%} of intersections reachable")
        print(f"  best spot for one extra unit: ({d['y']:.5f}, {d['x']:.5f}) -> {share:.1%}\n")


if __name__ == "__main__":
    main()
