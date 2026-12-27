"""Measure weekday rush-hour slowdowns from MBTA bus arrival and departure times.

Source: "MBTA Bus Arrival Departure Times 2026", MassDOT open data portal (CC0).
For every bus trip we take the actual time between two consecutive timepoints on
the same route. For each stretch of road we compare its typical travel time in each
hour with its typical time in quiet hours (5-6 am and 9-11 pm). The result is how
much slower that stretch is at, say, 8 am than when the roads are quiet.

The output, data/measured_rush.json, holds one slowdown factor per weekday hour
(the median over every stretch of road with enough trips), plus the 25th and 75th
percentiles so the spread is visible. Only these summary numbers are saved.

    python -m scripts.measure_bus_rush path/to/MBTA_Bus_Arrival_Departure_Times_2026.zip
    python -m scripts.measure_bus_rush data_folder_with_csvs/ --months 2026-09 2026-10 2026-11
"""
from __future__ import annotations

import argparse
import io
import json
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

QUIET_HOURS = {5, 6, 21, 22}
MIN_TRIPS = 8          # per stretch of road and hour, so one odd trip can't move the number
COLS = ["service_date", "route_id", "direction_id", "half_trip_id", "time_point_id",
        "time_point_order", "actual"]
# Weekday holidays in 2026 when traffic looks like a weekend
HOLIDAYS = {date(2026, m, d) for m, d in [(1, 1), (1, 19), (2, 16), (4, 20), (5, 25), (6, 19), (7, 3),
                                          (9, 7), (10, 12), (11, 11), (11, 26), (11, 27), (12, 24), (12, 25)]}


def _times(col: pd.Series) -> pd.Series:
    """Actual times as seconds after the service day started.

    The file writes them as 1900-01-01 plus the time of day; trips after midnight
    roll into 1900-01-02, which this keeps in order."""
    t = pd.to_datetime(col, errors="coerce", utc=True)
    return (t - pd.Timestamp("1900-01-01", tz="UTC")).dt.total_seconds()


def segment_times(df: pd.DataFrame) -> pd.DataFrame:
    """One row per bus travelling between two consecutive timepoints: stretch, hour, seconds."""
    df = df[[c for c in COLS if c in df.columns]].dropna(subset=["actual", "half_trip_id"])
    days = pd.to_datetime(df["service_date"], errors="coerce")
    keep = (days.dt.weekday < 5) & ~days.dt.date.isin(HOLIDAYS)
    df = df[keep].copy()
    df["sec"] = _times(df["actual"])
    df = df.dropna(subset=["sec"]).sort_values(["service_date", "half_trip_id", "time_point_order"])
    nxt = df.groupby(["service_date", "half_trip_id"], sort=False).shift(-1)
    seg = pd.DataFrame({
        "stretch": df["route_id"].astype(str) + "|" + df["direction_id"].astype(str) + "|"
                   + df["time_point_id"].astype(str) + ">" + nxt["time_point_id"].astype(str),
        "hour": (df["sec"] // 3600 % 24).astype("Int64"),
        "secs": nxt["sec"] - df["sec"],
    })
    seg = seg[nxt["time_point_id"].notna() & (seg["secs"] > 20) & (seg["secs"] < 3600)]
    return seg


def summarize(seg: pd.DataFrame) -> dict:
    g = seg.groupby(["stretch", "hour"])["secs"].agg(["median", "size"]).reset_index()
    g = g[g["size"] >= MIN_TRIPS]
    base = g[g["hour"].isin(QUIET_HOURS)].groupby("stretch")["median"].median().rename("quiet")
    g = g.join(base, on="stretch").dropna(subset=["quiet"])
    g["slow"] = g["median"] / g["quiet"]
    hours = {}
    for h, part in g.groupby("hour"):
        s = part["slow"].to_numpy()
        hours[int(h)] = {"median": round(float(np.median(s)), 3), "p25": round(float(np.percentile(s, 25)), 3),
                         "p75": round(float(np.percentile(s, 75)), 3), "stretches": int(len(s))}
    return {"source": "MBTA Bus Arrival Departure Times 2026, MassDOT open data portal (CC0)",
            "method": "weekday bus travel time between consecutive timepoints, by hour, divided by the same "
                      "stretch's quiet-hour time (5-6 am, 9-11 pm); median over stretches",
            "quiet_hours": sorted(QUIET_HOURS), "stretches_compared": int(g["stretch"].nunique()),
            "bus_trips_used": int(len(seg)), "hours": dict(sorted(hours.items()))}


def _csvs(src: Path, months: list[str] | None):
    def wanted(name: str) -> bool:
        return name.lower().endswith(".csv") and (not months or any(m in name.replace("_", "-") for m in months))
    if src.is_dir():
        for p in sorted(src.rglob("*.csv")):
            if wanted(p.name):
                yield p.name, p.open("rb")
    else:
        with zipfile.ZipFile(src) as z:
            for n in sorted(z.namelist()):
                if wanted(n):
                    yield n, io.BufferedReader(z.open(n))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="the 2026 zip file, or a folder of its monthly CSV files")
    ap.add_argument("--months", nargs="*", help="only these months, e.g. 2026-09 2026-10")
    ap.add_argument("--out", default="data/measured_rush.json")
    a = ap.parse_args()
    parts = []
    for name, fh in _csvs(Path(a.source), a.months):
        for chunk in pd.read_csv(fh, usecols=lambda c: c in COLS, chunksize=2_000_000, dtype=str):
            parts.append(segment_times(chunk))
        print(f"  read {name}")
    if not parts:
        raise SystemExit("no matching CSV files found")
    res = summarize(pd.concat(parts, ignore_index=True))
    res["months"] = a.months or "all in file"
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
    for h, v in res["hours"].items():
        print(f"  {h:>2}:00  {v['median']:.2f}x slower  ({v['stretches']} stretches)")


if __name__ == "__main__":
    main()
