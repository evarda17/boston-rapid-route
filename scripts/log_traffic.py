"""Record one snapshot of live Boston traffic, summarized by street.

Runs every hour on GitHub (see .github/workflows/traffic-log.yml) and appends to
<out>/YYYY-MM-DD.csv.gz on the `traffic-data` branch, one row per named street
and road type:

    timestamp_utc, street, road_type, segments, mean_slowdown, p90_slowdown, closed

slowdown = travel time now / normal travel time (1.0 = free flow).

    TOMTOM_API_KEY=... python -m scripts.log_traffic --out traffic-data
"""
from __future__ import annotations

import argparse
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from rapidroute import TomTomTraffic, load_boston
from rapidroute.graph import road_class


def street_name(d: dict) -> str:
    n = d.get("name", "")
    if isinstance(n, list):
        n = n[0] if n else ""
    return n or "(unnamed)"


def summarize(G, congestion: dict, when: datetime) -> pd.DataFrame:
    rows = []
    for (u, v, k), c in congestion.items():
        d = G.edges[u, v, k]
        rows.append({"street": street_name(d), "road_type": road_class(d), "c": c})
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["closed"] = df["c"].apply(math.isinf)
    df.loc[df["closed"], "c"] = float("nan")
    out = df.groupby(["street", "road_type"]).agg(
        segments=("c", "size"), mean_slowdown=("c", "mean"),
        p90_slowdown=("c", lambda s: s.quantile(0.9)), closed=("closed", "sum")).reset_index()
    out.insert(0, "timestamp_utc", when.strftime("%Y-%m-%dT%H:%M:%SZ"))
    return out.round({"mean_slowdown": 3, "p90_slowdown": 3})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="traffic-data")
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    G = load_boston()
    live = TomTomTraffic(usage_file=out_dir / "usage.json", min_refresh_s=0)
    now = datetime.now(timezone.utc)
    cong = live.congestion(G, now)
    df = summarize(G, cong, now)
    if df.empty:
        print("No traffic data this run (no key, budget reached, or no matches).")
        return
    path = out_dir / f"{now:%Y-%m-%d}.csv.gz"
    df.to_csv(path, mode="a", header=not path.exists(), index=False, compression="gzip")
    busy = df[df["road_type"].isin(["motorway", "trunk", "primary", "secondary"])]
    print(f"{now:%Y-%m-%d %H:%M} UTC: {len(df)} streets logged, {live.last_tiles} tiles, "
          f"{live.remaining():,} tiles left this month")
    print(busy.sort_values("mean_slowdown", ascending=False).head(5).to_string(index=False))


if __name__ == "__main__":
    main()
