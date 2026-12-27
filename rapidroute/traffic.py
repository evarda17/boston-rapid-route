"""Traffic conditions, as a multiplier on each street's free-flow travel time.

    congestion = 1.0   free flow
    congestion = 2.0   traffic takes twice as long
    congestion = inf   street closed (crash, construction, flooding)

Providers:
- TimeOfDayTraffic: typical weekday pattern by road class, no API needed.
- TomTomTraffic:    live flow tiles from TomTom (free key from my.tomtom.com).
- ManualTraffic:    set conditions by hand, for testing and "what if" scenarios.
"""
from __future__ import annotations

import json
import math
import os
import time
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

import httpx
import networkx as nx

from .graph import road_class

Edge = tuple  # (u, v, key)
USAGE_FILE = Path(__file__).resolve().parents[1] / "data" / "tomtom_usage.json"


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


# Weekday slowdown by hour on busy roads. Measured from MBTA bus trips when
# data/measured_rush.json exists (python -m scripts.measure_bus_rush); otherwise
# these rough estimates are used.
ESTIMATED_RUSH = {7: 1.5, 8: 1.8, 9: 1.4, 16: 1.5, 17: 1.9, 18: 1.6}
MEASURED_FILE = Path(__file__).resolve().parents[1] / "data" / "measured_rush.json"


def load_rush(path: Path = MEASURED_FILE) -> tuple[dict[int, float], str]:
    """Hourly slowdown factors and where they came from ("measured" or "estimated")."""
    try:
        hours = json.loads(Path(path).read_text())["hours"]
        rush = {int(h): max(1.0, float(v["median"])) for h, v in hours.items()}
        return {h: f for h, f in rush.items() if f > 1.0}, "measured"
    except (OSError, KeyError, ValueError, TypeError):
        return dict(ESTIMATED_RUSH), "estimated"


RUSH, RUSH_SOURCE = load_rush()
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
    """Live traffic from TomTom's vector flow tiles.

    One tile covers every road in a square of the city, so all of Boston is
    about 30 tiles per refresh instead of one request per street. Each road
    line carries `traffic_level` = current speed / free-flow speed (0 to 1);
    congestion = 1 / traffic_level. Lines are matched to our street segments
    by the nearest point within `match_m` meters.

    A usage counter (data/tomtom_usage.json) stops requests before the free
    monthly allowance is used up, and results are cached for `min_refresh_s`.
    """

    TILE = "https://api.tomtom.com/traffic/map/4/tile/flow/relative/{z}/{x}/{y}.pbf"

    def __init__(self, api_key: str | None = None, zoom: int = 13, match_m: float = 25.0,
                 monthly_budget: int = 150_000, min_refresh_s: float = 600,
                 usage_file: Path = USAGE_FILE):
        self.api_key = api_key or os.getenv("TOMTOM_API_KEY", "")
        self.zoom = zoom
        self.match_m = match_m
        self.monthly_budget = monthly_budget
        self.min_refresh_s = min_refresh_s
        self.usage_file = Path(usage_file)
        self._cache: tuple[float, dict] | None = None
        self.last_tiles = 0

    # ---- request budget ----
    def _usage(self) -> dict:
        month = datetime.now().strftime("%Y-%m")
        try:
            data = json.loads(self.usage_file.read_text())
        except (OSError, ValueError):
            data = {}
        return data if data.get("month") == month else {"month": month, "tiles": 0}

    def _record(self, n: int) -> None:
        data = self._usage()
        data["tiles"] += n
        self.usage_file.parent.mkdir(parents=True, exist_ok=True)
        self.usage_file.write_text(json.dumps(data))

    def remaining(self) -> int:
        return self.monthly_budget - self._usage()["tiles"]

    # ---- tiles ----
    def tiles_for(self, G) -> list[tuple[int, int]]:
        ys = [d["y"] for _, d in G.nodes(data=True)]
        xs = [d["x"] for _, d in G.nodes(data=True)]
        x0, y1 = lonlat_to_tile(min(xs), min(ys), self.zoom)
        x1, y0 = lonlat_to_tile(max(xs), max(ys), self.zoom)
        return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]

    def fetch_points(self, tiles) -> list[tuple[float, float, float]]:
        """Download tiles and return (lat, lon, traffic_level) for every road vertex."""
        import mapbox_vector_tile

        pts = []
        with httpx.Client(timeout=20) as client:
            for x, y in tiles:
                r = client.get(self.TILE.format(z=self.zoom, x=x, y=y), params={"key": self.api_key})
                if r.status_code == 429:
                    print("[tomtom] free limit reached (HTTP 429); stopping")
                    break
                r.raise_for_status()
                layer = mapbox_vector_tile.decode(r.content).get("Traffic flow", {})
                pts.extend(tile_points(layer, x, y, self.zoom))
        return pts

    def congestion(self, G, when):
        if not self.api_key:
            print("[tomtom] no TOMTOM_API_KEY set; using free-flow times")
            return {}
        if self._cache and time.time() - self._cache[0] < self.min_refresh_s:
            return self._cache[1]
        tiles = self.tiles_for(G)
        if len(tiles) > self.remaining():
            print(f"[tomtom] monthly budget would be exceeded ({self.remaining()} tiles left); skipping")
            return self._cache[1] if self._cache else {}
        pts = self.fetch_points(tiles)
        self._record(len(tiles))
        self.last_tiles = len(tiles)
        out = match_to_edges(G, pts, self.match_m)
        self._cache = (time.time(), out)
        return out


def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2 ** z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return x, y


def tile_points(layer: dict, tx: int, ty: int, z: int) -> list[tuple[float, float, float]]:
    """Convert a decoded tile layer (origin bottom-left) to (lat, lon, level) points."""
    extent = layer.get("extent", 4096)
    n = 2 ** z
    out = []
    for f in layer.get("features", []):
        level = f["properties"].get("traffic_level")
        if level is None:
            continue
        geom = f["geometry"]
        lines = geom["coordinates"] if geom["type"] == "MultiLineString" else [geom["coordinates"]]
        for line in lines:
            for px, py in line:
                gx = (tx + px / extent) / n
                gy = (ty + 1 - py / extent) / n
                lon = gx * 360 - 180
                lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * gy))))
                out.append((lat, lon, float(level)))
    return out


def match_to_edges(G, pts, match_m: float = 25.0) -> dict:
    """Give each street segment the traffic level of the nearest traffic point."""
    if not pts:
        return {}
    lat0 = pts[0][0]
    mx = 111_320 * math.cos(math.radians(lat0))
    my = 111_320
    cell = match_m
    grid: dict[tuple[int, int], list] = {}
    for lat, lon, level in pts:
        x, y = lon * mx, lat * my
        grid.setdefault((int(x // cell), int(y // cell)), []).append((x, y, level))
    out = {}
    for u, v, k in G.edges(keys=True):
        x = (G.nodes[u]["x"] + G.nodes[v]["x"]) / 2 * mx
        y = (G.nodes[u]["y"] + G.nodes[v]["y"]) / 2 * my
        cx, cy = int(x // cell), int(y // cell)
        best, best_d = None, match_m ** 2
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for px, py, level in grid.get((cx + dx, cy + dy), ()):
                    d = (px - x) ** 2 + (py - y) ** 2
                    if d <= best_d:
                        best, best_d = level, d
        if best is not None:
            out[(u, v, k)] = math.inf if best <= 0 else min(10.0, 1 / best) if best < 1 else 1.0
    return out
