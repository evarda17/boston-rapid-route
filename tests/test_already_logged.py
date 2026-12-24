import gzip
from datetime import datetime, timezone

from scripts.already_logged import already_logged


def at(h, m=0, d=23):
    return datetime(2026, 12, d, h, m, tzinfo=timezone.utc)


def test_only_first_try_each_hour_is_needed(tmp_path):
    assert not already_logged(tmp_path, at(17))          # nothing saved yet
    head = "timestamp_utc,street\n"
    for text in (head + "2026-12-23T17:16:35Z,Main St\n", "2026-12-23T21:58:38Z,Main St\n"):
        with gzip.open(tmp_path / "2026-12-23.csv.gz", "at") as f:   # appended, like the logger
            f.write(text)
    assert already_logged(tmp_path, at(17, 52))
    assert already_logged(tmp_path, at(21, 59))
    assert not already_logged(tmp_path, at(18, 7))
    assert not already_logged(tmp_path, at(17, 7, d=24))
