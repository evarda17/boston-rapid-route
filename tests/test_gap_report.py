import numpy as np

from scripts.gap_report import area_table, corner_weights, station_busy


def test_calls_are_spread_over_each_areas_corners():
    w = corner_weights(["A", "A", "B", "B", "B", "B"], {"A": 10, "B": 40})
    assert list(w) == [5, 5, 10, 10, 10, 10]


def test_busier_stations_get_busier_ambulances_and_average_stays_put():
    T = np.array([[1, 1, 9, 9], [9, 9, 1, 1]], dtype=float)    # station 0 serves corners 0-1, station 1 serves 2-3
    load, busy = station_busy(T, [1, 1], np.array([30, 30, 10, 10.0]), bounds=(0, 1))
    assert list(load) == [60, 20]
    assert busy[0] > busy[1] and abs(busy.mean() - 0.5) < 1e-9


def test_busy_chance_is_capped():
    T = np.array([[1, 1], [9, 9]], dtype=float)
    _, busy = station_busy(T, [1, 1], np.array([50, 50.0]))
    assert busy.max() <= 0.85 and busy.min() >= 0.15


def test_area_table_counts_late_calls():
    areas = ["A", "A", "B"]
    w = corner_weights(areas, {"A": 100, "B": 50})
    rows = area_table(areas, {"A": 100, "B": 50}, {"A": 1000, "B": 1000}, {"A": 2},
                      np.array([0.9, 0.7, 0.5]), np.array([0.5, 0.5, 0.2]), w, np.array([0, 0, 0]), np.array([0.5]))
    a = next(r for r in rows if r["area"] == "A")
    b = next(r for r in rows if r["area"] == "B")
    assert a["likely_late_calls_a_year"] == 20 and b["likely_late_calls_a_year"] == 25
    assert a["calls_per_ambulance_based_here"] == 50 and b["calls_per_ambulance_based_here"] is None
    assert abs(a["share_of_city_late_calls"] + b["share_of_city_late_calls"] - 1) < 0.01
