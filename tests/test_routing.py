import math
from datetime import datetime

import networkx as nx
import pytest

from rapidroute import (AMBULANCE, CIVILIAN, ManualTraffic, Router, Station, TimeOfDayTraffic,
                        best_new_site, coverage, dispatch, practice_grid)

G = practice_grid(12)
GRID = {d["grid"]: n for n, d in G.nodes(data=True)}
A, B = GRID[(0, 0)], GRID[(11, 11)]


def test_route_matches_plain_dijkstra():
    r = Router(G, profile=CIVILIAN)
    route = r.route(A, B)
    expected = nx.dijkstra_path_length(G, A, B, weight=lambda u, v, d: min(e["travel_time"] for e in d.values()))
    assert route.seconds == pytest.approx(expected)


def test_fastest_route_uses_the_diagonal_trunk_road():
    route = Router(G, profile=CIVILIAN).route(A, B)
    assert all(G.nodes[n]["grid"][0] == G.nodes[n]["grid"][1] for n in route.nodes)


def test_ambulance_is_faster_than_civilian():
    assert Router(G, profile=AMBULANCE).route(A, B).seconds < Router(G, profile=CIVILIAN).route(A, B).seconds


def test_closed_road_forces_a_detour():
    base = Router(G, profile=CIVILIAN).route(A, B)
    first = (base.nodes[0], base.nodes[1], 0)
    detour = Router(G, ManualTraffic(closed={first}), CIVILIAN).route(A, B)
    assert detour.nodes[1] != base.nodes[1]
    assert detour.seconds > base.seconds


def test_congestion_hurts_ambulance_less_than_civilian():
    jam = {(u, v, k): 3.0 for u, v, k in G.edges(keys=True)}
    t = ManualTraffic(jam)
    amb = Router(G, t, AMBULANCE).route(A, B)
    civ = Router(G, t, CIVILIAN).route(A, B)
    assert amb.delay_seconds < civ.delay_seconds


def test_rush_hour_is_slower_than_midday():
    rush = Router(G, TimeOfDayTraffic(), CIVILIAN)
    rush.refresh(datetime(2026, 12, 21, 17, 30))  # Monday 5:30pm
    calm = Router(G, TimeOfDayTraffic(), CIVILIAN)
    calm.refresh(datetime(2026, 12, 21, 13, 0))
    assert rush.route(A, B).seconds > calm.route(A, B).seconds


def test_no_route_when_destination_is_cut_off():
    closed = {(u, v, k) for u, v, k in G.in_edges(B, keys=True)}
    with pytest.raises(nx.NetworkXNoPath):
        Router(G, ManualTraffic(closed=closed)).route(A, B)


def test_dispatch_picks_the_closest_station_by_time():
    r = Router(G)
    near = Station("near", GRID[(10, 10)])
    far = Station("far", GRID[(0, 11)])
    options = dispatch(r, B, [far, near])
    assert options[0].station.name == "near"
    assert options[0].eta_seconds < options[1].eta_seconds
    assert options[0].eta_seconds == pytest.approx(r.route(near.node, B).seconds)


def test_coverage_grows_with_more_time_and_new_site_helps():
    r = Router(G)
    s = [Station("corner", A)]
    short, longer = coverage(r, s, 60), coverage(r, s, 180)
    assert 0 < short["share"] < longer["share"] <= 1
    site, share = best_new_site(r, s, 60)
    assert share > short["share"]


def test_nearest_node():
    r = Router(G)
    d = G.nodes[B]
    assert r.nearest_node(d["y"], d["x"]) == B
