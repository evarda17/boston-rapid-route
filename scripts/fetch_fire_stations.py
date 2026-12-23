"""Download Boston fire station locations from Analyze Boston into data/fire_stations.csv.

    python -m scripts.fetch_fire_stations
"""
import csv
from pathlib import Path

import httpx

URL = ("https://gis.boston.gov/arcgis/rest/services/PublicSafety/OpenData/MapServer/2/query"
       "?where=1%3D1&outFields=*&outSR=4326&f=geojson")
OUT = Path(__file__).resolve().parents[1] / "data" / "fire_stations.csv"


def main():
    feats = httpx.get(URL, timeout=30).json()["features"]
    with OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "units", "address", "neighborhood", "lat", "lon", "type"])
        for ft in feats:
            p, (lon, lat) = ft["properties"], ft["geometry"]["coordinates"][:2]
            name = p.get("LOCNAME") or p.get("NAME") or p.get("STATION") or "Fire station"
            w.writerow([name, "", p.get("LOCCONTACT") or p.get("ADDRESS", ""), p.get("NEIGHBORHOOD", ""), lat, lon, "fire"])
    print(f"Saved {len(feats)} fire stations to {OUT}")


if __name__ == "__main__":
    main()
