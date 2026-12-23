import os

os.environ["RAPIDROUTE_PRACTICE"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from rapidroute.api import G, app  # noqa: E402

client = TestClient(app)


def test_health():
    h = client.get("/api/health").json()
    assert h["ok"] and h["nodes"] == G.number_of_nodes()


def test_route_returns_geojson():
    ys = [d["y"] for _, d in G.nodes(data=True)]
    xs = [d["x"] for _, d in G.nodes(data=True)]
    r = client.get("/api/route", params={"from_lat": min(ys), "from_lon": min(xs),
                                         "to_lat": max(ys), "to_lon": max(xs)})
    assert r.status_code == 200
    f = r.json()
    assert f["geometry"]["type"] == "LineString" and f["properties"]["minutes"] > 0


def test_bad_vehicle():
    r = client.get("/api/route", params={"from_lat": 0, "from_lon": 0, "to_lat": 0, "to_lon": 0, "vehicle": "bike"})
    assert r.status_code == 400


def test_stations_file_is_complete():
    import csv
    from pathlib import Path
    rows = list(csv.DictReader((Path(__file__).parents[1] / "data" / "stations.csv").open()))
    assert len(rows) == 17
    for row in rows:
        lat, lon = float(row["lat"]), float(row["lon"])
        assert 42.22 < lat < 42.40 and -71.20 < lon < -71.00, row["name"]


def test_dispatch_and_coverage_endpoints():
    assert client.get("/api/health").json()["stations"] == 17
    d = client.get("/api/dispatch", params={"lat": 42.35, "lon": -71.06}).json()
    assert len(d) == 3 and d[0]["eta_min"] <= d[1]["eta_min"]
    c = client.get("/api/coverage", params={"minutes": 6}).json()
    assert 0 < c["share"] <= 1
