"""Say whether this hour's traffic snapshot is already saved.

GitHub often delays or skips scheduled runs, so the workflow tries several times
an hour. This check lets only the first successful try in each UTC hour record a
snapshot. It uses only the standard library, so skipped runs finish in seconds.

    python scripts/already_logged.py traffic-data   # prints "true" or "false"
"""
from __future__ import annotations

import csv
import gzip
import sys
from datetime import datetime, timezone
from pathlib import Path


def already_logged(folder: Path, now: datetime) -> bool:
    path = folder / f"{now:%Y-%m-%d}.csv.gz"
    if not path.exists():
        return False
    hour = f"{now:%Y-%m-%dT%H:}"
    with gzip.open(path, "rt", newline="") as f:
        return any(row["timestamp_utc"].startswith(hour) for row in csv.DictReader(f))


if __name__ == "__main__":
    print(str(already_logged(Path(sys.argv[1]), datetime.now(timezone.utc))).lower())
