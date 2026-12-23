"""Check the TomTom key and look inside one live traffic tile over downtown Boston.

    TOMTOM_API_KEY=... python -m scripts.probe_tomtom
"""
import math
import os
import sys

import httpx
import mapbox_vector_tile

KEY = os.getenv("TOMTOM_API_KEY", "")
LAT, LON, Z = 42.3550, -71.0600, 13


def tile_xy(lat, lon, z):
    n = 2 ** z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return x, y


def main():
    if not KEY:
        sys.exit("TOMTOM_API_KEY is not set")
    x, y = tile_xy(LAT, LON, Z)
    url = f"https://api.tomtom.com/traffic/map/4/tile/flow/relative/{Z}/{x}/{y}.pbf"
    r = httpx.get(url, params={"key": KEY}, timeout=20)
    print(f"tile {Z}/{x}/{y}: HTTP {r.status_code}, {len(r.content)} bytes")
    if r.status_code != 200:
        print(r.text[:300])
        sys.exit(1)
    tile = mapbox_vector_tile.decode(r.content)
    for name, layer in tile.items():
        feats = layer["features"]
        print(f"layer '{name}': {len(feats)} features, extent {layer.get('extent')}")
        keys = sorted({k for f in feats for k in f["properties"]})
        print(f"  property names: {keys}")
        for f in feats[:3]:
            print(f"  example: {f['geometry']['type']} {f['properties']}")


if __name__ == "__main__":
    main()
