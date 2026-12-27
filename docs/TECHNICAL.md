# Technical guide

For the plain-language overview, see the [project page](../README.md).

## How it works

1. **Street network.** Boston's drivable streets come from OpenStreetMap (via OSMnx). Each street segment has a length, a road type and a normal travel time.
2. **Traffic.** Each segment gets a congestion factor (1.0 = clear, 2.0 = twice as slow, closed = never used). It comes from one of:
   - live speeds from TomTom's traffic map tiles (free key), or
   - a weekday pattern by hour, measured from MBTA bus trips (`data/measured_rush.json`), when there's no key.
3. **Vehicle profile.** Ambulances can safely go a bit faster than normal traffic on main roads, and traffic partly clears for lights and sirens (`clearance`, 0 to 1). Fire engines are heavier and slower. A regular car is included for comparison.
4. **Search.** A* finds the fastest route. Its straight-line time estimate never overestimates, so the result is the true fastest route under the current conditions.
5. **Refresh.** Traffic is re-read every 2 minutes, so routes reflect current conditions.

**Segment travel time** = normal time ÷ vehicle speed factor × (1 + (congestion − 1) × (1 − clearance))

## Quick start

```bash
git clone https://github.com/evarda17/boston-rapid-route.git
cd boston-rapid-route
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

uvicorn rapidroute.api:app --reload      # downloads Boston's streets once (~1 min)
```

Open http://localhost:8000, tap a start point and a destination, and compare ambulance vs. regular-car times.

To work offline on a small practice map: `RAPIDROUTE_PRACTICE=1 uvicorn rapidroute.api:app --reload`

For live traffic, add a free key from my.tomtom.com: `export TOMTOM_API_KEY=...`

TomTom is used only live, for the route you ask for. Nothing from TomTom is saved, and no saved results or reports are built from it, because TomTom's terms (sections 11.4 and 11.6.1) don't allow storing results or building derived data. Rush-hour slowdowns in the reports come from open data instead: MBTA bus arrival and departure times (MassDOT, CC0), measured with `python -m scripts.measure_bus_rush`, and later MassDOT's highway travel-time and incidents feeds.

**How the bus measurement works.** For each weekday bus trip (holidays left out), take the actual time between two consecutive timepoints. For every stretch of road and hour with at least 8 trips, take the median, and divide by that stretch's median at quiet hours (5 to 7 am and 9 to 11 pm). The hourly factor is the median over all stretches (about 1,500 per daytime hour). Only these summary numbers are saved. The workflow *Measure rush hour from MBTA buses* reruns it.

## Coverage report

```bash
python -m scripts.coverage_report --minutes 6
```

Prints the share of Boston's intersections an ambulance can reach from the nearest EMS station within the target, at weekday midday and at rush hour, plus the single best spot for one extra unit.

## Realistic response report

```bash
python -m scripts.response_report
```

Simulates 600 calls against every intersection, adding call handling, crew turnout and busy ambulances to the drive time. Writes the map and numbers in this folder. Settings live in `ResponseModel` (`rapidroute/response.py`):

| Setting | Value | Basis |
|---|---|---|
| Call handling | 45 to 150 s, usually about 75 | planning assumption |
| Crew turnout | 30 to 120 s, usually about 60 | planning assumption |
| Chance an ambulance is busy | 50% | 166,422 responses in 2024 is about 19 an hour; at an assumed 40 minutes each, about 13 of 24 to 26 ambulances are out at any time |
| Traffic | slowdown by hour: full on main roads, half on side streets | measured from MBTA buses, Sep to Nov 2026 |
| Ambulances per station | units listed for each station | Boston.gov (see `data/SOURCES.md`) |

A station can respond as long as one of its ambulances is free. If every ambulance is busy, the call counts as not reached.

## API

| Endpoint | What it returns |
|---|---|
| `GET /api/route?from_lat=&from_lon=&to_lat=&to_lon=&vehicle=ambulance` | Fastest route as GeoJSON, with minutes, km and traffic delay |
| `GET /api/dispatch?lat=&lon=` | The 3 stations with the shortest live ETA |
| `GET /api/coverage?minutes=6` | Share of the street network reachable in that time |
| `GET /api/health` | Map size, stations loaded, traffic source |

## Speed

`python benchmark.py` runs 100 random routes. On the 6,400-intersection practice grid:

| Method | Median | 95th percentile |
|---|---|---|
| A* (used by the app) | 4.8 ms | 16.4 ms |
| Dijkstra | 7.1 ms | 13.4 ms |

Run `python benchmark.py --boston` for the real network. Both are fast enough to re-route on every traffic update. For city-wide coverage maps, the next step is a precomputed speed-up such as contraction hierarchies.

## Tests

```bash
pytest -q
```

The tests check that routes match a plain shortest-path search, that closed streets force a detour, that ambulances are delayed less by traffic than cars, that rush hour is slower than midday, that dispatch picks the station with the fastest ETA (not the nearest), and that coverage grows with time.

## Project structure

```
rapidroute/
  response.py   call handling, turnout, busy ambulances, best extra location
  graph.py      Boston street network (OpenStreetMap) and a practice grid
  traffic.py    measured hourly pattern, TomTom live traffic, manual scenarios
  router.py     vehicle profiles and the A* fastest-route search
  dispatch.py   station ranking, coverage, best new posting location
  api.py        web API
  static/       map page (Leaflet)
data/
  stations.csv  Boston's 17 EMS stations (see data/SOURCES.md)
scripts/        coverage report, fire station download
benchmark.py    routing speed test
tests/          unit and API tests
```
