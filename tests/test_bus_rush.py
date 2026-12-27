import json

import pandas as pd

from rapidroute.traffic import load_rush
from scripts.measure_bus_rush import segment_times, summarize


def _trips(day, hour, minutes, n):
    """n buses on route 1 between timepoints A and B, leaving at `hour`, taking `minutes`."""
    rows = []
    for i in range(n):
        start = pd.Timestamp("1900-01-01") + pd.Timedelta(hours=hour, minutes=i)
        for order, tp, t in [(1, "A", start), (2, "B", start + pd.Timedelta(minutes=minutes))]:
            rows.append({"service_date": day, "route_id": "1", "direction_id": "0",
                         "half_trip_id": f"{day}-{hour}-{i}", "time_point_id": tp, "time_point_order": order,
                         "actual": t.strftime("%Y-%m-%dT%H:%M:%SZ")})
    return rows


def test_rush_hour_is_measured_against_quiet_hours():
    rows = _trips("2026-10-06", 5, 10, 10) + _trips("2026-10-06", 22, 10, 10) + _trips("2026-10-06", 8, 15, 10)
    res = summarize(segment_times(pd.DataFrame(rows)))
    assert res["hours"][8]["median"] == 1.5
    assert res["hours"][5]["median"] == 1.0


def test_weekends_and_holidays_are_left_out():
    rows = _trips("2026-10-10", 8, 30, 10) + _trips("2026-11-26", 8, 30, 10)   # a Saturday and Thanksgiving
    assert segment_times(pd.DataFrame(rows)).empty


def test_too_few_trips_are_not_counted():
    rows = _trips("2026-10-06", 5, 10, 10) + _trips("2026-10-06", 8, 20, 3)
    assert 8 not in summarize(segment_times(pd.DataFrame(rows)))["hours"]


def test_model_uses_measured_file_when_present(tmp_path):
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"hours": {"8": {"median": 1.3}, "12": {"median": 0.98}}}))
    rush, src = load_rush(f)
    assert src == "measured" and rush == {8: 1.3}
    rush, src = load_rush(tmp_path / "missing.json")
    assert src == "estimated" and rush[8] == 1.8
