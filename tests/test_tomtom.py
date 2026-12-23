import math

from rapidroute import practice_grid
from rapidroute.traffic import TomTomTraffic, lonlat_to_tile, match_to_edges, tile_points

G = practice_grid(6)


def test_tile_for_downtown_boston():
    assert lonlat_to_tile(-71.06, 42.355, 13) == (2478, 3030)


def test_tile_points_roundtrip():
    x, y = lonlat_to_tile(-71.06, 42.355, 13)
    layer = {"extent": 4096, "features": [
        {"geometry": {"type": "LineString", "coordinates": [[2048, 2048], [2100, 2048]]},
         "properties": {"traffic_level": 0.5}}]}
    pts = tile_points(layer, x, y, 13)
    assert len(pts) == 2
    lat, lon, level = pts[0]
    assert abs(lat - 42.355) < 0.03 and abs(lon + 71.06) < 0.03 and level == 0.5


def test_match_to_edges_sets_congestion_on_nearest_segment():
    u, v, k = next(iter(G.edges(keys=True)))
    lat = (G.nodes[u]["y"] + G.nodes[v]["y"]) / 2
    lon = (G.nodes[u]["x"] + G.nodes[v]["x"]) / 2
    out = match_to_edges(G, [(lat, lon, 0.5), (lat + 1, lon + 1, 0.1)], match_m=25)
    assert out[(u, v, k)] == 2.0
    assert all(c == 2.0 for c in out.values())


def test_budget_guard_skips_requests(tmp_path):
    t = TomTomTraffic(api_key="x", monthly_budget=0, usage_file=tmp_path / "u.json")
    assert len(t.tiles_for(G)) >= 1
    assert t.congestion(G, None) == {}  # no budget left -> no request made
    assert t.remaining() == 0


def test_no_key_means_free_flow():
    assert TomTomTraffic(api_key="").congestion(G, None) == {}
