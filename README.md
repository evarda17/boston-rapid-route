# Boston traffic log

Hourly snapshots of live Boston traffic, recorded automatically by the
"Log Boston traffic" workflow on the main branch.

- One file per day: `YYYY-MM-DD.csv.gz`
- One row per named street and road type per hour
- `mean_slowdown` / `p90_slowdown` = travel time now ÷ normal travel time (1.0 = free flow)
- `closed` = number of segments reported closed
- `usage.json` tracks TomTom tiles used this month (the logger stops before the free limit)

Traffic data © TomTom. Street network © OpenStreetMap contributors.
