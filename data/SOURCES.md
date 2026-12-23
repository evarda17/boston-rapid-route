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
