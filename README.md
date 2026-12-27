# Rapid Route Boston

**When someone in Boston calls 911, how likely is an ambulance to reach them in time, and what would improve those odds?**

A data project by [Eliza Vardanyan](https://www.linkedin.com/in/eliza-vardanyan).

![Map of Boston showing the chance an ambulance arrives within 8 minutes at rush hour. Downtown is mostly blue (very likely). Parts of West Roxbury, Hyde Park, Brighton and East Boston are yellow or red (less likely).](docs/coverage_map.png)

*Each dot is a street corner. Blue means help very likely arrives within 8 minutes of the call; red means it's unlikely. Dark crosses are ambulance stations.*

## The problem

In an emergency, minutes matter. Boston EMS aims to reach its most urgent calls within **6 minutes**. In 2024 the typical (median) time was **7.3 minutes** ([Boston EMS Vital Stats](https://www.boston.gov/sites/default/files/file/2025/07/Boston%20EMS%202024%20Vital%20Stats.pdf)).

A map of stations can make this look solved, because almost every street is a short drive from one. But drive time is only part of the wait. Someone has to answer the call, the crew has to get moving, and the closest ambulance may already be helping someone else.

## The question

1. What is the fastest way to get there right now?
2. Which station can really get there first? It isn't always the closest one.
3. Which parts of the city are least likely to be reached in time?
4. If Boston could add one more ambulance, where would it help the most?

## The method

1. **Map the city.** Every drivable street in Boston (11,494 street corners) and all 17 ambulance stations.
2. **Find the fastest routes.** Like a navigation app, but for an ambulance: it accounts for traffic, closed streets, and drivers pulling over for the siren.
3. **Add the real-world delays.** Time to answer the call, time for the crew to get going, and the chance that an ambulance is already out.
4. **Simulate hundreds of calls** at every street corner, and count how often help arrives in time.

## What I found

At weekday rush hour, using 8 minutes as the test:

| | Counting drive time only | Counting the whole wait |
|---|---|---|
| **Chance of help arriving in time, city average** | over 99% | **81%** |

- **Drive time alone is misleading.** It suggests almost everyone is covered. Counting the whole wait, only about half of street corners can expect help in time at least 9 times out of 10.
- **The city's own 6-minute goal is much harder.** At rush hour the average chance of meeting it is about 50%.
- **Traffic matters, but less than you might think.** Measured from real MBTA bus trips, busy roads are about 1.25 times slower than at night by midday and about 1.45 times slower at the 4 to 6 pm peak. The average chance is 84% at 1 pm and 81% at 5:30 pm.
- **The edges of the city are the most exposed.** Hyde Park, East Boston and parts of West Roxbury and Brighton depend on few nearby ambulances, so one busy crew makes a big difference.
- **Busy ambulances are a big part of the problem.** If every ambulance were free, the rush-hour average would be 96% instead of 81%. Busy crews cost more than traffic does.

## What it suggests

If one more ambulance could be added, the model puts it **near the West Roxbury and Hyde Park line**, around Enneking Parkway. That raises the citywide average by about 3 percentage points, and most of the benefit goes to the southwest corner of the city.

It also points to a second option: getting crews back in service sooner could help as much as adding stations.

## Where the gap is

Drive time is only half the story, so I added real demand: Boston EMS's 2024 call counts for each of its 12 areas, and 2020 population. Each station gets the calls it would be first in line for, and ambulances at busier stations are busier.

![Map of Boston's 12 EMS areas colored by calls a year likely to wait more than 8 minutes. East Boston is darkest, then Dorchester.](docs/gap_map.png)

- **East Boston is the biggest gap.** About 9,750 calls a year rest on one ambulance based there, and help from elsewhere has to cross the harbor. It has about 7% of the city's calls but about 30% of the likely late ones. It is last whether busyness follows workload (23% on time) or is the same everywhere (51%).
- **Dorchester has the most late calls in volume.** It's the second-busiest area, with about 9,900 calls per ambulance based there. Its result depends on how busy those crews are: 82% on time if workload counts, 92% if not.
- **Hyde Park is short on distance, not crews.** 57% on time either way: its corners are simply far from most stations.
- **Calls per resident vary by more than 3 times.** Roxbury has about 320 calls per 1,000 residents, Allston/Brighton about 95. Boston Central's count is high because commuters and visitors call too.
- **Where one more ambulance helps most changes once calls count.** Weighting by calls, the best spot moves from the West Roxbury/Hyde Park line to **East Boston, near Bennington Street**, preventing an estimated 3,600 late calls a year.

Full table: [docs/gap_table.md](docs/gap_table.md). Numbers: [docs/gap_report.json](docs/gap_report.json).

**Limits of this part.** Boston EMS moves ambulances around during the day to cover gaps; the model keeps each one at its home station, so it overstates gaps where a single crew is stretched. Calls are spread evenly within each area, because Boston EMS publishes only area totals. Which neighborhoods make up each area is my assumption. Some East Boston calls may be at Logan Airport, where Massport also responds. boston.gov lists 24 ambulances at stations; Boston EMS reports peak staffing of 21.

## How far to trust this

These are **model estimates, not official Boston EMS results**.

- The model's typical rush-hour response is about 6 minutes, below the 7.3 the city reported for its most urgent calls (2024), so the model is optimistic. The two may not start the clock at the same moment, so treat this as a rough check.
- Traffic is measured, but from buses. Bus times between stops include time spent picking up passengers, buses run on main roads only, and small side streets are assumed to slow down half as much. Highways will come from MassDOT's travel-time feed.
- Call handling and how often ambulances are busy are reasonable assumptions, not measurements. If ambulances were busy 30% of the time instead of 50%, the rush-hour average would be 89%.
- Every street corner counts equally, though some places get far more calls than others.
- This is a research and portfolio project. It must not be used to dispatch real emergencies.

## Scope and what's next

**Done**
- [x] Fastest routes with traffic and closed streets
- [x] Which station can arrive first
- [x] All 17 Boston ambulance stations
- [x] Realistic response times and the coverage map
- [x] Rush-hour traffic measured from MBTA bus trips (Sep to Nov 2026)
- [x] Where the gap is, using Boston EMS's 2024 calls by area

**Next**
- [ ] Highway travel times from MassDOT
- [ ] Fire stations, whose crews also respond to medical emergencies
- [ ] Live crashes and road closures on the map
- [ ] Call-level data (time, place, priority) to replace area totals

## For technical readers

Built with Python (OSMnx, NetworkX, FastAPI) on OpenStreetMap data, with automated tests. See the [technical guide](docs/TECHNICAL.md) for setup, the API and every assumption, and [`docs/response_report.json`](docs/response_report.json) for the full numbers.

## Ownership and use

© 2026 Eliza Vardanyan. All rights reserved. You're welcome to read this project and link to it. Please don't copy, reuse or republish it without my written permission: see [LICENSE](LICENSE). To ask, message me on [LinkedIn](https://www.linkedin.com/in/eliza-vardanyan).

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Station locations from Boston.gov.

## Data credits

Calls by area: Boston EMS 2024 Vital Statistics. Population: BPDA, 2020 Census. Neighborhood boundaries: City of Boston (PDDL). Rush-hour traffic is measured from *MBTA Bus Arrival Departure Times 2026*, published by MassDOT on its open data portal (CC0). Street network from OpenStreetMap contributors (ODbL).
