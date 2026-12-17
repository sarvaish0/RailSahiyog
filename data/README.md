# Data

Timetable ingest works on a layered merge of sources (DECISIONS.md R2-Q2, R2-Q8): GTFS feed facts (development only until its licence is cleared), datameet stations (CC0), the data.gov.in 2015 timetable as a cross-check (GODL), and a manual update table. Builds are versioned and refreshed weekly.

Raw downloads and built timetables are **not committed** (see `.gitignore`): the GTFS feed has no licence, so the repo must not republish it. Only small hand-made tables (city-to-station lists, transfer times, train category overrides) will be committed here, each row with its source.
