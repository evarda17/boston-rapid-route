"""Road network loading.

The real network comes from OpenStreetMap through OSMnx: every street is an
edge with a length (m), a road class and a free-flow travel time (s).
`practice_grid()` builds a small synthetic city with the same attributes, used
by the tests and for working offline.
"""
from __future__ import annotations

import math
from pathlib import Path

import networkx as nx

CACHE = Path(__file__).resolve().parents[1] / "data" / "boston_drive.graphml"

# Typical free-flow speeds (km/h) when OSM has no maxspeed tag.
DEFAULT_SPEEDS = {
    "motorway": 88, "motorway_link": 56, "trunk": 72, "trunk_link": 48,
    "primary": 48, "primary_link": 40, "secondary": 40, "secondary_link": 32,
    "tertiary": 40, "tertiary_link": 32, "residential": 32, "living_street": 16,
    "unclassified": 32, "service": 16,
}


def road_class(data: dict) -> str:
    hw = data.get("highway", "residential")
    return hw[0] if isinstance(hw, list) else hw


def load_boston(place: str = "Boston, Massachusetts, USA", cache: Path = CACHE, refresh: bool = False) -> nx.MultiDiGraph:
    """Download (once) and cache Boston's drivable street network."""
    import osmnx as ox  # heavy import, only needed for the real map

    if cache.exists() and not refresh:
        return ox.load_graphml(cache)
    G = ox.graph_from_place(place, network_type="drive", simplify=True)
    G = ox.routing.add_edge_speeds(G, hwy_speeds=DEFAULT_SPEEDS)
    G = ox.routing.add_edge_travel_times(G)
    cache.parent.mkdir(parents=True, exist_ok=True)
    ox.save_graphml(G, cache)
    return G


def practice_grid(n: int = 12, block_m: float = 120.0, lat0: float = 42.35, lon0: float = -71.07) -> nx.MultiDiGraph:
    """An n x n street grid around Boston's latitude.

    Every 4th street is a 'primary' arterial (48 km/h), the rest 'residential'
    (32 km/h). One diagonal 'trunk' road cuts across, so the fastest route is
    not always the shortest one, which is what routing tests need.
    """
    G = nx.MultiDiGraph(crs="epsg:4326")
    dlat = block_m / 111_320
    dlon = block_m / (111_320 * math.cos(math.radians(lat0)))
    for i in range(n):
        for j in range(n):
            G.add_node((i, j), y=lat0 + i * dlat, x=lon0 + j * dlon)

    def add(u, v, hw):
        length = block_m * (math.sqrt(2) if hw == "trunk" else 1)
        speed = DEFAULT_SPEEDS[hw]
        for a, b in ((u, v), (v, u)):
            G.add_edge(a, b, length=length, highway=hw, speed_kph=speed, travel_time=length / (speed / 3.6))

    for i in range(n):
        for j in range(n):
            if j + 1 < n:
                add((i, j), (i, j + 1), "primary" if i % 4 == 0 else "residential")
            if i + 1 < n:
                add((i, j), (i + 1, j), "primary" if j % 4 == 0 else "residential")
            if i == j and i + 1 < n:
                add((i, j), (i + 1, j + 1), "trunk")
    return nx.convert_node_labels_to_integers(G, label_attribute="grid")
