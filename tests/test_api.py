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
