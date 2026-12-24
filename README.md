# Rapid Route Boston

Fastest-route planning and coverage analysis for emergency vehicles in Boston, using live traffic when it's available.

> **Status: early build.** A research and portfolio project, not a dispatch system. Real emergency dispatch runs on certified systems.

## The question

Boston EMS aims to reach the most urgent (Priority 1) calls within **6 minutes**. In 2022 the median was **7.07 minutes**, across 17 stations today ([Boston EMS Vital Stats](https://www.boston.gov/sites/default/files/file/2025/07/Boston%20EMS%202024%20Vital%20Stats.pdf)). This project asks:

1. **Routing:** what is the fastest route for an ambulance right now, given traffic and closed streets?
2. **Dispatch:** which station can actually get there first? The closest one on the map isn't always the fastest.
3. **Coverage:** how much of the city can be reached within 6 minutes, and how does that change at rush hour?
4. **Planning:** if one more unit could be posted somewhere, where would it help the most?

## How it works

1. **Street network.** Boston's drivable streets come from OpenStreetMap (via OSMnx). Each street segment has a length, a road type and a normal travel time.
2. **Traffic.** Each segment gets a congestion factor (1.0 = clear, 2.0 = twice as slow, closed = never used). It comes from one of:
   - live speeds from TomTom's traffic map tiles (free key), or
   - a typical weekday rush-hour pattern when there's no key.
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

## Coverage report

```bash
python -m scripts.coverage_report --minutes 6
```

Prints the share of Boston's intersections an ambulance can reach from the nearest EMS station within the target, at weekday midday and at rush hour, plus the single best spot for one extra unit.

## Live traffic log

Once an hour, a GitHub workflow downloads TomTom's live traffic for Boston (about 30 map tiles), matches it to the street network and saves a per-street summary to the [`traffic-data`](../../tree/traffic-data) branch. After a few weeks this gives measured rush-hour slowdowns to replace the estimated ones. It uses about 22,000 tiles a month, well inside TomTom's free allowance, and a built-in counter stops it before the limit. GitHub often delays or skips scheduled runs, so the workflow tries four times an hour and keeps only the first snapshot.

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
  graph.py      Boston street network (OpenStreetMap) and a practice grid
  traffic.py    rush-hour pattern, TomTom live traffic, manual scenarios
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

## Roadmap

- [x] Fastest-route search with vehicle profiles and closures
- [x] Rush-hour traffic pattern and TomTom live traffic adapter
- [x] Dispatch ranking, coverage, best new posting site
- [x] Boston's 17 EMS stations from Boston.gov, geocoded (`data/stations.csv`)
- [ ] Fire stations from Analyze Boston (`python -m scripts.fetch_fire_stations`)
- [ ] 6-minute coverage map by neighborhood, rush hour vs. off-peak
- [ ] Compare predicted vs. reported response times where public data allows
- [x] Live traffic from TomTom flow tiles, with a monthly usage limit
- [x] Hourly traffic log (`traffic-data` branch)
- [ ] Replace estimated rush-hour numbers with measured ones
- [ ] Live incident layer (crashes, closures) on the map
- [ ] Faster city-wide analysis (contraction hierarchies)

---

Map data © OpenStreetMap contributors. Made by [Eliza Vardanyan](https://www.linkedin.com/in/eliza-vardanyan) in Boston.
