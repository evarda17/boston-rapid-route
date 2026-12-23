"""Web API and map page.

    uvicorn rapidroute.api:app --reload          # real Boston map (downloads once)
    RAPIDROUTE_PRACTICE=1 uvicorn rapidroute.api:app   # small practice map, offline
"""
from __future__ import annotations

import csv
import os
import time
from pathlib import Path

import networkx as nx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .dispatch import Station, coverage, dispatch
from .graph import load_boston, practice_grid
from .router import AMBULANCE, CIVILIAN, FIRE_ENGINE, Router
from .traffic import TimeOfDayTraffic, TomTomTraffic

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {"ambulance": AMBULANCE, "fire_engine": FIRE_ENGINE, "civilian": CIVILIAN}
REFRESH_S = 120  # re-read traffic every 2 minutes

app = FastAPI(title="Rapid Route Boston")
G = practice_grid(20) if os.getenv("RAPIDROUTE_PRACTICE") else load_boston()
traffic = TomTomTraffic() if os.getenv("TOMTOM_API_KEY") else TimeOfDayTraffic()
routers = {name: Router(G, traffic, p) for name, p in PROFILES.items()}
_last_refresh = time.time()


def _router(vehicle: str) -> Router:
    global _last_refresh
    if vehicle not in routers:
        raise HTTPException(400, f"vehicle must be one of {list(routers)}")
    if time.time() - _last_refresh > REFRESH_S:
        for r in routers.values():
            r.refresh()
        _last_refresh = time.time()
    return routers[vehicle]


def load_stations(path: Path = ROOT / "data" / "stations.csv", router: Router | None = None) -> list[Station]:
    if not path.exists():
        return []
    r = router or routers["ambulance"]
    out = []
    with path.open() as f:
        for row in csv.DictReader(f):
            if row.get("lat") and row.get("lon"):
                lat, lon = float(row["lat"]), float(row["lon"])
                out.append(Station(row["name"], r.nearest_node(lat, lon), lat, lon))
    return out


STATIONS = load_stations()


def _geo(route, router: Router) -> dict:
    coords = [[router.G.nodes[n]["x"], router.G.nodes[n]["y"]] for n in route.nodes]
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {"minutes": round(route.minutes, 2), "km": round(route.meters / 1000, 2),
                           "traffic_delay_min": round(route.delay_seconds / 60, 2)}}


@app.get("/api/route")
def route(from_lat: float, from_lon: float, to_lat: float, to_lon: float, vehicle: str = "ambulance"):
    r = _router(vehicle)
    t0 = time.perf_counter()
    try:
        res = r.route(r.nearest_node(from_lat, from_lon), r.nearest_node(to_lat, to_lon))
    except nx.NetworkXNoPath as err:
        raise HTTPException(404, str(err))
    feat = _geo(res, r)
    feat["properties"]["compute_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return feat


@app.get("/api/dispatch")
def best_units(lat: float, lon: float, vehicle: str = "ambulance", top: int = 3):
    if not STATIONS:
        raise HTTPException(404, "No stations loaded: fill in data/stations.csv")
    r = _router(vehicle)
    opts = dispatch(r, r.nearest_node(lat, lon), STATIONS, top)
    return [{"station": o.station.name, "eta_min": round(o.eta_seconds / 60, 2)} for o in opts]


@app.get("/api/coverage")
def city_coverage(minutes: float = 6.0, vehicle: str = "ambulance"):
    if not STATIONS:
        raise HTTPException(404, "No stations loaded: fill in data/stations.csv")
    return coverage(_router(vehicle), STATIONS, minutes * 60)


@app.get("/api/health")
def health():
    return {"ok": True, "nodes": G.number_of_nodes(), "edges": G.number_of_edges(),
            "stations": len(STATIONS), "traffic": type(traffic).__name__}


@app.get("/")
def index():
    return FileResponse(ROOT / "rapidroute" / "static" / "index.html")
