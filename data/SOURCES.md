# Data sources

## stations.csv (Boston EMS)
- Station names, units and addresses: Boston.gov, "Boston EMS ambulances and stations"
  (https://www.boston.gov/departments/emergency-medical-services/boston-ems-ambulances-and-stations),
  page last updated 10/30/2025, read on 2026-12-22.
- Coordinates: geocoded from those addresses with OpenStreetMap Nominatim on 2026-12-22.
  "69 Theodore Glynn Way" only matched at street level, so that point is approximate.
- "A" = Basic Life Support ambulance, "P" = paramedic (Advanced Life Support) unit.

## Street network
- OpenStreetMap via OSMnx, downloaded on first run. Map data © OpenStreetMap contributors (ODbL).

## Fire stations (optional)
- `python -m scripts.fetch_fire_stations` downloads "Fire Departments" from Analyze Boston
  (https://data.boston.gov/dataset/4dce4fdd-f3ec-4662-9996-50e8b0ed4b97) at run time.
  Not stored in this repository.

## ems_calls_2024.csv (Boston EMS)
- Clinical incidents by neighborhood, 2024: Boston EMS "2024 Vital Statistics"
  (https://www.boston.gov/sites/default/files/file/2025/07/Boston%20EMS%202024%20Vital%20Stats.pdf), read on 2026-12-27.
  140,701 incidents in total; 1,152 listed as "Other" (no neighborhood) are left out.
- The same report gives peak staffing of 21 ambulances (16 basic, 5 paramedic) and a median Priority 1
  response of 7.3 minutes against a 6-minute goal.

## neighborhood_population_2020.csv
- 2020 Census population by neighborhood: BPDA Research Division, "Boston in Context: Neighborhoods" (April 2022).
- Which neighborhoods make up each Boston EMS area is my assumption; Boston EMS does not publish it.
  "Boston Central" = Back Bay, Beacon Hill, Chinatown, Downtown, Fenway, Longwood, North End, South End, West End.
  Mission Hill is counted with Roxbury and the South Boston Waterfront with South Boston.

## Neighborhood boundaries (downloaded at run time, not stored)
- "Boston Neighborhood Boundaries Approximated by 2020 Census Tracts", City of Boston Planning (PDDL 1.0):
  https://gis.bostonplans.org/hosting/rest/services/Hosted/Neighborhoods_CT20/FeatureServer/0
